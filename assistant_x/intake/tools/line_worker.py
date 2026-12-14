# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Standalone GPU pilot worker. Run only through ocr_compare with a pinned local single-file ONNX model.

The optional interpreter needs numpy and onnxruntime-gpu. No Assistant X imports, model hub or downloads.
"""

import base64
import hashlib
import json
from pathlib import Path
import sys


def _bounded(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError
    return data


def bundle(directory, digest):
    """Pin the alphabet and preprocessing contract as well as the model. Never load an executable Python model."""
    raw = _bounded(directory / "recognizer.json", 2**20)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError
    meta = json.loads(raw)
    if (
        not isinstance(meta, dict)
        or meta.get("version") != 1
        or not isinstance(meta.get("license"), str)
        or not meta["license"].strip()
    ):
        raise ValueError
    alphabet = meta["alphabet"]
    if (
        not isinstance(alphabet, list)
        or not 1 <= len(alphabet) <= 16000
        or not all(isinstance(token, str) and 1 <= len(token) <= 8 and token.isprintable() for token in alphabet)
    ):
        raise ValueError
    if not (
        type(meta["height"]) is int
        and type(meta["width"]) is int
        and 16 <= meta["height"] <= 96
        and 64 <= meta["width"] <= 1280
    ):
        raise ValueError
    data = _bounded(directory / "recognizer.onnx", 256 * 2**20)
    if hashlib.sha256(data).hexdigest() != meta.get("model_sha256"):
        raise ValueError
    return meta, data


def decode(scores, alphabet):
    """Greedy CTC. The contract uses blank index zero and normalized probabilities."""
    import numpy as np

    if (
        scores.ndim != 2
        or not 0 < len(scores) <= 2048
        or scores.shape[1] != len(alphabet) + 1
        or not np.isfinite(scores).all()
        or scores.min() < 0
        or scores.max() > 1
        or not np.allclose(scores.sum(1), 1, atol=0.005)
    ):
        raise ValueError
    previous = 0
    text = []
    confidence = []
    for frame, index in zip(scores, scores.argmax(1)):
        if index and index != previous:
            text.append(alphabet[index - 1])
            confidence.append(float(frame[index]))
        previous = index
    return "".join(text), sum(confidence) / len(confidence) if confidence else 0.0


def batch(items, meta):
    import numpy as np

    w, h = meta["width"], meta["height"]
    if not 1 <= len(items) <= 8:
        raise ValueError
    tensor = np.zeros((len(items), 3, h, w), dtype=np.float32)
    for i, item in enumerate(items):
        a, b = item["width"], item["height"]
        if not (0 < a <= 6000 and 0 < b <= 1200 and a * b <= 1500000):
            raise ValueError
        raw = base64.b64decode(item["gray"], validate=True)
        if hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError
        gray = np.frombuffer(raw, dtype=np.uint8).reshape(b, a)
        used = max(1, round(a * h / b))
        if used > w:
            raise ValueError
        sample = gray[(np.arange(h) * b // h)[:, None], np.arange(used) * a // used]
        tensor[i, :, :, :used] = sample.astype(np.float32) / 127.5 - 1
    return tensor


def run(request):
    import onnxruntime as ort

    if "CUDAExecutionProvider" not in ort.get_available_providers():
        return {"error": "no_cuda_provider"}
    meta, model = bundle(Path(request["folder"]), request["digest"])
    items = request["items"]
    array = batch(items, meta)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.add_session_config_entry("session.disable_cpu_ep_fallback", "1")
    session = ort.InferenceSession(
        model, options, providers=[("CUDAExecutionProvider", dict(device_id=0, gpu_mem_limit=2048 * 2**20))]
    )
    session.disable_fallback()
    if session.get_providers()[0] != "CUDAExecutionProvider":
        return {"error": "no_cuda_provider"}
    (source,) = session.get_inputs()
    (target,) = session.get_outputs()
    binding = session.io_binding()
    binding.bind_cpu_input(source.name, array)
    binding.bind_output(target.name, "cuda", 0)
    session.run_with_iobinding(binding)
    if binding.get_outputs()[0].device_name().lower() != "cuda":
        return {"error": "invalid_device"}
    (out,) = binding.copy_outputs_to_cpu()
    if len(out) != len(items):
        raise ValueError
    readings = []
    for item, scores in zip(items, out):
        text, conf = decode(scores, meta["alphabet"])
        readings.append(
            dict(
                id=item["id"],
                text=text,
                confidence=conf,
                device="cuda:0",
                runtime=ort.__version__,
                model_sha256=meta["model_sha256"],
            )
        )
    return {"lines": readings}


if __name__ == "__main__":
    try:
        result = run(json.loads(sys.stdin.buffer.read(20 * 2**20)))
    except Exception as exc:
        reason = str(exc).lower()
        result = {
            "error": "oom"
            if isinstance(exc, MemoryError) or "out of memory" in reason or "failed to allocate" in reason
            else "worker_failure"
        }
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))

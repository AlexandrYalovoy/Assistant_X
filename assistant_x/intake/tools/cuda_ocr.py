# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Offline PP-OCRv5 CUDA inference. Only the explicit fetch command accesses the network."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import time

# PaddlePaddle, Apache-2.0. Pin all bytes that influence recognition, including the character order.
MODELS = {
    "rec": (
        "cyrillic_PP-OCRv5_mobile_rec_safetensors",
        "365e51a40970de46b7f2cba9cfc2fe529d2575cc",
        {
            "config.json": (2086, "6d4be67342d159800fa7f3c8d68f251e6e579d6fa2fcc61fc1cefba8c4b5c6bf"),
            "preprocessor_config.json": (9068, "b22843f37ade911056a16ae926e062ba53eb53a6e2f395003c4231d2a4dc48a8"),
            "model.safetensors": (22665424, "228aa1232b9ed1d8a0d08afacc7496f3f364282b486fc326f5719b2fa047c305"),
        },
    ),
    "det": (
        "PP-OCRv5_mobile_det_safetensors",
        "c5041d225cf951ff06900ab81a3c7d543c45e2ad",
        {
            "config.json": (423, "f4f66922bfb21ce8be118fee59f8f7b0fddbfed950041d45dd234f92c8862acd"),
            "preprocessor_config.json": (719, "0246cb8d114eec1447a9c358a1db636dcb8f315718d9781e0937f70a89a56900"),
            "model.safetensors": (14330820, "c49eea87d579f931c79bf29ac1ffb1b3166f86f6811b8e46b982bb66e3f0f287"),
        },
    ),
}
MODEL_ID = hashlib.sha256(json.dumps(MODELS, sort_keys=True).encode()).hexdigest()
MAX_PIXELS = 24000000
# A single engineering sheet can contain hundreds of short numeric cells.
MAX_REGIONS = 1024


def verified(path, spec):
    size, sha = spec
    if path.is_symlink() or path.stat().st_size != size:
        raise ValueError("Unexpected model file size or link")
    with path.open("rb") as f:
        data = f.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("Model file digest mismatch")
    return data


def fetch(destination):
    """Publish a complete verified directory. Never replace an existing installation."""
    from urllib.request import urlopen

    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "models"
        for kind, (repo, revision, files) in MODELS.items():
            (stage / kind).mkdir(parents=True)
            for name, spec in files.items():
                url = f"https://huggingface.co/PaddlePaddle/{repo}/resolve/{revision}/{name}"
                with urlopen(url, timeout=90) as stream:
                    if not stream.geturl().startswith("https://"):
                        raise ValueError("Insecure model transport")
                    data = stream.read(spec[0] + 1)
                path = stage / kind / name
                path.write_bytes(data)
                verified(path, spec)
        stage.rename(destination)


def decode(indices, probabilities, alphabet):
    text = []
    scores = []
    last = 0
    for index, p in zip(indices, probabilities, strict=True):
        if not 0 <= p <= 1 or not 0 <= index < len(alphabet):
            raise ValueError("Invalid recognition result")
        if index and index != last:
            text.append(alphabet[index])
            scores.append(p)
        last = index
    return "".join(text).strip(), sum(scores) / len(scores) if scores else 0.0


def boxes(heat, w, h, ndi):
    """Approximate horizontal text rectangles from the shrunken DB probability map."""
    import numpy as np

    if heat.ndim != 2 or not np.isfinite(heat).all():
        raise ValueError("Invalid detection map")
    labels, n = ndi.label(heat > 0.3)
    if n > 4096:
        raise ValueError("Detection map too fragmented")
    sy, sx = h / heat.shape[0], w / heat.shape[1]
    found = []
    for k, (ys, xs) in enumerate(ndi.find_objects(labels), 1):
        x, y, u, v = xs.start, ys.start, xs.stop, ys.stop
        if min(u - x, v - y) < 3:
            continue
        if heat[ys, xs][labels[ys, xs] == k].mean() < 0.55:
            continue
        pad = 0.68 * (v - y) * (u - x) / ((v - y) + (u - x))
        found.append(
            (
                max(0, int((x - pad) * sx)),
                max(0, int((y - pad) * sy)),
                min(w, math.ceil((u + pad) * sx)),
                min(h, math.ceil((v + pad) * sy)),
            )
        )
        if len(found) > MAX_REGIONS:
            raise ValueError("Too many regions")
    rows = []
    for r in sorted(found, key=lambda b: b[1] + b[3]):
        if not rows or abs((r[1] + r[3]) - (rows[-1][0][1] + rows[-1][0][3])) > 0.85 * (r[3] - r[1]):
            rows.append([])
        rows[-1].append(r)
    return [r for row in rows for r in sorted(row)]


def detection_limit(pixels, batch_size):
    """Give wide drawings and faint paper more detail, but cap the memory retry."""
    import numpy as np

    h, w = pixels.shape
    if batch_size < 16 or max(w, h) <= 1536:
        return 1536
    if max(w, h) >= 2 * min(w, h):
        return 2176
    sample = pixels[:: math.ceil(h / 160), :: math.ceil(w / 160)]
    low, middle, high = np.percentile(sample, (10, 50, 90))
    if 100 <= middle < 250 and 4 <= high - low < 125:
        return 2176
    return 1536


def batch_limit(width, batch_size):
    """Pack short labels together, keeping the previous pixel bound and a smaller OOM retry."""
    if batch_size < 16:
        return batch_size
    return min(batch_size * 4, max(batch_size, batch_size * 1280 // width))


def rotate_box(box, width, height, degrees):
    """Rotate a half-open source rectangle clockwise without rounding its edges."""
    x, y, u, v = box
    if degrees == 90:
        return height - v, x, height - y, u
    if degrees == 180:
        return width - u, height - v, width - x, height - y
    if degrees == 270:
        return y, width - u, v, width - x
    if degrees:
        raise ValueError("Unsupported angle")
    return box


def orientation(regions, predict):
    """Compare opposite readings of a bounded sample. Leave sparse or ambiguous pages alone."""
    horizontal, vertical = [], []
    for box in regions:
        x, y, u, v = box
        wide, high = u - x, v - y
        if 2 * high <= wide <= 6.5 * high:
            horizontal.append(box)
        elif 2 * wide <= high <= 6.5 * wide:
            vertical.append(box)
    sideways = len(vertical) > 2 * len(horizontal)
    candidates = vertical if sideways else horizontal
    if len(candidates) < 10:
        return 0
    count = min(24, len(candidates))
    sample = [candidates[i * len(candidates) // count] for i in range(count)]

    def score(angle):
        evidence = [p for text, p in predict(angle, sample) if sum(c.isalnum() for c in text) >= 3]
        return sum(max(0, p - 0.55) for p in evidence) / count

    first = 90 if sideways else 0
    a = score(first)
    if first == 0 and a >= 0.23:
        return 0
    b = score(first + 180)
    if max(a, b) < 0.10 or abs(a - b) < 0.07:
        return 0
    return first if a > b else first + 180


def fuse_branches(net, torch):
    """Fold linear PP-LCNetV3 branches into one FP32 convolution for inference only."""
    nn = torch.nn
    count = 0
    for layer in list(net.modules()):
        if type(layer).__name__ != "PPLCNetV3LearnableRepLayer" or layer.training:
            continue
        parts = list(layer.conv_symmetric)
        if layer.conv_small_symmetric is not None:
            parts.append(layer.conv_small_symmetric)
        if not parts or not all(isinstance(p.activation, nn.Identity) for p in parts):
            continue
        conv = nn.utils.fuse_conv_bn_eval
        merged = conv(parts[0].convolution, parts[0].normalization)
        with torch.no_grad():
            for part in parts[1:]:
                extra = conv(part.convolution, part.normalization)
                pad = (merged.kernel_size[0] - extra.kernel_size[0]) // 2
                merged.weight.add_(nn.functional.pad(extra.weight, (pad,) * 4))
                merged.bias.add_(extra.bias)
            if layer.identity is not None:
                impulse = torch.zeros_like(merged.weight)
                nn.init.dirac_(impulse, groups=merged.groups)
                bn = layer.identity
                weight, bias = nn.utils.fusion.fuse_conv_bn_weights(
                    impulse, None, bn.running_mean, bn.running_var, bn.eps, bn.weight, bn.bias
                )
                merged.weight.add_(weight)
                merged.bias.add_(bias)
        layer.identity = layer.conv_small_symmetric = None
        layer.conv_symmetric = nn.ModuleList([merged]).eval()
        count += 1
    return count


class Engine:
    """One model pair per worker, never initialized on the default Tesseract route."""

    def __init__(self, folder):
        import torch
        from scipy import ndimage
        from safetensors.torch import load
        from transformers import PPOCRV5MobileRecForTextRecognition, PPOCRV5MobileDetForObjectDetection

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable")
        self.device = torch.device("cuda:0")
        self.torch = torch
        self.ndi = ndimage
        for key, cls in [("det", PPOCRV5MobileDetForObjectDetection), ("rec", PPOCRV5MobileRecForTextRecognition)]:
            files = {name: verified(Path(folder) / key / name, spec) for name, spec in MODELS[key][2].items()}
            config = cls.config_class.from_dict(json.loads(files["config.json"]))
            net = cls(config)
            net.load_state_dict(load(files["model.safetensors"]), strict=True)
            fuse_branches(net.eval(), torch)
            setattr(self, key, net.to(self.device))
            if key == "rec":
                self.alphabet = json.loads(files["preprocessor_config.json"])["character_list"]
        self.mean = torch.tensor([0.406, 0.456, 0.485], device=self.device)[None, :, None, None]
        self.std = torch.tensor([0.225, 0.224, 0.229], device=self.device)[None, :, None, None]

    def _forward(self, net, batch):
        if batch.device != self.device or next(net.parameters()).device != self.device:
            raise RuntimeError("Expected GPU inputs and parameters")
        value = net(pixel_values=batch)[0]
        if value.device != self.device:
            raise RuntimeError("Expected GPU outputs")
        return value

    def lines(self, gray, regions, batch_size=16):
        """Bucket line crops by aspect ratio to avoid padding a label to the width of a paragraph."""
        torch = self.torch
        resize = torch.nn.functional.interpolate
        pending = {}
        found = {}
        for i, (x, y, u, v) in enumerate(regions):
            width = max(1, math.ceil(48 * (u - x) / (v - y)))
            if width > 3200:
                raise ValueError("Text region too wide")
            bucket = max(320, math.ceil(width / 160) * 160)
            pending.setdefault(bucket, []).append((i, width))
        for width, items in pending.items():
            count = batch_limit(width, batch_size)
            for off in range(0, len(items), count):
                group = items[off : off + count]
                batch = torch.zeros((len(group), 3, 48, width), device=self.device)
                for j, (idx, scaled) in enumerate(group):
                    x, y, u, v = regions[idx]
                    crop = resize(gray[:, :, y:v, x:u], (48, scaled), mode="bilinear", align_corners=False)
                    batch[j, :, :, :scaled] = crop[0] / 127.5 - 1
                out = self._forward(self.rec, batch)
                if out.ndim != 3 or out.shape[0] != len(group) or out.shape[2] != len(self.alphabet):
                    raise ValueError("Unexpected recognition shape")
                scores, indices = out.max(dim=2)
                for (idx, _), seq, probs in zip(group, indices.tolist(), scores.tolist(), strict=True):
                    found[idx] = decode(seq, probs, self.alphabet)
        return [found[i] for i in range(len(regions))]

    def read(self, pixels, batch_size=16):
        """Run both neural networks on CUDA. Component labeling and decoding are CPU work."""
        import numpy as np

        torch = self.torch
        if pixels.ndim != 2 or pixels.dtype != np.uint8 or min(pixels.shape) < 16 or pixels.size > MAX_PIXELS:
            raise ValueError("Unsupported page size or color space")
        h, w = pixels.shape
        limit = detection_limit(pixels, batch_size)
        ratio = min(1.0, limit / max(h, w))
        dh, dw = (max(32, round(v * ratio / 32) * 32) for v in (h, w))
        with torch.inference_mode():
            t = time.monotonic()
            gray = torch.as_tensor(pixels.copy(), device=self.device)[None, None].float()

            def detect(source):
                height, width = source.shape[-2:]
                dims = (dw, dh) if (height, width) != (h, w) else (dh, dw)
                image = torch.nn.functional.interpolate(source, dims, mode="bilinear", align_corners=False)
                prob = self._forward(self.det, (image / 255 - self.mean) / self.std)
                return boxes(prob[0, 0].cpu().numpy(), width, height, self.ndi)

            def probe(angle, sample):
                source = torch.rot90(gray, -(angle // 90), (2, 3)) if angle else gray
                crops = [rotate_box(box, w, h, angle) for box in sample]
                return self.lines(source, crops, batch_size)

            regions = detect(gray)
            det = time.monotonic() - t
            turn = orientation(regions, probe)
            if turn:
                gray = torch.rot90(gray, -(turn // 90), (2, 3))
                regions = detect(gray)
            readings = self.lines(gray, regions, batch_size)
            if turn:
                regions = [rotate_box(box, gray.shape[3], gray.shape[2], 360 - turn) for box in regions]
            torch.cuda.synchronize(self.device)
            elapsed = time.monotonic() - t
        return dict(
            lines=[
                dict(box=list(box), text=text, confidence=round(score, 6))
                for box, (text, score) in zip(regions, readings, strict=True)
            ],
            rotation=turn,
            device=str(self.device),
            model=MODEL_ID,
            seconds=round(elapsed, 4),
            detection_s=round(det, 4),
            detection_side=max(dh, dw),
        )


def main(argv=None):
    from assistant_x.core import lock

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=("fetch", "verify"))
    ap.add_argument("directory", type=Path)
    args = ap.parse_args(argv)
    if args.command == "fetch":
        fetch(args.directory)
    else:
        import numpy as np

        with lock.heavy_task("CUDA OCR verification"):
            engine = Engine(args.directory)
            r = engine.read(np.full((64, 320), 255, dtype=np.uint8))
            with engine.torch.inference_mode():
                engine.lines(engine.torch.ones((1, 1, 48, 320), device=engine.device), [(0, 0, 320, 48)])
            print(r["device"], engine.torch.cuda.get_device_name(0))
    print(MODEL_ID)


def serve(folder):
    """Binary gray pages in, bounded JSON lines out. No document paths or user-supplied model names."""
    import numpy as np

    try:
        engine = Engine(folder)
    except Exception as exc:
        from assistant_x.core import debuglog

        debuglog.log_error("CUDA OCR worker initialization", exc)
        print('{"error":"model_unavailable"}', flush=True)
        return
    stream = sys.stdin.buffer
    while header := stream.read(8):
        if len(header) != 8:
            return
        h, w = int.from_bytes(header[:4], "big"), int.from_bytes(header[4:], "big")
        if min(h, w) < 16 or h * w > MAX_PIXELS:
            return
        data = stream.read(h * w)
        if len(data) != h * w:
            return
        pixels = np.frombuffer(data, dtype=np.uint8).reshape(h, w)
        for size in (16, 8):
            try:
                out = engine.read(pixels, batch_size=size)
                out["batch_size"] = size
                break
            except engine.torch.cuda.OutOfMemoryError:
                engine.torch.cuda.empty_cache()
                out = {"error": "oom"}
            except ValueError:
                out = {"error": "inference_failed"}
                if size == 16 and detection_limit(pixels, size) > 1536:
                    continue
                break
            except MemoryError as exc:
                from assistant_x.core import debuglog

                debuglog.log_error("CUDA OCR worker memory", exc)
                engine.torch.cuda.empty_cache()
                out = {"error": "oom"}
                if size == 16 and detection_limit(pixels, size) > 1536:
                    continue
                break
            except Exception as exc:
                from assistant_x.core import debuglog

                debuglog.log_error("CUDA OCR worker inference", exc)
                out = {"error": "inference_failed"}
                break
        out["sha256"] = hashlib.sha256(data).hexdigest()
        print(json.dumps(out, ensure_ascii=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        serve(sys.argv[2])
    else:
        main()

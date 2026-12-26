# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Exercise the GPU backend's CPU-side boundary without CUDA or downloaded weights."""

import hashlib

import numpy as np
import pytest

from assistant_x.intake.tools import cuda_ocr as gpu


def test_pinned_weights_and_no_implicit_download(tmp_path, monkeypatch):
    data = b"pinned bytes"
    spec = (len(data), hashlib.sha256(data).hexdigest())
    file = tmp_path / "weights"
    with pytest.raises(OSError):
        gpu.verified(file, spec)
    file.write_bytes(data)
    assert gpu.verified(file, spec) == data
    for broken in (b"x" + data[1:], data + b"x", data[:-1]):
        file.write_bytes(broken)
        with pytest.raises(ValueError):
            gpu.verified(file, spec)


def test_local_model_directory_is_never_overwritten(tmp_path):
    target = tmp_path / "existing"
    target.mkdir()
    (target / "keep").write_bytes(b"unchanged")
    with pytest.raises(FileExistsError):
        gpu.fetch(target)
    assert (target / "keep").read_bytes() == b"unchanged"


def test_all_six_files_verified_before_publication(tmp_path, monkeypatch):
    import io
    from urllib import request

    class Download(io.BytesIO):
        def geturl(self):
            return "https://huggingface.co/example"

    good = b"fixture"
    count = []

    def response(url, timeout):
        assert timeout == 90 and url.startswith("https://huggingface.co/PaddlePaddle/")
        count.append(url)
        return Download(b"corrupt" if len(count) == 6 else good)

    monkeypatch.setattr(request, "urlopen", response)
    for _, _, spec in gpu.MODELS.values():
        for path in spec:
            monkeypatch.setitem(spec, path, (len(good), hashlib.sha256(good).hexdigest()))
    target = tmp_path / "local"
    with pytest.raises(ValueError):
        gpu.fetch(target)
    assert not target.exists()
    gpu.fetch(target)
    assert len(list(target.glob("*/*"))) == 6


def test_blank_ctc_repeats_symbols_and_case():
    indexes = [1, 1, 0, 1, 2, 3, 4, 5, 6, 7, 0]
    text, confidence = gpu.decode(indexes, [0.9] * len(indexes), ["blank", "1", ",", "2", " ", "m", "P", "a"])
    assert text == "11,2 mPa" and confidence == pytest.approx(0.9)
    with pytest.raises(ValueError):
        gpu.decode([1], [float("nan")], ["blank", "a"])


def test_boxes_in_source_pixels_and_order():
    scipy = pytest.importorskip("scipy.ndimage")
    heat = np.zeros((100, 200), np.float32)
    heat[10:16, 120:164] = 0.94
    heat[11:17, 10:62] = 0.95
    heat[52:61, 1:20] = 0.98
    heat[70:80, 30:40] = 0.41
    result = gpu.boxes(heat, 400, 200, scipy)
    assert len(result) == 3
    assert result[0][0] < result[1][0] and result[2][1] > result[1][1]
    for x, y, u, v in result:
        assert 0 <= x < u <= 400 and 0 <= y < v <= 200
    assert result[0][0] < 20 and result[0][2] > 124


def test_dense_table_preserves_cells_with_a_hard_page_limit():
    scipy = pytest.importorskip("scipy.ndimage")
    heat = np.zeros((200, 200), np.float32)
    cells = heat.reshape(40, 5, 40, 5)
    cells[:20, :3, :, :3] = 0.99
    assert len(gpu.boxes(heat, 200, 200, scipy)) == 800
    cells[:, :3, :, :3] = 0.99
    with pytest.raises(ValueError, match="Too many regions"):
        gpu.boxes(heat, 200, 200, scipy)


def test_high_resolution_is_selective_and_reduced_on_retry():
    uniform = np.full((1940, 1370), 180, np.uint8)
    assert gpu.detection_limit(uniform, 16) == 1536
    uniform[:450] = 155
    assert gpu.detection_limit(uniform, 16) == 2176
    assert gpu.detection_limit(uniform, 8) == 1536
    assert gpu.detection_limit(uniform[:400, :500], 16) == 1536
    uniform.fill(255)
    uniform[::4] = 0
    assert gpu.detection_limit(uniform, 16) == 1536
    assert gpu.detection_limit(uniform[:, :700], 16) == 2176
    assert gpu.detection_limit(uniform.T[:700], 8) == 1536


def test_short_line_batches_and_memory_retry():
    assert gpu.batch_limit(320, 16) == 64
    assert gpu.batch_limit(960, 16) == 21
    assert gpu.batch_limit(3200, 16) == 16
    for width in (320, 960, 3200):
        assert gpu.batch_limit(width, 8) == 8


@pytest.mark.parametrize("deg", [0, 90, 180, 270])
def test_page_angle_and_original_coordinates(deg):
    tall = deg in (90, 270)
    regions = [(i, 0, i + 4, 16) if tall else (i, 0, i + 16, 4) for i in range(50)]

    def predict(angle, sample):
        assert len(sample) <= 24
        return [("12.5", 0.93 if angle == deg else 0.52)] * len(sample)

    assert gpu.orientation(regions, predict) == deg
    box = (0, 5, 180, 72)
    turned = gpu.rotate_box(box, 180, 100, deg)
    width, height = (100, 180) if tall else (180, 100)
    assert gpu.rotate_box(turned, width, height, -deg % 360) == box


def test_orientation_ignores_ambiguous_short_or_sparse_text():
    regions = [(0, 0, 16, 4)] * 20
    assert gpu.orientation(regions, lambda *_: [("name", 0.73)] * 20) == 0
    assert gpu.orientation(regions, lambda *_: [("5", 0.99)] * 20) == 0
    assert gpu.orientation(regions[:5], lambda *_: pytest.fail("sparse")) == 0


def test_fused_inference_matches_parallel_branches():
    torch = pytest.importorskip("torch")
    layers = pytest.importorskip("transformers.models.pp_lcnet_v3.modeling_pp_lcnet_v3")
    with torch.random.fork_rng(devices=[]), torch.inference_mode():
        torch.manual_seed(142)
        for groups, stride, k in ((1, 1, 1), (1, 1, 3), (4, 1, 5), (4, 2, 3)):
            block = layers.PPLCNetV3LearnableRepLayer(4, 4, k, "hardswish", stride, 3, groups)
            assert not gpu.fuse_branches(block, torch)
            block.eval()
            for bn in block.modules():
                if isinstance(bn, torch.nn.BatchNorm2d):
                    bn.running_mean.uniform_(-0.2, 0.2)
                    bn.running_var.uniform_(0.5, 1.5)
            inputs = torch.randn(2, 4, 17, 13)
            before = block(inputs)
            assert gpu.fuse_branches(block, torch) == 1
            assert len(block.conv_symmetric) == 1 and block.identity is None
            torch.testing.assert_close(before, block(inputs), rtol=1e-4, atol=1e-5)


def test_reject_overloaded_or_corrupt_detection_maps():
    scipy = pytest.importorskip("scipy.ndimage")
    heat = np.zeros((320, 320), np.float32)
    heat[::2, ::2] = 0.99
    with pytest.raises(ValueError):
        gpu.boxes(heat, 320, 320, scipy)
    with pytest.raises(ValueError):
        gpu.boxes(heat * np.nan, 320, 320, scipy)


def test_memory_failure_retries_with_a_smaller_detection_map(tmp_path, monkeypatch):
    import io
    import json
    from types import SimpleNamespace

    pixels = np.full((1940, 1370), 180, dtype=np.uint8)
    pixels[:450] = 155
    calls = []

    class Engine:
        torch = SimpleNamespace(cuda=SimpleNamespace(OutOfMemoryError=RuntimeError, empty_cache=lambda: None))

        def __init__(self, folder):
            pass

        def read(self, pixels, batch_size):
            calls.append(batch_size)
            if len(calls) == 1:
                raise MemoryError
            return {"lines": [], "batch_size": batch_size}

    monkeypatch.setattr(gpu, "Engine", Engine)
    from assistant_x.core import debuglog

    monkeypatch.setattr(debuglog, "log_error", lambda *args: None)
    request = pixels.shape[0].to_bytes(4, "big") + pixels.shape[1].to_bytes(4, "big") + pixels.tobytes()
    monkeypatch.setattr(gpu.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(request)))
    output = io.StringIO()
    monkeypatch.setattr(gpu.sys, "stdout", output)
    gpu.serve(tmp_path)
    assert calls == [16, 8]
    assert json.loads(output.getvalue())["batch_size"] == 8

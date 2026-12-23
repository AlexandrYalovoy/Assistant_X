# Assistant X — Copyright (C) 2026 Alexandr Yalovoy
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Exercise the offline recognition protocol without weights or a GPU."""

import base64
import hashlib
import json
import subprocess

import numpy as np
import pymupdf as fitz
import pytest

from assistant_x.intake.tools import ocr_compare as compare, line_worker as worker


@pytest.fixture
def sample(tmp_path, monkeypatch):
    p = tmp_path / "scan.pdf"
    with fitz.open() as doc:
        page = doc.new_page(width=280, height=200)
        page.insert_text((23, 28), "Native 12")
        page.draw_line((40, 70), (110, 70))
        doc.save(p)

    def ocr(png, dpi, psm):
        assert psm == 7
        return [(0.1, 0.2, 0.4, 0.8, "+12,5")], "eng"

    monkeypatch.setattr(compare.region_ocr, "tesseract", ocr)
    return p


def candidate(items):
    return [dict(id=row["id"], text="+12,5", confidence=0.99) for row in items]


def inspect(sample, mode, engine=None, **kw):
    return compare.review(sample, 1, [[0.04, 0.25, 0.5, 0.45]], mode=mode, engine=engine, **kw)["lines"][0]


def test_cpu_does_not_start_a_worker_and_native_text_skips_ocr(sample, monkeypatch):
    def fail(*_):
        pytest.fail("unexpected GPU or OCR")

    assert inspect(sample, "cpu", fail)["source"] == "tesseract"
    monkeypatch.setattr(compare.region_ocr, "tesseract", fail)
    r = compare.review(sample, 1, [[0, 0, 1, 0.2]], mode="compare", engine=fail)
    assert r["lines"][0]["source"] == "text_layer"
    assert r["lines"][0]["selected"] == "Native 12"


@pytest.mark.parametrize("wrong", ["-12,5", "+125", "+12.5", "+12,5 MPa", "+12,5\u00b2", ""])
def test_different_readings_are_never_auto_selected(sample, wrong):
    def high(items):
        return [dict(candidate(items)[0], text=wrong, confidence=1.0)]

    result = inspect(sample, "auto", high, qualified=True)
    assert result["selected"] is None and result["state"] == "conflict"
    assert result["cpu"]["text"] == "+12,5" and result["gpu"]["text"] == wrong
    assert inspect(sample, "compare", high)["selected"] == "+12,5"


def test_agreement_is_not_proof_and_unqualified_auto_does_not_start(sample):
    assert inspect(sample, "auto", lambda *_: pytest.fail("unqualified"))["state"] == "not_qualified"
    r = inspect(sample, "auto", candidate, qualified=True)
    assert r["state"] == "agreement" and r["source_check"] == "not_checked"
    assert inspect(sample, "compare")["state"] == "not_configured"


def test_equivalent_unit_is_distinct_from_verbatim_agreement(sample, monkeypatch):
    monkeypatch.setattr(compare.region_ocr, "tesseract", lambda *_: ([(0.1, 0.2, 0.4, 0.8, "5 mg/dm\u00b3")], "eng"))

    def plain(items):
        return [dict(candidate(items)[0], text="5 mg/dm3")]

    row = inspect(sample, "auto", plain, qualified=True)
    assert row["state"] == "equivalent" and row["selected"] == "5 mg/dm\u00b3"
    assert row["gpu"]["text"] == "5 mg/dm3"


def test_local_cuda_can_compare_selected_regions(sample, tmp_path, monkeypatch, capsys):
    from assistant_x.intake.tools import cuda_route, cuda_ocr

    def fake(pixels, folder):
        assert folder == tmp_path and pixels.ndim == 2 and pixels.dtype == np.uint8
        return dict(
            device="cuda:0", model=cuda_ocr.MODEL_ID, lines=[dict(text="+12,5", box=[0, 0, 40, 20], confidence=0.99)]
        )

    monkeypatch.setattr(cuda_route, "request", fake)
    compare.main(
        [
            str(sample),
            "--page",
            "1",
            "--region",
            ".04",
            ".25",
            ".5",
            ".45",
            "--mode",
            "compare",
            "--cuda-models",
            str(tmp_path),
        ]
    )
    data = json.loads(capsys.readouterr().out)
    assert data["lines"][0]["state"] == "agreement"
    assert data["lines"][0]["gpu"]["device"] == "cuda:0" and data["bundle_sha256"] == cuda_ocr.MODEL_ID


@pytest.mark.parametrize("mode", ["timeout", "wrong_region", "duplicates", "malformed", "oom", "lost"])
def test_invalid_gpu_response_preserves_cpu(sample, mode):
    def bad(items):
        if mode == "timeout":
            raise subprocess.TimeoutExpired("worker", 20)
        if mode == "wrong_region":
            return [dict(candidate(items)[0], id="wrong")]
        if mode == "duplicates":
            return candidate(items) * 2
        if mode == "malformed":
            return [None]
        if mode == "oom":
            raise MemoryError
        raise OSError

    row = inspect(sample, "compare", bad)
    assert row["source"] == "tesseract" and row["selected"] == "+12,5"
    assert row["state"] == "cpu_fallback" and "gpu" not in row


def test_batch_oom_splits_once_and_keeps_completed_lines(sample):
    calls = []

    def limited(items):
        calls.append(len(items))
        if len(items) > 1 or len(calls) > 2:
            raise MemoryError
        return candidate(items)

    result = compare.review(sample, 1, [[0.04, 0.25, 0.5, 0.45], [0.04, 0.55, 0.5, 0.75]], mode="compare", engine=limited)
    assert calls == [2, 1, 1]
    assert [r["state"] for r in result["lines"]] == ["agreement", "cpu_fallback"]
    assert len({r["id"] for r in result["lines"]}) == 2


def test_ctc_decoding_and_invalid_scores():
    scores = np.eye(4)[[1, 1, 0, 1, 2, 2, 3]]
    assert worker.decode(scores, ["1", "2", "3"])[0] == "1123"
    for bad in (scores[:, :3], scores * np.nan, scores + 1):
        with pytest.raises(ValueError):
            worker.decode(bad, ["1", "2", "3"])


def test_bundle_rejects_unpinned_metadata_or_weights(tmp_path):
    weights = b"no model"
    (tmp_path / "recognizer.onnx").write_bytes(weights)
    record = dict(
        version=1,
        model_sha256=hashlib.sha256(weights).hexdigest(),
        alphabet=["a", "b"],
        license="fixture only",
        width=320,
        height=48,
    )
    spec = json.dumps(record).encode()
    (tmp_path / "recognizer.json").write_bytes(spec)
    digest = hashlib.sha256(spec).hexdigest()
    assert worker.bundle(tmp_path, digest)[0] == record
    with pytest.raises(ValueError):
        worker.bundle(tmp_path, "0" * 64)
    (tmp_path / "recognizer.onnx").write_bytes(b"other")
    with pytest.raises(ValueError):
        worker.bundle(tmp_path, digest)


def test_batch_checks_pixel_digest_aspect_and_channels():
    pixels = bytes([0, 255])
    patch = dict(height=1, width=2, gray=base64.b64encode(pixels), sha256=hashlib.sha256(pixels).hexdigest())
    meta = dict(height=16, width=64)
    arr = worker.batch([patch], meta)
    assert arr.shape == (1, 3, 16, 64) and arr.dtype == np.float32
    assert (arr[:, :, :, :16] == -1).all() and (arr[:, :, :, 16:32] == 1).all()
    assert (arr[:, :, :, 32:] == 0).all()
    for bad in (dict(patch, sha256="0" * 64), dict(patch, width=3)):
        with pytest.raises(ValueError):
            worker.batch([bad], meta)
    with pytest.raises(ValueError):
        worker.batch([patch], dict(meta, height=80))


@pytest.mark.parametrize("device", ["cuda:0", "cpu", None])
def test_worker_process_contract(monkeypatch, tmp_path, sample, device):
    def fake(command, **kw):
        assert command[1] == "-I" and command[2].endswith("line_worker.py")
        assert kw["timeout"] == 45
        req = json.loads(kw["input"])
        assert req["digest"] == "1" * 64 and req["folder"] == str(tmp_path.resolve())
        assert "file" not in req and "text" not in req["items"][0]
        item = dict(candidate(req["items"])[0], device=device, model_sha256="2" * 64, runtime="fixture")
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps(dict(lines=[item])).encode())

    monkeypatch.setattr(compare.proc, "run", fake)
    engine = compare.local_worker("test", tmp_path, "1" * 64)
    result = inspect(sample, "compare", engine)
    assert result["state"] == ("agreement" if device == "cuda:0" else "cpu_fallback")
    assert result["selected"] == "+12,5"


def test_field_inspection_reads_raster_with_native_text_and_never_selects(sample):
    sent = []

    def capture(items):
        sent.extend(items)
        return candidate(items)

    row = compare.review(sample, 1, [[0, 0, 1, 0.2]], "compare", capture, inspect="field", turn=90)["lines"][0]
    assert row["selected"] is None and row["state"] == "agreement" and row["source_check"] == "review_required"
    assert row["cpu"]["words"][0]["region"] == pytest.approx([0.2, 0.12, 0.8, 0.18])
    assert sent[0]["height"] > sent[0]["width"]
    assert row["cpu"]["image_sha256"] == hashlib.sha256(base64.b64decode(sent[0]["gray"])).hexdigest()
    assert inspect(sample, "cpu", inspect="field")["selected"] is None
    assert inspect(sample, "compare", inspect="field")["selected"] is None
    with pytest.raises(ValueError):
        inspect(sample, "auto", inspect="field")
    with pytest.raises(ValueError):
        inspect(sample, "cpu", turn=90)


@pytest.mark.parametrize("turn", [0, 90, 180, 270])
def test_inverse_quarter_turn(turn):
    box = (0.2, 0.1, 0.4, 0.8)
    assert compare._display(compare._display(box, turn), (-turn) % 360) == pytest.approx(box)


def test_separated_frame_preserves_sign_point_and_internal_horizontal_bar():
    from assistant_x.intake.tools import line_frame

    raw = np.full((60, 150), 255, dtype=np.uint8)
    raw[24:27, 10:31] = 0
    raw[14:43, 46:55] = 0
    raw[39:43, 60:63] = 0
    raw[14:43, 70:79] = 0
    raw[26:28, 85:141] = 0
    framed = raw.copy()
    framed[[0, 1, -1]] = 0
    framed[:, [0, -2, -1]] = 0
    result, margins = line_frame.prepare(framed)
    assert np.array_equal(result, raw) and margins == [2, 3, 3, 2]
    assert framed[0, 0] == 0
    raw[1:12, 47:52] = 0
    raw[0] = 0
    assert np.array_equal(line_frame.prepare(raw)[0], raw)


def test_decimal_requires_two_digits_and_low_compact_mark(monkeypatch):
    from assistant_x.intake.tools import line_frame, sheet_scripts

    monkeypatch.setattr(sheet_scripts, "_digit", lambda x: "1")
    ink = np.full((64, 80), 255, dtype=np.uint8)
    ink[10:50, 10:22] = ink[10:50, 40:52] = 0
    ink[46:50, 29:33] = 0
    assert line_frame.decimal(ink) == dict(candidate="1.1", mark=[29, 46, 33, 50])
    ink[46:50, 29:33] = 255
    assert not line_frame.decimal(ink)
    ink[30:34, 29:33] = 0
    assert not line_frame.decimal(ink)


def test_split_field_requires_close_aligned_high_confidence_fragments(monkeypatch, tmp_path):
    from assistant_x.intake.tools import cuda_route, cuda_ocr

    first = dict(text="A", box=[2, 2, 24, 20], confidence=0.98)
    last = dict(text="B", box=[24, 4, 50, 18], confidence=0.95)
    payload = dict(device="cuda:0", model=cuda_ocr.MODEL_ID, lines=[last, first])
    monkeypatch.setattr(cuda_route, "request", lambda *_: payload)
    engine = compare.cuda_worker(tmp_path)
    raw = bytes(60 * 40)
    row = dict(id="1", gray=base64.b64encode(raw).decode(), sha256=hashlib.sha256(raw).hexdigest(), height=40, width=60)
    assert engine([row])[0]["error"] == "select_one_line"
    row["field"] = True
    assert engine([row])[0]["text"] == "A B"
    for wrong in (
        dict(last, confidence=0.2),
        dict(last, box=[40, 4, 53, 18]),
        dict(last, box=[24, 25, 50, 39]),
        dict(last, box=[18, 4, 50, 18]),
    ):
        payload["lines"] = [first, wrong]
        assert engine([row])[0]["error"] == "select_one_line"

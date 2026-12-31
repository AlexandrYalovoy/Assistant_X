English | [Русский](STAGE-86-GPU-OCR-TWO-REPAIRS.ru.md)

# Stage 86 · Verified GPU OCR and two text repairs

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 85](STAGE-85-OCR-SIX-REVIEW.md). No new model conversations, model downloads, full rebuild or push were performed.

## Decision

**The earlier statement that no GPU was available was wrong. Existing PP-OCRv5 models were found and verified on `cuda:0`. GPU recognition improved two pages enough to apply; four other pages remain unchanged.**

## 1. Environment and models

PyTorch detects an NVIDIA GeForce RTX 5080 Laptop GPU with CUDA. The previously used PP-OCRv5 model directory was recovered from the existing audit history, and the model verification completed on `cuda:0`. No models or packages were downloaded. `onnxruntime-gpu` was not required for this Torch route.

## 2. GPU results and acceptance

- `N-00649-76` and `N-00649-144`: **86.1 → 93.6**, with 7.6 % unknown words. Both GPU texts were applied.
- `N-00649-79` and `N-00649-147`: **91.5 → 83.1**, not applied.
- `N-00649-86` and `N-00649-154`: **87.0 → 85.9**, not applied.
- The stage-85 CPU alternatives remain rejected; no worse text was inserted.

Incremental build updated two pages and created four fragments. Embedding computed two fragments and reused two from cache, producing **1,149,230 vectors**. Exact searches return the correct PDF page 1 for both repairs, and doctor reports `ok=true`.

## 3. Next work

Four pages still need better scans, further GPU review or manual verification. Continue colleague documentation separately. The earlier full fast check passed 2,711 tests; no new code change was required for the GPU repair itself.

[Stage 85](STAGE-85-OCR-SIX-REVIEW.md) · [Results index](README.md) · [Audit index](../README.md)

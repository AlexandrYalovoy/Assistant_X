English | [Русский](STAGE-87-GPU-PROVENANCE.ru.md)

# Stage 87 · Provenance of the GPU pipeline and release state

31 December 2026. Branch `kimi/pipeline-rebuild-qualification`. Continues [stage 86](STAGE-86-GPU-OCR-TWO-REPAIRS.md). No new model conversations, model downloads, full rebuild or push were performed.

## Decision

**The GPU work exists in Git and the existing models work, but the pipeline must not be called fully accepted. Release 0.9.1 contains the functional GPU code, while the visual no-go and the deliberate opt-in review mode remain. The current working branch contains additional post-release changes.**

## 1. Provenance map

| Item | Verified state |
| --- | --- |
| Functional GPU/OCR commits | Included in `main` and tag `v0.9.1`: `d92ddf0` and `2c71798` are ancestors of `e41d8c2`. |
| Work after `d92ddf0` on the other GPU branch | Documentation and one test adjustment, not a new production GPU pipeline. |
| Existing PP-OCRv5 models | Recovered from the existing audit history and verified on `cuda:0`; no download was needed. |
| Controlled recovery evidence | Stage 63: 36/36 calls selected CUDA, repeatable transcripts, zero process failures. |
| Visual correctness | Stage 60 remains `no-go`: only 2 supported pages of 24; full replacement by GPU text is not authorized. |
| Delivery contract | Stage 61 marks unverified pages as leads and requires original reading; this does not improve OCR. |
| Current working branch | Adds `51690eb` and subsequent audit documents after tag `v0.9.1`. |

## 2. Configuration is not lost

`OCR_ENGINE` is unset, so the current default is CPU. This matches the documented stage-60 decision: CPU remains the default and GPU review is an opt-in channel, not an automatic quality improvement. The model directory used by the controlled recovery experiment is the same one verified in stage 86.

A successful GPU recognition run proves that the model and device work. It does not prove visual correctness of every page or independent answer quality. The two stage-86 text repairs are local improvements, not a new full-pipeline acceptance.

## 3. What remains unproven

- The full 30-question release gate was not run; only reduced ten-case acceptance passed.
- Independent live answers after the installed update were not re-run for the GPU route.
- The visual no-go and full-rebuild prohibition remain in force.
- `51690eb` is tested locally but is not yet merged into `main` or included in tag `v0.9.1`.

Therefore the correct statement is: **the work and tools are preserved and mostly included in release 0.9.1, but the release does not certify the entire GPU pipeline. No new acceptance work should be repeated merely to rediscover this state.**

[Stage 86](STAGE-86-GPU-OCR-TWO-REPAIRS.md) · [Results index](README.md) · [Audit index](../README.md)

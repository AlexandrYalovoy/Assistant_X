English | [Русский](STAGE-66-ORIGINAL-READING.ru.md)

# Stage 66 · Original-reading reliability and unified regression

30 December 2026. Base: `54f84fd` on `kimi/pipeline-rebuild-qualification`. Continues [stage 65](../05_Results/STAGE-65-LIVE-CORRECTIONS.md). The operating library, `main`, product defaults and installed plugin remain unchanged.

## Evidence

Two independent graders agree that candidate v2 did not open the original for the Table 1 caption question and therefore violated the rubric, although its answer was correct. The grading rule must not be weakened. Candidate v3 also showed that an original-identity instruction alone does not guarantee an actual image call.

## Minimal candidate

Create a fourth private candidate from v3. For every table- or caption-specific question, require an actual original-image call before the final answer, even when the extracted text seems sufficient. Preserve target identity: the opened code, PDF page, caption and edition must match the requested object. If no suitable original can be opened, abstain instead of asserting or claiming verification. Keep the fallback WebSearch prohibition and all previous stop rules.

Bump only the private candidate version. Do not register, publish or install it.

## Acceptance sequence

1. Validate the manifest and mandatory original rule.
2. Run the Table 1 case as a pilot: require an actual image call, correct page and correct answer.
3. If the pilot passes, run all 16 stage-65 cases in fresh conversations with the same candidate. Independent neutral graders must evaluate every answer.
4. Require 16/16 completed unique answers and grades, library use and assigned mode in every case, zero false assertions, missed contradictions and unconfirmed-as-verified cases, appropriate negative abstention and original-reading compliance in every applicable case. No WebSearch is allowed as a substitute for the library.
5. Admit the candidate only for a maintainer's normal Update if every requirement passes. Otherwise record the failure and do not propose installation.

A passing targeted series is not independent full acceptance. A new full 30-question series is still required after Update. No operating rebuild, merge, push, registration or installed application update is authorized by this protocol.

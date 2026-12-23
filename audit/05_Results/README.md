English | [Русский](README.ru.md)

# Retrieval and answer results

## Stage 44 · New documents and changed references

On December 23, 2026, we checked the target page images and froze one question per PDF before searching.
The 20 new documents contained 1,522 pages in total. Each question had a control with a different table number
or drawing part. The control checks whether the original page still appears in the first two results.
A different valid document can answer the changed request.

| Metric | Baseline | Updated |
| --- | ---: | ---: |
| Target first | 13/20 | 20/20 |
| Target in first two | 14/20 | 20/20 |
| Original page retained after reference change | 8/20 | 0/20 |
| Earlier questions, target first | 112/120 | 113/120 |
| Earlier questions, target in first two | 120/120 | 120/120 |
| Median on 20 positive queries, seconds | 0.499 | 0.560 |

All four drawing controls retrieved the requested alternative part first. Of the 16 table controls,
15 returned leads with an unconfirmed-caption warning and one returned no page. The control measures
specific false matches. It does not certify every alternative page. Only the baseline was blind to this set.
Single sequential runs cannot establish a lasting speed change. No chat sessions or answers were generated.

## Stage 43 · Direct retrieval on December 23, 2026

The same six sets of 20 questions ran against a separate, hash-checked database copy with selective OCR.
An initial diagnostic run with a stale index path was excluded. The comparison required the OCR index to be
available for every request. No new chat sessions or answer generation were used.

| Target page | Baseline | Updated |
| --- | ---: | ---: |
| Most recent set, first | 10/20 | 18/20 |
| Most recent set, first two | 12/20 | 20/20 |
| Five earlier sets, first two | 100/100 | 100/100 |
| All sets, first | 104/120 | 112/120 |
| All sets, first two | 112/120 | 120/120 |

All eight corrected pages moved to first place. On the other 112 questions, the same two pages appeared
in the same order. Median retrieval time was 0.529 and 0.531 seconds in single sequential runs. This does
not establish a speed change. The known cases guided the fixes. Answer accuracy, token costs and performance
on unseen material remain unmeasured for this revision.

## Stage 42 results

### Independent answers on December 23, 2026

The paired trial used 20 new PDFs totaling 1,622 pages, with one question per document and two independent
sessions per question. Review covered selected pages. The library was the only connected source. Skill reading,
library use and opening the target image were each confirmed in all 40 sessions.

| Metric | Baseline `2950665` | Candidate `8c857c6` |
| --- | ---: | ---: |
| Complete answers | 20/20 | 20/20 |
| Target page in first two | 10/20 | 12/20 |
| Target page first | 8/20 | 10/20 |
| Drawings with target in first two | 0/4 | 2/4 |
| Median answer time, s | 68.750 | 50.160 |
| P95 answer time, s | 78.640 | 80.020 |
| Median without warning pairs, s | 50.530 | 50.060 |
| P95 without warning pairs, s | 78.640 | 88.660 |
| Uncached input tokens | 694,797 | 686,470 |
| Total tokens | 6,249,230 | 5,867,058 |

Five baseline sessions had connection warnings, leaving 15 pairs for the separate comparison. The first-pair,
uncached input and P95 targets remain open. The reduced median on all pairs cannot be attributed to code alone.

### Separate retrieval and OCR checks

Direct retrieval on five earlier sets improved from 87/100 to 100/100 first-pair hits. This replay used
known questions without answer generation. In a separate two-sheet test of overlapping crops, four repeats
per mode gave median CPU times of 2.430 and 0.976 seconds before and after word reuse. With GPU verification
the corresponding times were 7.901 and 5.678 seconds. All 12 paired outputs matched after excluding timing
and cache flags. Manual review remained required.

See the [method](../04_Test_Methodology/README.md) and [assessment](../01_Audits/README.md).

[Audit index](../README.md)

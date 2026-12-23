English | [Русский](README.ru.md)

# Stage 42 results

## Independent answers on December 23, 2026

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

## Separate retrieval and OCR checks

Direct retrieval on five earlier sets improved from 87/100 to 100/100 first-pair hits. This replay used
known questions without answer generation. In a separate two-sheet test of overlapping crops, four repeats
per mode gave median CPU times of 2.430 and 0.976 seconds before and after word reuse. With GPU verification
the corresponding times were 7.901 and 5.678 seconds. All 12 paired outputs matched after excluding timing
and cache flags. Manual review remained required.

See the [method](../04_Test_Methodology/README.md) and [assessment](../01_Audits/README.md).

[Audit index](../README.md)

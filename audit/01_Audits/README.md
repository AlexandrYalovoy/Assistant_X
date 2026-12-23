English | [Русский](README.ru.md)

# Audit findings through stage 43

## Current retrieval status

All eight missed pages now rank first on the same questions. The first two results on the 100 earlier cases
were unchanged. This establishes regression coverage on the known sets. Unseen documents, false promotions
and the effect on answers still need independent testing. A cloned OCR index can silently drop out of search
if it references an old absolute database path. Verify the snapshot and require an active OCR index in every trial.

## Stage 42 retrieval and answer quality

Both versions produced 20 complete answers in 20 independent sessions per version. The candidate retrieved the
target page among its first two pages in 12 cases. In five of the eight misses, both pages came from other
documents. In three, the correct document appeared on the wrong page. Follow-up searches and opening the page
image helped recover the answers. The two additional early hits came from one family of drawings.

## OCR and evidence

A confident reading still needs the correct row, column, inherited header and unit. Keep source notation alongside
normalized search terms. Confirm exponents, minus signs, decimal points, terminal numbers and connection marks
against the image. When a drawing and a schedule disagree, report both readings with page references. The last
trial sampled selected pages and did not establish the accuracy of automatic cell binding across the library.

## Performance and release decision

Five baseline sessions reported connection warnings. On the other 15 pairs, median end-to-end time fell by less
than 1%, while tail latency rose. Repeated OCR of overlapping crops improved on two sheets. Full-library
throughput, rollback and extraction accuracy still need verification on a test copy.

See the [measurements](../05_Results/README.md) and [next checks](../02_Improvement_Plans/README.md).

[Audit index](../README.md)

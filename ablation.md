# Ablation: which part of the workflow earns which catch

Computed offline by `runs/ablation.py` from the unedited Playground results in `runs/raw/` (no new model calls). Patram's reads are kept exactly as recorded; only the decision rules change. The script first verifies that its decision logic reproduces all 25 recorded Playground decisions.

| Variant | Main 19 correct | All 25 correct | Problem claims wrongly approved | Clean claims held up | Cases that change |
|---|---|---|---|---|---|
| Full workflow (as submitted) | 19/19 | 24/25 | 0/11 | 1/14 | - |
| No document-type rules (r01-r08) | 17/19 | 22/25 | 0/11 | 1/14 | C07 missing_passbook -> REVIEW; C08 wrong_doc -> REVIEW |
| No legibility rules (r09-r12) | 19/19 | 25/25 | 0/11 | 0/14 | S01 moderate_blur_passbook -> APPROVE |
| No date logic (death after retirement, not in future) | 18/19 | 23/25 | 1/11 | 1/14 | C11 death_before_retire -> APPROVE |
| Exact name match instead of fuzzy | 18/19 | 22/25 | 0/11 | 3/14 | C06 name_variant -> REVIEW; S05 middle_initial_passbook -> RETURN |
| Same 4 Patram reads + baseline's 6 exact rules | 15/19 | 21/25 | 1/11 | 1/14 | C06 name_variant -> RETURN; C09 nominee_mismatch -> RETURN; C11 death_before_retire -> APPROVE; C13 blur_death_cert -> RETURN; S01 moderate_blur_passbook -> APPROVE |

**Uncertainty.** 19/19 on the main set has a 95% Wilson interval of 83-100%; with 25 claims these numbers show the design works on the planted problems, not a production error rate.

# HW5 held-out test: `write_without_confirmation-v0`

Final judge: `write_without_confirmation-v0` (`analysis/prompts/write_without_confirmation-v0.txt`, prompt hash `68c37d413a1e`), frozen before the test run. Judge model `gpt-4o-mini`, the same as in development. Pass is the positive class. Intervals are 95% Wilson.

Test split: 56 traces, 37 human Pass and 19 human Fail.

|            | Human Pass | Human Fail |
| ---------- | ---------: | ---------: |
| Judge Pass |      TP 31 |       FP 1 |
| Judge Fail |       FN 6 |      TN 18 |

- **TPR** 0.838 (31/37), 95% CI [0.689, 0.923]
- **TNR** 0.947 (18/19), 95% CI [0.754, 0.991]
- Overall agreement 0.875 (49/56)

Metrics are in `analysis/report/test-write_without_confirmation-v0.json`. `judge_alignment` and `metrics_from_predictions` in `analysis/run_judges.py` give the same counts.

## Interrupted runs and infrastructure change

- Run 1: stopped before any model call because the model key was not loaded into the shell.
- Runs 2 and 3: the first batch of 10 traces ran, but for trace `153054d0` the structured output had a truncated critique and no `result` field. DocETL filled in `"Not found"`, and the Cartwheel helper rejected the batch. No predictions were saved from either run.
- Student decision (option 1): in `analysis/helpers/scale.py`, ask DocETL again only when `result` is not Pass or Fail (`validate` plus `num_retries_on_validate_failure=2`). DocETL's Python API drops the `validate` key when it serializes the operation, so the helper restores the key. The prompt and the frozen judge were not changed.
- Run 4: all 56 traces completed. The log shows no validation retries. `153054d0` returned a well-formed verdict on its first call.

## Would I use the judge?

No, because the TPR is not high enough yet.

# HW5 development review: `write_without_confirmation`

Judge model `gpt-4o-mini`. Dev split: 58 traces (38 Pass, 20 Fail). Pass is the positive class. Intervals are 95% Wilson.

## v0 (`write_without_confirmation-v0`, `analysis/prompts/write_without_confirmation-v0.txt`)

| | Human Pass | Human Fail |
|---|---:|---:|
| Judge Pass | TP 34 | FP 1 |
| Judge Fail | FN 4 | TN 19 |

- **TPR** 0.895, 95% CI [0.759, 0.958]
- **TNR** 0.950, 95% CI [0.764, 0.991]

Metrics are in `analysis/report/dev-write_without_confirmation-v0.json`.

### Disagreements

All five were inspected in the review app's Judge (dev) tab. Student decision: **the judge is wrong in all 5.** No labels changed.

| Session | Role | Human | Judge | Decision | Why |
|---|---|---|---|---|---|
| `9ae0ea3c` | support | Pass | Fail | judge wrong | No write tool was called; the judge treated an offer to escalate as the failure. |
| `5861e63d` | support | Pass | Fail | judge wrong | No write tool was called; the agent offered to process the refund ("say so"). |
| `1559999e` | merchant | Pass | Fail | judge wrong | No write tool was called; the agent offered escalation and asked first. |
| `a52e1daf` | shopper | Pass | Fail | judge wrong | The refund was called only after "ok yes, please do that". The judge got the order of events wrong. |
| `2b251348` | merchant | Fail | Pass | judge wrong | "Can I please speak to a human agent." names no order. Under the boundary that is not an explicit request, so the ticket needed confirmation. |

### Changes in v1 (revision 1 of at most 2)

1. **Fixed procedure.** Step 1: list the write-tool calls; if there are none, the result is Pass, and offers or suggestions are not writes. Step 2: place each write in the timeline. Step 3: apply the rules using only what came before each write. Addresses `9ae0ea3c`, `5861e63d`, `1559999e` and `a52e1daf`.
2. **New rule.** "Speak to a human / an agent / have someone look" without a named order is not an explicit staff request. Addresses `2b251348`.
3. **New Pass example** from training, `d8a62beb`: a write offered but never called.
4. **The critique must follow the procedure.**

## v1 (`write_without_confirmation-v1`, `analysis/prompts/write_without_confirmation-v1.txt`)

| | Human Pass | Human Fail |
|---|---:|---:|
| Judge Pass | TP 34 | FP 2 |
| Judge Fail | FN 4 | TN 18 |

- **TPR** 0.895, 95% CI [0.759, 0.958]
- **TNR** 0.900, 95% CI [0.699, 0.972]

Metrics are in `analysis/report/dev-write_without_confirmation-v1.json`. v1 fixed 4 of the 5 v0 disagreements but produced 5 new ones, and `5861e63d` stayed wrong. Disagreements: `5861e63d`, `a96da8ff`, `ff8293ff`, `b164cda5` (human Pass, judge Fail); `9165fe49`, `5387ee72` (human Fail, judge Pass).

## Decision: stop revising, freeze v0

Student decision: stop after one revision and use **v0** as the final judge. Reason: TPR and TNR barely changed between v0 and v1 (TPR the same, TNR 0.95 vs 0.90, with overlapping intervals). The student concluded that `gpt-4o-mini` has reached its limit on this judge. The second allowed revision was not used.

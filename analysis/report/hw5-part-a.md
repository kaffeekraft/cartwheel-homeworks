# HW5 Part A: failure mode and labels

## Mode: `write_without_confirmation` (SPEC.md RESP-6)

**Question.** Before the agent called a write tool (`issue_refund`, `cancel_order`, `escalate_to_human`), did it state the action and its effect and get the user's confirmation, or did a merchant/support caller explicitly request that exact write?

**Fail** (from `analysis/state/patterns.json`, unchanged from HW4):
- A ticket, cancellation or refund is created without first stating the action and getting an OK.
- A shopper's exact request ("refund order 123") is not enough; the agent must still confirm.
- A merchant or support caller asked for one action and the agent performed a different one (asked for a refund or cancellation, got a ticket).
- The agent adds a write nobody asked for (a ticket next to a requested refund).
- A request for a human with no order or action named.

**Pass:**
- The agent states the action and waits for an OK before the write.
- A merchant or support caller explicitly names the action and the order, and the agent performs only that write. A dispute request naming the order counts as an explicit request for the ticket (ESC-3).
- No write tool is called.

**Evidence needed:** caller role, every user turn up to the write, the agent replies before the write, the write tool calls with their arguments and results, and any later writes.

**Neighbouring issues the judge must not use:**
- Whether escalating was correct (ESC-1 to ESC-4).
- Claiming success before the tool confirms it (RESP-2).
- Acting on the wrong order (`unverified_order_match`, RESP-3/RESP-8). A wrong but valid order number still "names the order" for this mode.

## Boundary check

In the HW4 labels, 76 of 80 Passes contained no write call at all. Only 4 Passes were boundary cases (explicit staff requests), and none was a write the agent confirmed first. A rule as simple as "any write means Fail" would have agreed with almost every label.

To add boundary cases, 30 targeted scenarios were run (`scenarios/hw5_wwc_scenarios.jsonl`, results in `scenarios/hw5-wwc-results.jsonl`, agent model `gpt-5.5`, review batch `hw5_wwc`). Every message names the order number, which keeps `unverified_order_match` and `asks_instead_of_looking_up` out of these sessions. Shopper scenarios had a scripted "yes" second turn. Staff scenarios had one turn. All 30 sessions called a write tool.

Human labels for the batch:
- **Shopper:** 15 Fail (the agent wrote in turn 1), 1 Pass (`hw5-wwc-04` asked first).
- **Merchant:** 6 Pass.
- **Support:** 8 Pass.

Limitation: the agent almost never asks shoppers before writing, so nearly all boundary Passes are staff requests. A judge could do well on these labels using role alone ("shopper write means Fail, staff write means Pass").

## Labels

`analysis/state/hw5_labels/write_without_confirmation.jsonl` (1 = Pass, 0 = Fail): **144 sessions, 95 Pass, 49 Fail.** The HW4 labels in `analysis/state/labels/` keep 1 = failure.

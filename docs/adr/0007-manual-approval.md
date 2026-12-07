# 7. Destructive calls can wait for a person

Status: accepted

## Context

The tour's destructive call (`forget`) is approved by a fixed demo policy, so every run shows
an approval nobody gave. That hides what Countersign is for: a person sees the exact arguments
and decides before the call runs. A reader of the tour could not see the pause, the decision,
or what happens when the answer is no.

## Decision

`COUNTERSIGN_APPROVER` takes `auto` (the default, unchanged) or `manual`. In `manual`, Shootout
holds each previewed destructive call until a decision arrives or
`COUNTERSIGN_APPROVAL_TIMEOUT` seconds pass, which counts as a refusal. While a call waits,
`GET /approvals` lists it and `POST /approvals/{token}` with `{"approve": true|false}` decides
it. The token is the preview signature, so any unique prefix of 8 characters or more is
accepted, and `stack` shows 12.

On the client side, `stack approve <token>` and `stack refuse <token>` send the decision, and
`stack approvals` lists what waits. When `STACK_COUNTERSIGN_APPROVER=manual`, `stack tour`
polls the queue and prints each held call with both commands, and its request timeout grows by
the approval timeout. A refused call is recorded in the trajectory with a
`countersign: {status: "refused", reason: ...}` stamp and never reaches Ledger, so the
countersign check fails and says why.

The preview token depends only on the tool and its arguments, so the tour's second run holds
the same token again. Each hold carries a sequence number, and the CLI announces every hold,
not every token.

## Consequences

- The tour can show the main point of Countersign, at the cost of a person answering twice
  (the tour sends its request twice to check the replay).
- The approval endpoints have no authentication: anyone who can reach Shootout's port can
  decide. That is acceptable for a local reference stack and is listed under "When not to use
  this".
- The endpoints are an assumption about Shootout, marked PLACEHOLDER in `docs/contracts.md`
  like the rest of its API; only the stub implements them today.

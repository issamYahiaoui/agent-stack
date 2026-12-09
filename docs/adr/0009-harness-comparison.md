# 9. The tour runs through several harnesses, side by side

Status: accepted

## Context

Shootout exists to compare agent harnesses on the same task, but the tour sent its request
through `baseline` only. A reader saw the stack wired together and never saw the comparison
the stack is built around.

## Decision

`stack tour` takes `--harness NAME`, repeatable. The smoke test runs once. Then each harness
runs the whole tour (two runs for the replay check, the trace check, the trajectory file) with
nothing else changed, in its own root span, so each harness has its own trace in Beacon.

With one harness the output and the files are unchanged. With several, the terminal shows one
row per check and one column per harness, with the reason for each failure under the table,
and each trajectory is written as `<task_id>.<harness>.json`, so Trail scores every harness.
The JSON report keeps one list of checks for `stack contracts`; each detail starts with its
harness name.

`make compare` runs `baseline` and `pydantic-ai` against a running stack, and CI runs it after
the stub stack. The default tour stays `baseline`, so its recordings, its 13 checks and Trail's
score per commit keep one meaning.

The stub Shootout accepts the five harness names Shootout plans to ship and refuses any other
with HTTP 422. It runs the same scripted plan for each, so with the stubs the columns agree.

## Consequences

- The comparison is one command, and a harness that breaks shows in its own column.
- The harness names are an assumption about Shootout until the contract test runs against
  the real image.
- Comparing against the real image needs a cassette that holds each harness's LLM requests;
  Tape refuses anything it has not recorded, so a second harness fails its replay until then.

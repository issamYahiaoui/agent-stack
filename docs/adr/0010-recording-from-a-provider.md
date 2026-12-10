# 10. Re-recording the cassette from a real provider

Status: accepted

## Context

The tour's single LLM call is answered by Tape from `cassettes/tour.json`. That cassette was
recorded from the stub's deterministic responder, so the answer a reader sees in the tour was
never written by a model. Recording from a real provider has three traps: the cassette is keyed
by the request, which names the model; a model may answer without citing its source, which
Trail then fails; and the key must not end up in the repository.

## Decision

`make record` (`scripts/record_cassette.py`) starts the stubs with Tape in record mode and an
empty cassette. Tape forwards each new request to `PROVIDER_BASE_URL` with `LLM_API_KEY` and
asks for `PROVIDER_MODEL`, while the client keeps asking for `tour-model`. The recorded answer
reports `tour-model` as its model, so the request key, the `chat tour-model` span and the
trajectory stay the same in replay; the provider's own model name is kept beside it as
`upstream_model`.

The new cassette is installed only after a second run in strict replay passes every tour check
and Trail passes the trajectories, and after a scan confirms the key is not in the file. Where
the answers came from (provider host, model, day) is written to `cassettes/tour.meta.json`, and
the README note is rendered from it; a test fails when they disagree.

## Consequences

- CI never needs a key: it replays whatever cassette is committed, as before.
- A model that answers differently can fail the record step; the old cassette stays in place.
- The recorded `model` field is the alias, not what the provider returned. `upstream_model`
  keeps the real name, so nothing is hidden.
- The stub Tape does the recording, because CI replays with the stub. The real Tape image has
  its own record mode; using it here is part of the contract test.

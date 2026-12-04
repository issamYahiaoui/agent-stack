# 6. Every image is pinned to a released version

Status: accepted

## Context

The compose file used to pull each sibling at `latest`. A stack that passed its tour yesterday
could fail today without a single change in this repo, and nobody could tell which versions a
given run used. A bug report against "the stack" did not name the code it ran.

## Decision

Every `image:` in `docker-compose.yml` and `compose.stubs.yml` carries an explicit tag. Each
sibling defaults to a released `0.x.y` tag, the latest release when it was pinned; third-party
images keep their upstream version tags; only the two images this repo builds itself use
`:local`. The `*_IMAGE` variables still override any sibling, for testing a newer release before
bumping the default.

The pins appear in three places: `docker-compose.yml`, `.env.example` and `docs/contracts.md`.
`tests/unit/test_image_pins.py` fails when any image uses `latest` or no tag, when a sibling
tag is not a `0.x.y` release, or when the three files disagree.

## Consequences

- One checkout always describes one exact stack, and the contract test reports against
  named versions.
- New sibling releases do not arrive on their own: a bump is a one-line change per sibling in
  each of the three files, reviewed like any other change.
- That each release version is published as an image tag of the same name is not verified
  from this repo yet; `make contract` confirms it when it can pull the images.

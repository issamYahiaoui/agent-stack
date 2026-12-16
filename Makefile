.PHONY: live-tour dev up up-stubs compare evals logs contract record down smoke tour test lint typecheck format stats stats-check bench bench-compose demo walkthrough site links browser screenshots

STUBS := -f docker-compose.yml -f compose.stubs.yml

# Trail tags its evaluation events with this commit; `make evals` looks for it.
GIT_COMMIT ?= $(shell git rev-parse HEAD 2>/dev/null || echo unknown)
export GIT_COMMIT

dev:            ## run every stub as a local process (no Docker); then `make tour`
	scripts/run_stubs.sh

# The services start in the background; the tour (`stack`) and then Trail run in the
# foreground, each in its own `up`, so stopping one never stops Beacon while Trail is still
# sending its events. The services keep running for Grafana until `make down`.
define run_stack
	docker compose $(1) up $(2) --detach beacon shootout
	docker compose $(1) up $(2) --no-deps --exit-code-from stack stack
	docker compose $(1) up --no-deps --exit-code-from trail trail
endef

up:             ## the real stack: published sibling images (placeholders, see docs/contracts.md)
	$(call run_stack,,)

up-stubs:       ## the same stack with the contract stubs in place of the siblings
	$(call run_stack,$(STUBS),--build)

HARNESSES ?= baseline pydantic-ai

compare:        ## after `make up` or `make up-stubs`: the tour through each of HARNESSES, side by side
	docker compose run --rm --no-deps stack tour $(foreach h,$(HARNESSES),--harness $(h))

evals:          ## after `make up` or `make up-stubs`: Trail's evaluation events are in Beacon
	docker compose run --rm --no-deps -e STACK_WAIT_SECONDS=60 stack evals

logs:           ## after `make up` or `make up-stubs`: every service's log lines are in Loki, linked to traces
	uv run python scripts/check_logs.py

contract:       ## the real images (needs a registry login): which PLACEHOLDERs they confirm
	scripts/contract_test.sh out/contract

# Passed to the recorder through the environment, so the key is never on a command line.
# Exported only when set: an empty LLM_API_KEY would reach every other recipe's stubs.
$(foreach v,PROVIDER_BASE_URL LLM_API_KEY PROVIDER_MODEL,$(if $($(v)),$(eval export $(v))))

record:         ## re-record cassettes/tour.json: PROVIDER_BASE_URL=... LLM_API_KEY=... PROVIDER_MODEL=...
	@PYTHONPATH=stubs:scripts HARNESSES="$(HARNESSES)" uv run python scripts/record_cassette.py

down:
	docker compose $(STUBS) down -v

smoke:          ## health of every service in a running stack
	uv run stack smoke

tour:           ## the tour request against a running stack
	uv run stack tour

test:
	uv run pytest --cov --cov-report=term --cov-report=xml
	node --test --test-reporter=dot tests/worker/*.test.ts

lint:
	uv run ruff check .
	uv run ruff format --check .
	pnpm exec eslint worker tests/worker
	pnpm exec prettier --check worker tests/worker

typecheck:
	uv run pyright
	pnpm exec tsc -p .

format:
	uv run ruff format .
	uv run ruff check --fix .
	pnpm exec prettier --write worker tests/worker

bench:          ## performance rows: bench/results/bench.json
	PYTHONPATH=stubs uv run python scripts/bench.py

bench-compose:  ## cold start: `up` to a passing smoke test, 30 runs: bench/results/compose.json
	docker compose $(STUBS) build shootout
	docker compose $(STUBS) pull --quiet beacon
	PYTHONPATH=stubs:scripts uv run python scripts/bench_compose.py

stats:          ## size, tests, deps, image size: bench/results/stats.json, then the README table
	uv run python scripts/stats.py measure
	uv run python scripts/stats.py render

stats-check:    ## fails if the README table does not match the committed results
	uv run python scripts/stats.py check

demo:           ## assets/demo.gif and its still assets/demo.png from demo/demo.tape (needs vhs, ffmpeg)
	vhs demo/demo.tape
	ffmpeg -loglevel error -y -sseof -0.5 -i assets/demo.gif -frames:v 1 assets/demo.png

walkthrough:    ## docs/walkthrough.mp4 from demo/walkthrough and docs/examples (needs playwright, ffmpeg)
	node demo/walkthrough/render.mjs

screenshots:    ## docs/screenshots from a running stack with Beacon (needs playwright)
	node demo/screenshots.mjs

links:          ## fails if a playground link in site/projects.json is dead
	uv run python scripts/check_links.py

browser:        ## the index page in Chromium: filter, map, theme (after `make site`; SITE_URL=... for a live site)
	node --test tests/browser/*.test.mjs

LIVE_URL ?= https://agent-stack.mr-issam-yahiaoui.workers.dev

live-tour:      ## the tour against the live stack on Cloudflare (LIVE_URL=... for another one)
	scripts/smoke_live.sh $(LIVE_URL)

site:           ## the static site for Cloudflare in site/dist
	uv run python scripts/build_site.py

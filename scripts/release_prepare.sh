#!/usr/bin/env bash
# Called by semantic-release (prepare step) with the next version: bump the Python version,
# then regenerate the README demo and the walkthrough video so they show this release.
set -euo pipefail
version="$1"
cd "$(dirname "$0")/.."
sed -i "s/^version = \".*\"/version = \"${version}\"/" pyproject.toml
uv lock
make demo walkthrough

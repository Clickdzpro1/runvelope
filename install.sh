#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/runvelope install-skill --directory .agents/skills
printf '\nInstalled Runvelope and its local agent skill.\nRun .venv/bin/runvelope --help to begin.\n'

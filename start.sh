#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec uv run --frozen python -m scripts.local_service start

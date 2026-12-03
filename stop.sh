#!/bin/sh
set -eu
cd "$(dirname "$0")"

if [ ! -e .welmate/instance.lock ]; then
    echo 'WelMate 未运行。'
    exit 0
fi

if [ -x .venv/bin/python ]; then
    exec .venv/bin/python -m scripts.local_service stop
fi
exec python3 -m scripts.local_service stop

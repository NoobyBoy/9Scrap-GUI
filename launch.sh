#!/usr/bin/env bash
# Set up 9Scrap-GUI if needed, then start it.
# Usage: ./launch.sh [options passed to main.py, e.g. --port 8080]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

VENV=.venv
PYTHON="$VENV/bin/python"
STAMP="$VENV/.installed-requirement.txt"

# Taipy only supports these Python versions
supported() {
    "$1" -c 'import sys; sys.exit(not (3, 9) <= sys.version_info[:2] <= (3, 12))' 2>/dev/null
}

create_venv() {
    local candidate
    for candidate in python3.12 python3.11 python3.10 python3.9 python3 python; do
        if supported "$candidate"; then
            echo "Creating $VENV with $candidate..."
            "$candidate" -m venv "$VENV"
            return
        fi
    done
    if command -v uv >/dev/null; then
        echo "Creating $VENV with uv and Python 3.12..."
        uv venv --seed --python 3.12 "$VENV"
        return
    fi
    echo "Python 3.9 to 3.12 is required, and none was found." >&2
    echo "Install Python 3.12, or install uv (https://docs.astral.sh/uv/) and" >&2
    echo "this script will use it to get Python 3.12. Then run it again." >&2
    exit 1
}

if [ ! -x "$PYTHON" ]; then
    create_venv
elif ! supported "$PYTHON"; then
    echo "$VENV does not use Python 3.9 to 3.12. Delete it and run this script again." >&2
    exit 1
fi

echo "Using $("$PYTHON" --version) from $VENV"

# Install only the first time, or when requirement.txt has changed
if ! cmp -s requirement.txt "$STAMP"; then
    echo "Installing the dependencies..."
    "$PYTHON" -m pip install --prefer-binary -r requirement.txt
    cp requirement.txt "$STAMP"
    echo "Dependencies installed."
else
    echo "Dependencies already installed."
fi

echo "Starting 9Scrap-GUI (press Ctrl+C to stop)..."
exec "$PYTHON" main.py "$@"

#!/bin/bash
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 was not found. Install Python 3.9 or later."
    read -n 1 -s -r -p "Press any key to close..."
    exit 1
fi

python3 -m furusato.web || read -n 1 -s -r -p "Failed to start. Press any key to close..."

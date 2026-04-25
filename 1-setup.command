#!/bin/bash
set -e
cd "$(dirname "$0")"

echo "==> Setting up teslareceipts"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 not found. Install from https://www.python.org/downloads/macos/ and re-run."
  read -n 1 -s -r -p "Press any key to close..."
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Creating Python virtualenv at .venv ..."
  python3 -m venv .venv
fi

echo "Installing dependencies ..."
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt

if [ ! -f credentials.json ]; then
  cp credentials.example.json credentials.json
  echo
  echo "Created credentials.json — opening it now."
  echo "Fill in client_id and client_secret, save, then run 2-keygen.command."
  open -t credentials.json
else
  echo "credentials.json already exists — leaving as-is."
fi

echo
echo "Setup done."
read -n 1 -s -r -p "Press any key to close..."

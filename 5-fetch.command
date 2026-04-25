#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Run 1-setup.command first."
  read -n 1 -s -r -p "Press any key to close..."
  exit 1
fi
.venv/bin/python tesla_receipts.py fetch
echo
echo "CSV is at: $(pwd)/receipts.csv"
read -n 1 -s -r -p "Press any key to close..."

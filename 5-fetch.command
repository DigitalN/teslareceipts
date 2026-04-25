#!/bin/bash
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Run 1-setup.command first."
  read -n 1 -s -r -p "Press any key to close..."
  exit 1
fi
.venv/bin/python tesla_receipts.py fetch
EXIT=$?
echo
if [ $EXIT -eq 0 ]; then
  echo "CSV is at: $(pwd)/receipts.csv"
else
  echo "(script exited with code $EXIT — read the error above)"
fi
read -n 1 -s -r -p "Press any key to close..."

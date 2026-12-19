#!/usr/bin/env python3
"""Write the table of all lane files (region, data date, ways, size) as Markdown.

    status.py out/ > STAND.md
"""

import gzip
import json
import os
import sys

folder = sys.argv[1]
print("# Stand der Spurdaten\n")
print("| Region | Datenstand | Wege | Größe |")
print("|---|---|---:|---:|")
for name in sorted(os.listdir(folder)):
    if not name.endswith(".jsonl.gz"):
        continue
    path = os.path.join(folder, name)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        head = json.loads(f.readline())
    print(f"| {head['region']} | {head['date'][:10] or 'unbekannt'} | {head['ways']} | {os.path.getsize(path) / 1e6:.2f} MB |")
print("\nDaten © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), ODbL 1.0.")

#!/usr/bin/env python3
"""Split a country lane file into one file per state, using Geofabrik .poly borders.

    split.py out/lanes-germany.jsonl.gz poly/ --prefix germany --out out/

writes out/lanes-germany-<state>.jsonl.gz for every poly/<state>.poly. A way goes into every
state that holds at least one of its points, so ways across a border are in both, whole.

This works on the small lane file instead of the full extract: cutting the 4.5 GB Germany
extract into 16 states with osmium needs more memory than a GitHub runner has.
"""

import argparse
import gzip
import json
import os

import numpy as np
import shapely
from shapely.geometry import Polygon


def read_poly(path):
    """Geofabrik/Osmosis polygon file: rings of "lon lat" lines, holes marked with "!"."""
    with open(path, encoding="utf-8") as f:
        lines = [line.strip() for line in f]
    outer, holes = [], []
    i = 1  # first line: the polygon's name
    while i < len(lines) and lines[i] != "END":
        hole = lines[i].startswith("!")
        i += 1
        ring = []
        while lines[i] != "END":
            lon, lat = lines[i].split()[:2]
            ring.append((float(lon), float(lat)))
            i += 1
        i += 1
        if len(ring) >= 3:
            (holes if hole else outer).append(Polygon(ring).buffer(0))
    area = shapely.union_all(outer)
    if holes:
        area = area.difference(shapely.union_all(holes))
    return area


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("lanes", help="Lane file of the whole country (from extract.py)")
    parser.add_argument("polys", help="Directory with one <state>.poly per state")
    parser.add_argument("--prefix", required=True, help="Region id of the country, e.g. germany")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    with gzip.open(args.lanes, "rt", encoding="utf-8") as f:
        header = json.loads(f.readline())
        lines = [line for line in f if line.strip()]

    # All points of all ways in one array; starts[k] is the first point of way k.
    lats, lons, starts = [], [], []
    for line in lines:
        starts.append(len(lats))
        for lat, lon in json.loads(line)["g"]:
            lats.append(lat)
            lons.append(lon)
    lats = np.array(lats)
    lons = np.array(lons)
    starts = np.array(starts)

    os.makedirs(args.out, exist_ok=True)
    for name in sorted(os.listdir(args.polys)):
        if not name.endswith(".poly"):
            continue
        state = name[:-len(".poly")]
        area = read_poly(os.path.join(args.polys, name))
        shapely.prepare(area)
        inside = shapely.contains_xy(area, lons, lats)
        # A way belongs to the state if any of its points is inside.
        hits = np.add.reduceat(inside.astype(np.int32), starts) > 0
        region = f"{args.prefix}-{state}"
        out = os.path.join(args.out, f"lanes-{region}.jsonl.gz")
        with gzip.open(out, "wt", encoding="utf-8", compresslevel=9) as o:
            o.write(json.dumps({"v": header.get("v", 1), "region": region, "date": header.get("date", ""),
                                "ways": int(hits.sum())}, separators=(",", ":")))
            o.write("\n")
            for line, hit in zip(lines, hits):
                if hit:
                    o.write(line if line.endswith("\n") else line + "\n")
        print(f"{region}: {int(hits.sum())} ways, {os.path.getsize(out) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()

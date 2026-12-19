#!/usr/bin/env python3
"""Pull the lane data MotoNav needs out of an OpenStreetMap extract.

The map tiles and the BRouter routing data both leave out the lane arrows (turn:lanes) and the
destinations per lane, so MotoNav gets them from a small file per region instead. This script
writes that file and a short report on how well the region is covered.

    extract.py --region bayern filtered.osm.pbf full.osm.pbf --out lanes-bayern.jsonl.gz

filtered.osm.pbf holds only the ways with lane tags (osmium tags-filter), so reading it with
node locations stays cheap. full.osm.pbf is read once more without locations for the coverage
numbers; without it (a state cut from the filtered Germany file) the report is left out and
--date gives the data date.

Output: gzip, one JSON object per line. The first line describes the file:
    {"v":1,"region":"bayern","date":"2026-12-03T20:21:02Z","ways":41234}
then one line per way:
    {"id":123,"t":{"highway":"primary","turn:lanes":"left|through"},"g":[[48.13512,11.58198],...]}
Coordinates are rounded to 5 decimals (about 1 m). Data © OpenStreetMap contributors, ODbL.
"""

import argparse
import collections
import gzip
import json
import os

import osmium

LANE_PREFIXES = ("turn:lanes", "destination:lanes", "destination:ref:lanes")
KEEP = {"highway", "oneway", "junction", "lanes", "lanes:forward", "lanes:backward", "ref", "name"}
CLASSES = [
    "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
    "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified", "residential",
]


def has_lane_data(tags) -> bool:
    return any(t.k.startswith(LANE_PREFIXES) for t in tags)


def number(value) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def multi_lane(tags) -> bool:
    """At least two lanes in one direction: only there lane arrows can help."""
    lanes = number(tags.get("lanes"))
    oneway = tags.get("oneway") in ("yes", "1", "-1") or tags.get("junction") == "roundabout" \
        or tags.get("highway") in ("motorway", "motorway_link", "trunk_link", "primary_link")
    if oneway and lanes >= 2:
        return True
    return lanes >= 4 or number(tags.get("lanes:forward")) >= 2 or number(tags.get("lanes:backward")) >= 2


class Extract(osmium.SimpleHandler):
    def __init__(self, out):
        super().__init__()
        self.out = out
        self.ways = 0
        self.nodes = 0
        self.skipped = 0

    def way(self, w):
        if "highway" not in w.tags or not has_lane_data(w.tags):
            return
        try:
            geom = [[round(n.lat, 5), round(n.lon, 5)] for n in w.nodes]
        except osmium.InvalidLocationError:
            self.skipped += 1
            return
        tags = {t.k: t.v for t in w.tags if t.k in KEEP or t.k.startswith(LANE_PREFIXES)}
        self.out.write(json.dumps({"id": w.id, "t": tags, "g": geom}, ensure_ascii=False, separators=(",", ":")))
        self.out.write("\n")
        self.ways += 1
        self.nodes += len(geom)


class Coverage(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.all = collections.Counter()
        self.multi = collections.Counter()
        self.arrows = collections.Counter()
        self.multi_arrows = collections.Counter()
        self.destinations = collections.Counter()

    def way(self, w):
        cls = w.tags.get("highway")
        if cls not in CLASSES:
            return
        arrows = any(t.k.startswith("turn:lanes") for t in w.tags)
        many = multi_lane(w.tags)
        self.all[cls] += 1
        self.arrows[cls] += arrows
        self.multi[cls] += many
        self.multi_arrows[cls] += many and arrows
        self.destinations[cls] += any(t.k.startswith(("destination:lanes", "destination:ref:lanes")) for t in w.tags)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("filtered")
    parser.add_argument("full", nargs="?")
    parser.add_argument("--region", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--date", help="Date of the OSM data, if there is no full extract to read it from")
    parser.add_argument("--summary", help="Markdown report is appended here (e.g. $GITHUB_STEP_SUMMARY)")
    args = parser.parse_args()

    date = args.date or (osmium.io.Reader(args.full, osmium.osm.osm_entity_bits.NOTHING).header().get(
        "osmosis_replication_timestamp", "") if args.full else "")

    body = args.out + ".body"
    with open(body, "w", encoding="utf-8") as tmp:
        extract = Extract(tmp)
        extract.apply_file(args.filtered, locations=True)
    with gzip.open(args.out, "wt", encoding="utf-8", compresslevel=9) as out, open(body, encoding="utf-8") as tmp:
        out.write(json.dumps({"v": 1, "region": args.region, "date": date, "ways": extract.ways}, separators=(",", ":")))
        out.write("\n")
        for line in tmp:
            out.write(line)
    raw = os.path.getsize(body)
    os.remove(body)
    print(f"{args.region}: {extract.ways} ways, {os.path.getsize(args.out) / 1e6:.2f} MB")
    if not args.full:
        return

    cov = Coverage()
    cov.apply_file(args.full)

    lines = [
        f"## Spurdaten {args.region}",
        "",
        f"Stand der OSM-Daten: {date or 'unbekannt'}",
        "",
        f"- Wege mit Spurangaben: **{extract.ways}** ({extract.nodes} Punkte, {extract.skipped} ohne Geometrie übersprungen)",
        f"- Datei: **{os.path.getsize(args.out) / 1e6:.2f} MB** gzip ({raw / 1e6:.2f} MB entpackt)",
        "",
        "| Straßenart | Wege | mit Spurpfeilen | mehrspurig | davon mit Spurpfeilen | Ziele je Spur |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for cls in CLASSES:
        n = cov.all[cls]
        if not n:
            continue
        m = cov.multi[cls]
        share = f"{cov.multi_arrows[cls] / m:.0%}" if m else "–"
        lines.append(f"| {cls} | {n} | {cov.arrows[cls]} ({cov.arrows[cls] / n:.1%}) | {m} | {cov.multi_arrows[cls]} ({share}) | {cov.destinations[cls]} |")
    lines += ["", "Mehrspurig: mindestens zwei Spuren in einer Richtung. Nur dort helfen Spurpfeile.", ""]
    report = "\n".join(lines)
    print(report)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as s:
            s.write(report + "\n")


if __name__ == "__main__":
    main()

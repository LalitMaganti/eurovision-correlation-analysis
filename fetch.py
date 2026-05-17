"""Fetch Eurovision voting data from EurovisionAPI/dataset and write a single
flat votes.csv covering 2016-2025 (skipping 2020, cancelled).

Source: https://github.com/EurovisionAPI/dataset

Output columns:
    year, voter, recipient, total_points, jury_points, tele_points

`voter` and `recipient` are lowercase ISO-3166-1 alpha-2 country codes
("se", "ua"), plus "wld" for the Rest of the World televote (2023+).

Run:
    python3 fetch.py
"""

import csv
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen


YEARS = [y for y in range(2016, 2026) if y != 2020]
REPO_API = "https://api.github.com/repos/EurovisionAPI/dataset"
RAW = "https://raw.githubusercontent.com/EurovisionAPI/dataset/main"
OUT = Path(__file__).parent / "votes.csv"


def get_json(url):
    req = Request(url, headers={"Accept": "application/vnd.github+json",
                                "User-Agent": "eurovision-correlation-analysis"})
    with urlopen(req) as r:
        return json.load(r)


def fetch_year(year):
    """Return list of dicts (year, voter, recipient, total_points, jury_points, tele_points)."""
    contestants_dir = get_json(f"{REPO_API}/contents/data/senior/{year}/contestants")
    id_to_cc = {}
    for entry in contestants_dir:
        name = entry["name"]
        if "_" not in name:
            continue
        cid_str, cc = name.split("_", 1)
        id_to_cc[int(cid_str)] = cc.lower()

    final = get_json(f"{RAW}/data/senior/{year}/rounds/final.json")
    if not final or "performances" not in final:
        return []

    rows = []
    for p in final["performances"]:
        recipient = id_to_cc.get(p["contestantId"])
        if not recipient:
            continue
        # Build channel -> {voter_cc: points}
        by_channel = {}
        for s in p.get("scores", []):
            by_channel[s["name"]] = {k.lower(): v for k, v in s["votes"].items()}

        all_voters = set()
        for c in by_channel.values():
            all_voters.update(c.keys())

        for voter in sorted(all_voters):
            total = by_channel.get("total", {}).get(voter, 0)
            jury = by_channel.get("jury", {}).get(voter, "")
            tele = by_channel.get("public", {}).get(voter, "")
            rows.append({
                "year": year,
                "voter": voter,
                "recipient": recipient,
                "total_points": total,
                "jury_points": jury,
                "tele_points": tele,
            })
    return rows


def main():
    all_rows = []
    for y in YEARS:
        print(f"Fetching {y}...", file=sys.stderr)
        rows = fetch_year(y)
        print(f"  {len(rows)} rows", file=sys.stderr)
        all_rows.extend(rows)
        time.sleep(0.2)  # be polite to the GitHub API

    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "year", "voter", "recipient",
            "total_points", "jury_points", "tele_points",
        ])
        w.writeheader()
        for r in all_rows:
            w.writerow(r)
    print(f"Wrote {len(all_rows)} rows to {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()

"""Sanity-check votes.csv built by fetch.py.

Two checks per year:
  - each voter awards exactly {1,2,3,4,5,6,7,8,10,12} in each channel
    (jury and televote), summing to 58
  - the total_points cell is jury_points + tele_points

Allowed exceptions:
  - "wld" (Rest of the World) televote has no jury (started in 2023)
  - 2022 had 6 substituted juries (az, ge, me, pl, ro, sm); the
    substituted votes still obey the {1..12} distribution so this won't trip

Run:
    python3 verify.py
"""

import csv
from collections import defaultdict
from pathlib import Path

EXPECTED = sorted([1, 2, 3, 4, 5, 6, 7, 8, 10, 12])
CSV = Path(__file__).parent / "votes.csv"


def _f(v):
    return float(v) if v not in ("", None) else 0.0


def check_year(rows, year):
    voters = sorted({r["voter"] for r in rows})
    recipients = sorted({r["recipient"] for r in rows})

    issues = []
    for voter in voters:
        for ch, col in (("jury", "jury_points"), ("tele", "tele_points")):
            pts = []
            for r in rows:
                if r["voter"] != voter:
                    continue
                p = _f(r[col])
                if p > 0:
                    pts.append(int(p) if p.is_integer() else p)
            pts_sorted = sorted(pts)
            if pts_sorted == EXPECTED:
                continue
            if not pts_sorted and voter == "wld" and ch == "jury":
                continue  # expected
            issues.append(f"  {voter} {ch}: got {pts_sorted} sum={sum(pts_sorted):g}")

    mismatches = 0
    for r in rows:
        j = _f(r["jury_points"])
        t = _f(r["tele_points"])
        tot = _f(r["total_points"])
        if abs(tot - (j + t)) > 0.5:
            mismatches += 1

    received = defaultdict(float)
    for r in rows:
        received[r["recipient"]] += _f(r["total_points"])
    top3 = sorted(received.items(), key=lambda x: -x[1])[:3]

    print(f"=== {year} ===")
    print(f"  voters: {len(voters)}, finalists: {len(recipients)}")
    print(f"  top 3: " + ", ".join(f"{c}({int(p)})" for c, p in top3))
    if issues:
        print(f"  {len(issues)} voter/channel anomalies:")
        for line in issues:
            print(line)
    else:
        print("  voter point distributions: OK")
    print(f"  total != jury+tele rows: {mismatches}")
    return len(issues), mismatches


def main():
    all_rows = list(csv.DictReader(CSV.open()))
    years = sorted({int(r["year"]) for r in all_rows})
    total_issues = 0
    for y in years:
        i, m = check_year([r for r in all_rows if int(r["year"]) == y], y)
        total_issues += i + m
        print()
    print(f"Grand total anomalies: {total_issues}")


if __name__ == "__main__":
    main()

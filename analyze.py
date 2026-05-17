"""Eurovision voting-quality analysis for 2016-2025.

For each voting country and each year, compute a score against the
leave-one-out final ranking, then aggregate per voter across years.

Five scoring methods are implemented:
  - eurovision   sum(awarded * loo) / max possible (the headline metric)
  - ndcg10       Normalised Discounted Cumulative Gain at rank 10
  - pearson      Pearson correlation between awarded and LOO vectors
  - overlap10    fraction of voter's top 10 that were in the actual top 10
  - least_sq     1 - L2(awarded, ideal_vote)^2 / max possible

The leave-one-out subtracts each voter's contribution from recipient
totals so voters aren't credited for points they themselves awarded.
The voter's own country is excluded from the comparison set.

Run:
    python3 analyze.py         # headline + method comparison
"""

import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

CSV = Path(__file__).parent / "votes.csv"

EUROPTS = [12, 10, 8, 7, 6, 5, 4, 3, 2, 1]
EUROPTS_COMBINED = [2 * p for p in EUROPTS]  # max award is 24 (12 jury + 12 tele)


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------

def load():
    rows = []
    with CSV.open() as f:
        for r in csv.DictReader(f):
            rows.append({
                "year": int(r["year"]),
                "voter": r["voter"],
                "recipient": r["recipient"],
                "total": float(r["total_points"] or 0),
                "jury": float(r["jury_points"] or 0),
                "tele": float(r["tele_points"] or 0),
            })
    return rows


# --------------------------------------------------------------------------
# Scoring methods. Each takes (awarded_vec, loo_vec) and returns a single
# score where higher is "more aligned with the final ranking".
# `weights` is the Eurovision point scale [12, 10, ..., 1] (or [24, 20, ..., 2]
# for combined channel).
# --------------------------------------------------------------------------

def score_eurovision(awarded, loo, weights):
    """Dot product of awarded * loo, normalised by what a perfect voter would
    score (12 to the actual top, 10 to second, etc.)."""
    num = sum(a * r for a, r in zip(awarded, loo))
    sorted_loo = sorted(loo, reverse=True)
    den = sum(weights[i] * sorted_loo[i]
              for i in range(min(len(weights), len(sorted_loo))))
    return num / den if den else 0.0


def score_ndcg10(awarded, loo, weights=None):
    """Normalised Discounted Cumulative Gain at rank 10. Position discount is
    1 / log2(position + 1)."""
    order = sorted(range(len(awarded)), key=lambda i: -awarded[i])
    dcg = sum(loo[order[i]] / math.log2(i + 2) for i in range(min(10, len(order))))
    ideal = sorted(range(len(loo)), key=lambda i: -loo[i])
    idcg = sum(loo[ideal[i]] / math.log2(i + 2) for i in range(min(10, len(ideal))))
    return dcg / idcg if idcg else 0.0


def score_pearson(awarded, loo, weights=None):
    """Pearson correlation between the awarded-points vector and the LOO totals
    vector, across all candidate countries."""
    n = len(awarded)
    mx = sum(awarded) / n
    my = sum(loo) / n
    num = sum((awarded[i] - mx) * (loo[i] - my) for i in range(n))
    dx = math.sqrt(sum((x - mx) ** 2 for x in awarded))
    dy = math.sqrt(sum((y - my) ** 2 for y in loo))
    return num / (dx * dy) if dx and dy else 0.0


def score_overlap10(awarded, loo, weights=None):
    """Fraction of the actual top 10 that the voter awarded any points to.
    Always in [0, 1]. For combined channel a voter may have awarded points to
    up to 20 distinct countries (10 in each channel) so we compare the actual
    top 10 against the set of countries the voter touched at all."""
    awarded_to = {i for i in range(len(awarded)) if awarded[i] > 0}
    actual_top = set(sorted(range(len(loo)), key=lambda i: -loo[i])[:10])
    return len(awarded_to & actual_top) / 10.0


def score_least_sq(awarded, loo, weights):
    """1 - L2(awarded, ideal_vote)^2 / max possible. The ideal vote awards
    `weights` to the LOO top countries in order. Max L2^2 is 2 * sum(w^2),
    achieved by an "inverse" vote that nobody comes close to in practice."""
    order = sorted(range(len(loo)), key=lambda i: -loo[i])
    ideal = [0.0] * len(loo)
    for slot, idx in enumerate(order[:len(weights)]):
        ideal[idx] = weights[slot]
    dist_sq = sum((a - i) ** 2 for a, i in zip(awarded, ideal))
    max_dist_sq = 2 * sum(w * w for w in weights)
    return 1.0 - dist_sq / max_dist_sq


METHODS = {
    "eurovision": score_eurovision,
    "ndcg10":     score_ndcg10,
    "pearson":    score_pearson,
    "overlap10":  score_overlap10,
    "least_sq":   score_least_sq,
}


# --------------------------------------------------------------------------
# Per-year analysis and aggregation
# --------------------------------------------------------------------------

def analyse_year(rows, channel, scorer, weights):
    voted = defaultdict(lambda: defaultdict(float))
    received = defaultdict(float)
    voters = set()
    for r in rows:
        voted[r["voter"]][r["recipient"]] += r[channel]
        received[r["recipient"]] += r[channel]
        voters.add(r["voter"])
    recipients = sorted(received.keys())

    out = []
    for voter in sorted(voters):
        awarded = voted[voter]
        loo = {c: received[c] - awarded.get(c, 0.0) for c in recipients}
        comp = [c for c in recipients if c != voter]
        if not comp:
            continue
        loo_vec = [loo[c] for c in comp]
        awarded_vec = [awarded.get(c, 0.0) for c in comp]
        out.append({
            "year": rows[0]["year"],
            "voter": voter,
            "score": scorer(awarded_vec, loo_vec, weights),
        })
    return out


def aggregate(per_year, min_years=5):
    by_voter = defaultdict(list)
    for r in per_year:
        by_voter[r["voter"]].append(r["score"])
    agg = []
    for voter, vals in by_voter.items():
        if len(vals) < min_years:
            continue
        agg.append({
            "voter": voter,
            "n": len(vals),
            "mean": mean(vals),
            "std": stdev(vals) if len(vals) > 1 else 0.0,
        })
    agg.sort(key=lambda r: -r["mean"])
    return agg


def run(rows, years, channel, scorer, weights):
    per_year = []
    for y in years:
        yr = [r for r in rows if r["year"] == y]
        per_year.extend(analyse_year(yr, channel, scorer, weights))
    return aggregate(per_year, min_years=5)


def print_table(agg, title):
    print(f"\n=== {title} ===")
    print(f"{'rk':>3}  {'voter':<6}  {'n':>2}  {'mean':>6}  {'std':>5}")
    for i, r in enumerate(agg, 1):
        print(f"{i:>3}  {r['voter']:<6}  {r['n']:>2}  {r['mean']:>6.3f}  {r['std']:>5.3f}")


def spearman_rank(r1, r2):
    """Spearman rank correlation between two {voter: rank} dicts."""
    common = set(r1) & set(r2)
    n = len(common)
    if n < 2:
        return 0.0
    return 1 - 6 * sum((r1[v] - r2[v]) ** 2 for v in common) / (n * (n * n - 1))


def print_method_comparison(rows, years):
    print("\n" + "=" * 60)
    print("METHOD COMPARISON (combined jury + tele)")
    print("=" * 60)

    rankings = {}
    for name, scorer in METHODS.items():
        agg = run(rows, years, "total", scorer, EUROPTS_COMBINED)
        rankings[name] = {r["voter"]: i for i, r in enumerate(agg)}
        top = ", ".join(r["voter"] for r in agg[:5])
        bot = ", ".join(r["voter"] for r in agg[-5:])
        print(f"\n  {name}")
        print(f"    top 5:    {top}")
        print(f"    bottom 5: {bot}")

    print("\n  Pairwise rank correlations:")
    names = list(METHODS.keys())
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            rho = spearman_rank(rankings[a], rankings[b])
            print(f"    {a:>10}  vs  {b:<10}  {rho:>+.3f}")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    rows = load()
    years = sorted({r["year"] for r in rows})
    print(f"Loaded {len(rows)} voting rows across years: {years}")
    print("Headline metric: eurovision (sum of awarded * actual, normalised)")

    for channel, weights, title in (
        ("jury",  EUROPTS,          "JURY"),
        ("tele",  EUROPTS,          "TELEVOTE"),
        ("total", EUROPTS_COMBINED, "COMBINED (jury + tele)"),
    ):
        agg = run(rows, years, channel, score_eurovision, weights)
        print_table(agg, title)

    print_method_comparison(rows, years)


if __name__ == "__main__":
    main()

# eurovision-correlation-analysis

Which country *voted* the best at Eurovision? That is, which country's allocation of points most closely matched the final ranking the contest actually ended up with?

This repo computes a per-country voting-quality score across the 2016–2025 era (9 contests under the current 50/50 jury/televote rules). Blog write-up: [lalitm.com/which-country-voted-best-at-eurovision/](https://lalitm.com/which-country-voted-best-at-eurovision/).

## Result

Under the headline metric, **Spain** has the highest mean score across 9 contests. The top 7 is tightly clustered:

| Rank | Country | Score |
|---|---|---|
| 1 | Spain | 0.815 |
| 2 | Lithuania | 0.810 |
| 3 | Belgium | 0.804 |
| 4 | Germany | 0.798 |
| 5 | Netherlands | 0.797 |
| 6 | Malta | 0.792 |
| 7 | Sweden | 0.790 |

Run `python3 analyze.py` for the full ranking, the jury-only and televote-only splits, and a side-by-side comparison of five different scoring methods (eurovision-weighted, NDCG@10, Pearson, top-10 overlap, least-squares).

## The metric

For each voting country, compute:

```
score = sum_c (awarded[c] * loo_total[c]) / max_possible
```

where:

- `awarded[c]` is the points the voter awarded to country *c*
- `loo_total[c]` is country *c*'s total points in the final, minus this voter's contribution (leave-one-out, so a voter isn't credited for points they themselves awarded)
- `max_possible` is what you'd get from a perfect ranking: 12 (or 24 for combined) to the highest LOO country, 10 (or 20) to the second, on down through Eurovision's `[12, 10, 8, 7, 6, 5, 4, 3, 2, 1]` scale

The score is in `[0, 1]`, where 1 is a perfect vote. The voter's own country is excluded from the comparison set.

## Data

All voting data comes from [EurovisionAPI/dataset](https://github.com/EurovisionAPI/dataset), the canonical scraped mirror of the EBU's published results.

The committed `votes.csv` covers 2016–2025 (excluding 2020, cancelled). To regenerate from scratch:

```sh
python3 fetch.py     # downloads and rebuilds votes.csv
python3 verify.py    # sanity-checks the rebuilt file
python3 analyze.py   # runs the analysis
```

Schema of `votes.csv`:

| column | type | meaning |
|---|---|---|
| `year` | int | contest year |
| `voter` | str | ISO-3166-1 alpha-2 of the voting country (lowercase), plus `wld` for Rest of the World |
| `recipient` | str | ISO-3166-1 alpha-2 of the country receiving points (lowercase) |
| `total_points` | int | combined jury + tele points |
| `jury_points` | int | jury-only points |
| `tele_points` | int | televote-only points |

Self-vote rows are not included (a voter can't award themselves points).

## License

Apache 2.0. See [LICENSE](./LICENSE).

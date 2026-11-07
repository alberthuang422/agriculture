#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
构建「巴西中南部榨季 4–12 月累计甘蔗压榨量」表（按榨季年，逐月累计）。

口径与 brazil_ytd_apr_dec_20261027.py 完全一致（同一 pick() 规则）：
  榨季 = 4/1 – 次年 3/31；「7 月累计」= 4/1–7/31 累计压榨量；
  取 MAPA 报表「Período final ≤ 月末」的最后一期累计数。

输出：data/fundamentals/sugar/brazil_ytd_apr_dec_crush_2015_2026.csv
用法：python scripts/brazil_ytd_crush_apr_dec_20261028.py
"""
from __future__ import annotations

import calendar
import csv
import os
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa", "mapa_hist_cumulative_long.csv")
OUT = os.path.join(ROOT, "data", "fundamentals", "sugar",
                   "brazil_ytd_apr_dec_crush_2015_2026.csv")

MONTHS = list(range(4, 13))
LATEST = date(2026, 9, 30)


def month_end(y, m):
    return date(y, m, calendar.monthrange(y, m)[1])


def load():
    recs = defaultdict(dict)
    with open(SRC, encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            recs[(r["season"], r["region"])][r["period_end"]] = r
    return recs


def pick(series, target):
    cand = [(d, r) for d, r in series.items() if d <= target.isoformat()]
    if not cand:
        return None, None
    d, r = max(cand, key=lambda x: x[0])
    return r, (target - date.fromisoformat(d)).days


def main():
    data = load()
    seasons = sorted({s for s, _ in data})
    rows, wide = [], defaultdict(dict)
    for region in ("CS", "BR"):
        for s in seasons:
            y0 = int(s.split("/")[0])
            series = data.get((s, region), {})
            if not series:
                continue
            lo, hi = date(y0, 4, 1).isoformat(), date(y0 + 1, 3, 31).isoformat()
            series = {d: r for d, r in series.items() if lo <= d <= hi}
            prev = 0.0
            for m in MONTHS:
                tgt = month_end(y0, m)
                if tgt > LATEST:
                    continue
                r, gap = pick(series, tgt)
                if r is None:
                    continue
                cum = float(r["cane_t"]) / 1e6      # Mt
                rows.append(dict(region=region, season=s, year=y0, month=m,
                                 month_label=f"{y0}-{m:02d}",
                                 cum_crush_mt=round(cum, 2),
                                 monthly_crush_mt=round(cum - prev, 2),
                                 kg_sugar_per_t=None,
                                 as_of=r["period_end"], gap_days=gap, src=r["src_file"]))
                # 出糖强度（同期，便于交叉校验）
                if cum > 0:
                    rows[-1]["kg_sugar_per_t"] = round(float(r["sugar_t"]) / (cum * 1e6) * 1000, 1)
                wide[region].setdefault(s, {})[m] = round(cum, 1)
                prev = cum

    with open(OUT, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"written {OUT} rows={len(rows)}")

    # 宽表镜像（便于画图）
    OUTW = OUT.replace(".csv", "_wide.csv")
    with open(OUTW, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["region", "season"] + [f"{m}月" for m in MONTHS])
        for region in ("CS", "BR"):
            for s in sorted(wide[region]):
                row = wide[region][s]
                w.writerow([region, s] + [row.get(m, "") for m in MONTHS])
    print(f"written {OUTW}")

    print("\nCS 4–12 月累计压榨量（Mt）")
    print(f"{'榨季':<10}" + "".join(f"{m:>9}月" for m in MONTHS))
    for s in sorted(wide["CS"]):
        row = wide["CS"][s]
        print(f"{s:<10}" + "".join(f"{row[m]:>10.1f}" if m in row else f"{'—':>10}" for m in MONTHS))


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
构建「巴西榨季 4–12 月累计糖产量」表（按榨季年，逐月累计）。

口径：
  榨季 = 4 月 1 日 – 次年 3 月 31 日（巴西中南部/全巴西标准榨季）
  「7 月累计」= 4/1–7/31 的累计产量（含 4、5、6、7 四个月）
  累计值取 MAPA 报表「Período final = m 月末」的累计数（榨季起始日起算）

输入：data/fundamentals/sugar/mapa/mapa_hist_cumulative_long.csv
输出：
  data/fundamentals/sugar/brazil_ytd_apr_dec_cumulative_2015_2026.csv  （长表）
  data/fundamentals/sugar/brazil_ytd_apr_dec_wide_2015_2026.csv        （宽表，万吨）

用法：python scripts/brazil_ytd_apr_dec_20261027.py
"""
from __future__ import annotations

import calendar
import csv
import os
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa", "mapa_hist_cumulative_long.csv")
OUT_LONG = os.path.join(ROOT, "data", "fundamentals", "sugar",
                        "brazil_ytd_apr_dec_cumulative_2015_2026.csv")
OUT_WIDE = os.path.join(ROOT, "data", "fundamentals", "sugar",
                        "brazil_ytd_apr_dec_wide_2015_2026.csv")

MONTHS = list(range(4, 13))
LATEST = date(2026, 9, 30)  # 数据截止（2026/27 榨季最新一期报表）


def month_end(y: int, m: int) -> date:
    return date(y, m, calendar.monthrange(y, m)[1])


def load():
    recs = defaultdict(dict)  # (season, region) -> {period_end: row}
    with open(SRC, encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            recs[(r["season"], r["region"])][r["period_end"]] = r
    return recs


def pick(series: dict, target: date):
    """取 period_end <= target 的最后一期；返回 (row, gap_days)。"""
    cand = [(d, r) for d, r in series.items() if d <= target.isoformat()]
    if not cand:
        return None, None
    d, r = max(cand, key=lambda x: x[0])
    gap = (target - date.fromisoformat(d)).days
    return r, gap


def main():
    data = load()
    seasons = sorted({s for s, _ in data})
    long_rows = []
    wide = defaultdict(dict)  # region -> season -> {m: value}

    for region in ("CS", "BR"):
        for s in seasons:
            y0 = int(s.split("/")[0])
            series = data.get((s, region), {})
            if not series:
                continue
            # 只保留本期榨季区间内的记录（4/1 – 次年 3/31）
            lo, hi = date(y0, 4, 1).isoformat(), date(y0 + 1, 3, 31).isoformat()
            series = {d: r for d, r in series.items() if lo <= d <= hi}
            prev_cum = 0.0
            for m in MONTHS:
                tgt = month_end(y0, m)
                if tgt > LATEST:
                    continue
                r, gap = pick(series, tgt)
                if r is None:
                    continue
                cum_s = float(r["sugar_t"]) / 1e3  # kt
                cum_c = float(r["cane_t"]) / 1e6   # Mt
                long_rows.append(dict(
                    region=region, season=s, year=y0, month=m,
                    month_label=f"{y0}-{m:02d}",
                    cum_sugar_kt=round(cum_s, 1),
                    cum_cane_mt=round(cum_c, 2),
                    cum_sugar_wan_t=round(cum_s / 10, 1),
                    monthly_sugar_kt=round(cum_s - prev_cum, 1),
                    as_of=r["period_end"], gap_days=gap, src=r["src_file"],
                ))
                wide[region].setdefault(s, {})[m] = round(cum_s / 10, 1)
                prev_cum = cum_s

    os.makedirs(os.path.dirname(OUT_LONG), exist_ok=True)
    with open(OUT_LONG, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(long_rows[0].keys()))
        w.writeheader()
        w.writerows(long_rows)
    print(f"written {OUT_LONG} rows={len(long_rows)}")

    with open(OUT_WIDE, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["region", "season"] + [f"{m}月" for m in MONTHS])
        for region in ("CS", "BR"):
            for s in sorted(wide[region]):
                row = wide[region][s]
                w.writerow([region, s] + [row.get(m, "") for m in MONTHS])
    print(f"written {OUT_WIDE}")

    # 控制台预览：CS 累计（万吨）
    print("\nCS（中南部）4–12 月累计糖产量（万吨）")
    hdr = f"{'榨季':<10}" + "".join(f"{m:>9}月" for m in MONTHS)
    print(hdr)
    for s in sorted(wide["CS"]):
        row = wide["CS"][s]
        print(f"{s:<10}" + "".join(f"{row[m]:>10.0f}" if m in row else f"{'—':>10}"
                                   for m in MONTHS))

    # 覆盖缺口提示
    gaps = [x for x in long_rows if x["gap_days"] and x["gap_days"] > 3]
    print(f"\n月末口径偏差 >3 天的期次: {len(gaps)}")
    for g in gaps[:10]:
        print("  ", g["region"], g["month_label"], "as_of", g["as_of"], f"gap={g['gap_days']}d")


if __name__ == "__main__":
    main()

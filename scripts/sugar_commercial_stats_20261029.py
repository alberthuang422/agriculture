# -*- coding: utf-8 -*-
"""白糖商业持仓分析：统计量计算
输出 data/fundamentals/sugar/sugar_commercial_stats_20261029.json
"""
import csv, json, statistics, os, math

ROOT = r"C:\Users\Administrator\Desktop\农业"
IN = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_cot_1986_2026.csv")
PRICE = os.path.join(ROOT, "data/price/sugar/sb_daily_spliced_20261014.csv")
PRICE_NEW = os.path.join(ROOT, "data/price/sugar/sb1h_daily_20261024.json")
OUT = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_stats_20261029.json")

rows = []
with open(IN, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        for k in ("oi", "nc_l", "nc_s", "nc_sp", "c_l", "c_s", "nr_l", "nr_s", "c_net", "nc_net", "nr_net", "tot_l", "tot_s"):
            r[k] = int(r[k])
        rows.append(r)

# ---- 价格日线合并（spliced 到 10-13，再用 sb1h 补 10-14..10-23）----
px = {}
with open(PRICE, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        px[r["date"]] = float(r["sb_close"])
for r in json.load(open(PRICE_NEW, encoding="utf-8")):
    px[r["date"]] = float(r["close"])
px_dates = sorted(px)

def px_at(d):
    """报告日（周二）当日收盘；若无则取之前最近交易日"""
    cand = [x for x in px_dates if x <= d]
    return px[cand[-1]] if cand else None

for r in rows:
    r["c_pct_oi"] = r["c_net"] / r["oi"] * 100.0
    r["cl_pct_oi"] = r["c_l"] / r["oi"] * 100.0
    r["cs_pct_oi"] = r["c_s"] / r["oi"] * 100.0
    r["px"] = px_at(r["date"])

n = len(rows)
last = rows[-1]

def pctl(vals, v):
    """百分位（<=v 的比例）"""
    if not vals: return None
    return sum(1 for x in vals if x <= v) / len(vals) * 100.0

def era(d):
    y = int(d[:4])
    if y < 1996: return "1986-1995"
    if y < 2006: return "1996-2005"
    if y < 2016: return "2006-2015"
    if y < 2026: return "2016-2025"
    return "2026-"

eras = {}
for r in rows:
    eras.setdefault(era(r["date"]), []).append(r)

era_stats = {}
for k, v in eras.items():
    era_stats[k] = {
        "n": len(v),
        "oi_med": round(statistics.median(x["oi"] for x in v)),
        "oi_max": max(x["oi"] for x in v),
        "cl_pct_oi_med": round(statistics.median(x["cl_pct_oi"] for x in v), 2),
        "cs_pct_oi_med": round(statistics.median(x["cs_pct_oi"] for x in v), 2),
        "c_pct_oi_med": round(statistics.median(x["c_pct_oi"] for x in v), 2),
        "c_pct_oi_min": round(min(x["c_pct_oi"] for x in v), 2),
        "c_pct_oi_max": round(max(x["c_pct_oi"] for x in v), 2),
        "nc_pct_oi_med": round(statistics.median(x["nc_net"] / x["oi"] * 100 for x in v), 2),
    }

full_c = [x["c_pct_oi"] for x in rows]
full_cl = [x["cl_pct_oi"] for x in rows]
full_cs = [x["cs_pct_oi"] for x in rows]
full_nc = [x["nc_net"] / x["oi"] * 100 for x in rows]

cur = {
    "date": last["date"],
    "oi": last["oi"],
    "c_l": last["c_l"], "c_s": last["c_s"], "c_net": last["c_net"],
    "c_pct_oi": round(last["c_pct_oi"], 2),
    "cl_pct_oi": round(last["cl_pct_oi"], 2),
    "cs_pct_oi": round(last["cs_pct_oi"], 2),
    "nc_net": last["nc_net"],
    "nc_pct_oi": round(last["nc_net"] / last["oi"] * 100, 2),
    "nr_net": last["nr_net"],
    "px": last["px"],
    "pctl_c": round(pctl(full_c, last["c_pct_oi"]), 1),
    "pctl_cl": round(pctl(full_cl, last["cl_pct_oi"]), 1),
    "pctl_cs": round(pctl(full_cs, last["cs_pct_oi"]), 1),
    "pctl_nc": round(pctl(full_nc, last["nc_net"] / last["oi"] * 100), 1),
}

print("=== CURRENT ===")
print(json.dumps(cur, ensure_ascii=False, indent=1))

print("\n=== ERA STATS ===")
for k in sorted(era_stats):
    print(k, json.dumps(era_stats[k], ensure_ascii=False))

# ---- 极值周（全样本 c_pct_oi 最低=净空最重）----
by_c = sorted(rows, key=lambda x: x["c_pct_oi"])
print("\n=== 商业净空最重 12 周 ===")
for r in by_c[:12]:
    print(r["date"], "c_pct_oi=%.1f" % r["c_pct_oi"], "c_net=%d" % r["c_net"], "oi=%d" % r["oi"], "px=%s" % r["px"])

print("\n=== 商业净空最轻 12 周 ===")
for r in by_c[-12:]:
    print(r["date"], "c_pct_oi=%.1f" % r["c_pct_oi"], "c_net=%d" % r["c_net"], "oi=%d" % r["oi"], "px=%s" % r["px"])

# ---- 事件研究：c_pct_oi 分位区间 -> 后续 N 周价格收益 ----
idx = {r["date"]: i for i, r in enumerate(rows)}
def fwd(i, h):
    j = i + h
    if j >= n: return None
    p0, p1 = rows[i]["px"], rows[j]["px"]
    if not p0 or not p1 or p0 <= 0: return None
    return (p1 / p0 - 1) * 100

buckets = [(-100, -30), (-30, -26), (-26, -22), (-22, -18), (-18, -14), (-14, 100)]
print("\n=== 分位区间 -> 后续收益 (中位数 %) ===")
print("bucket       n     +4w    +13w   +26w   +52w")
ev = []
for lo, hi in buckets:
    sel = [i for i, r in enumerate(rows) if lo <= r["c_pct_oi"] < hi and r["px"]]
    if len(sel) < 10: continue
    line = f"[{lo:>4},{hi:>4}) {len(sel):>5}"
    rec = {"lo": lo, "hi": hi, "n": len(sel)}
    for h in (4, 13, 26, 52):
        v = [fwd(i, h) for i in sel]
        v = [x for x in v if x is not None]
        m = statistics.median(v) if v else None
        rec["h%d" % h] = round(m, 1) if m is not None else None
        line += f"{('%+.1f' % m):>8}" if m is not None else "     n/a"
    print(line)
    ev.append(rec)

# ---- 商业空头周度变动 vs 价格：后续收益 ----
# 商业空头大幅回补（c_s 单周降幅历史前 5%）
d_cs = []
for i in range(1, n):
    d = rows[i]["c_s"] - rows[i-1]["c_s"]
    d_cs.append((d / rows[i]["oi"] * 100, i))
d_cs.sort()
print("\n=== 商业空头单周大幅减仓（占OI降幅最大 15 次）===")
for v, i in d_cs[:15]:
    r = rows[i]
    f13 = fwd(i, 13); f26 = fwd(i, 26)
    print(r["date"], "dCS/OI=%.1f%%" % v, "c_pct_oi=%.1f" % r["c_pct_oi"],
          "+13w=%s" % (("%+.1f" % f13) if f13 is not None else "n/a"),
          "+26w=%s" % (("%+.1f" % f26) if f26 is not None else "n/a"))

# ---- 四轮牛市周期内商业持仓行为 ----
CYCLES = {
    "2010/11": ("2010-05-04", "2011-02-01"),
    "2016/17": ("2016-02-02", "2016-10-25"),
    "2021/22": ("2021-01-05", "2021-11-16"),
    "2023-25": ("2023-06-06", "2025-02-04"),
    "2026/27": ("2026-07-07", "2026-10-20"),
}
print("\n=== 周期内商业持仓变化 ===")
cyc = {}
for k, (d0, d1) in CYCLES.items():
    a = next((r for r in rows if r["date"] >= d0), None)
    b = next((r for r in reversed(rows) if r["date"] <= d1), None)
    if not a or not b: continue
    rec = {
        "start": a["date"], "end": b["date"],
        "px0": a["px"], "px1": b["px"],
        "px_ret": round((b["px"]/a["px"]-1)*100, 1) if a["px"] and b["px"] else None,
        "oi0": a["oi"], "oi1": b["oi"],
        "cs0": a["c_s"], "cs1": b["c_s"], "d_cs": b["c_s"]-a["c_s"],
        "cl0": a["c_l"], "cl1": b["c_l"], "d_cl": b["c_l"]-a["c_l"],
        "c_net0": a["c_net"], "c_net1": b["c_net"], "d_cnet": b["c_net"]-a["c_net"],
        "c_pct_oi0": round(a["c_pct_oi"], 1), "c_pct_oi1": round(b["c_pct_oi"], 1),
        "nc_net0": a["nc_net"], "nc_net1": b["nc_net"],
    }
    print(k, json.dumps(rec, ensure_ascii=False))
    cyc[k] = rec

json.dump({
    "current": cur, "era_stats": era_stats,
    "extreme_short": [{"date": r["date"], "c_pct_oi": round(r["c_pct_oi"],1), "c_net": r["c_net"], "oi": r["oi"], "px": r["px"]} for r in by_c[:12]],
    "extreme_light": [{"date": r["date"], "c_pct_oi": round(r["c_pct_oi"],1), "c_net": r["c_net"], "oi": r["oi"], "px": r["px"]} for r in by_c[-12:]],
    "event_study": ev, "cycles": cyc,
}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nwrote", OUT)

# -*- coding: utf-8 -*-
"""白糖商业持仓：第二轮统计（年代相对分位、纪录变动、领先滞后、周期轨迹）"""
import csv, json, os, statistics

ROOT = r"C:\Users\Administrator\Desktop\农业"
IN = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_cot_1986_2026.csv")
OUT = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_stats2_20261029.json")

rows = []
with open(IN, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        for k in ("oi","nc_l","nc_s","nc_sp","c_l","c_s","nr_l","nr_s","c_net","nc_net","nr_net","tot_l","tot_s"):
            r[k] = int(r[k])
        rows.append(r)
n = len(rows)
for r in rows:
    r["cp"] = r["c_net"]/r["oi"]*100
    r["cs"] = r["c_s"]/r["oi"]*100
    r["cl"] = r["c_l"]/r["oi"]*100
    r["nrp"] = r["nr_net"]/r["oi"]*100

def pct(vals, v):
    return sum(1 for x in vals if x <= v)/len(vals)*100

last = rows[-1]
print("=== 当前值 与 多基准分位 ===")
for key, lab in (("cp","商业净持仓/OI"),("cl","商业多头/OI"),("cs","商业空头/OI"),("nrp","非报告净多/OI")):
    v = last[key]
    full = pct([r[key] for r in rows], v)
    e1625 = pct([r[key] for r in rows if "2016" <= r["date"][:4] <= "2025"], v)
    e0615 = pct([r[key] for r in rows if "2006" <= r["date"][:4] <= "2015"], v)
    tr5 = pct([r[key] for r in rows if r["date"] >= "2021-10-20"], v)
    print(f"{lab:16s} 现值 {v:7.2f}  全样本 {full:5.1f}  2006-15 {e0615:5.1f}  2016-25 {e1625:5.1f}  近5年 {tr5:5.1f}")

# 滚动5年 z 分位（当前 vs 自身近5年）
print("\n=== 近 5 年(260 周) 分位 ===")
for key in ("cp","cl","cs","nrp"):
    w = [r[key] for r in rows[-260:]]
    print(key, "现", round(last[key],2), "→近5年分位", round(pct(w, last[key]),1),
          "近5年区间", round(min(w),1), "~", round(max(w),1))

# ---- 单周纪录变动 ----
print("\n=== 商业空头单周增仓 TOP12（占 OI %）===")
d = []
for i in range(1, n):
    if rows[i]["date"][:4] < "2011": continue   # OI 基数可比性
    d.append((( rows[i]["c_s"]-rows[i-1]["c_s"]) / rows[i]["oi"] * 100, i,
              rows[i]["c_s"]-rows[i-1]["c_s"]))
d.sort(reverse=True)
for v, i, raw in d[:12]:
    print(f'{rows[i]["date"]}  +{raw:>7d} 手  ({v:+.1f}% OI)  c_s/OI={rows[i]["cs"]:.1f}  c_net/OI={rows[i]["cp"]:.1f}')

print("\n=== 商业净持仓单周最速转空 TOP8 ===")
d2 = []
for i in range(1, n):
    if rows[i]["date"][:4] < "2011": continue
    d2.append(((rows[i]["c_net"]-rows[i-1]["c_net"])/rows[i]["oi"]*100, i,
               rows[i]["c_net"]-rows[i-1]["c_net"]))
d2.sort()
for v, i, raw in d2[:8]:
    print(f'{rows[i]["date"]}  {raw:>8d} 手 ({v:+.1f}% OI)  c_net/OI={rows[i]["cp"]:.1f}')

# ---- 商业净持仓周变动 vs 同期/后续价格 ----
PX = os.path.join(ROOT,"data/price/sugar/sb_daily_spliced_20261014.csv")
px = {}
for r in csv.DictReader(open(PX, encoding="utf-8")):
    px[r["date"]] = float(r["sb_close"])
for r in json.load(open(os.path.join(ROOT,"data/price/sugar/sb1h_daily_20261024.json"), encoding="utf-8")):
    px[r["date"]] = float(r["close"])
pd = sorted(px)
def px_at(d):
    c = [x for x in pd if x <= d]
    return px[c[-1]] if c else None
for r in rows:
    r["px"] = px_at(r["date"])

def ret(i, h):
    j = i+h
    if j >= n: return None
    if not rows[i]["px"] or not rows[j]["px"]: return None
    return rows[j]["px"]/rows[i]["px"]*100-100

# 领先滞后：dCP/OI(t) 与 r(t+k)
print("\n=== 商业净持仓周变动 Δ(c_net/OI) 与 后续价格 相关系数 (2011+, n) ===")
xs, lag = [], []
for i in range(1, n):
    if rows[i]["date"][:4] < "2012": continue
    xs.append((rows[i]["c_net"]-rows[i-1]["c_net"])/rows[i]["oi"]*100)
    lag.append(i)
for h in (1, 4, 8, 13, 26):
    a, b = [], []
    for k, i in enumerate(lag):
        rr = ret(i, h)
        if rr is None: continue
        a.append(xs[k]); b.append(rr)
    if len(a) < 50: continue
    ma, mb = statistics.mean(a), statistics.mean(b)
    cov = sum((x-ma)*(y-mb) for x, y in zip(a,b))
    sa = sum((x-ma)**2 for x in a)**.5; sb = sum((y-mb)**2 for y in b)**.5
    if sa == 0 or sb == 0: continue
    print(f"  k={h:>2}周  r={cov/(sa*sb):+.3f}  n={len(a)}")

# 水平值相关：c_net/OI 与同期价格（分年代）
print("\n=== 水平值相关 corr(c_net/OI, 价格) ===")
for lo, hi, lab in (("2012","2015","2012-15"),("2016","2019","2016-19"),("2020","2023","2020-23"),("2024","2026","2024-26")):
    a = [(r["cp"], r["px"]) for r in rows if lo <= r["date"][:4] <= hi and r["px"]]
    if len(a) < 20: continue
    ma = statistics.mean(x for x,_ in a); mb = statistics.mean(y for _,y in a)
    cov = sum((x-ma)*(y-mb) for x,y in a)
    sa = sum((x-ma)**2 for x,_ in a)**.5; sb = sum((y-mb)**2 for _,y in a)**.5
    print(f"  {lab}  r={cov/(sa*sb):+.3f}  n={len(a)}")

# ---- 周期轨迹（归一化：以周期起点 c_s 与价格为 100）----
CYC = {
    "2010/11": ("2010-05-04","2011-08-30"),
    "2016/17": ("2016-02-02","2017-02-28"),
    "2021/22": ("2021-01-05","2022-04-12"),
    "2026/27": ("2026-07-07","2026-10-20"),
}
traj = {}
for k,(d0,d1) in CYC.items():
    seg = [r for r in rows if d0 <= r["date"] <= d1]
    if not seg: continue
    base = seg[0]
    traj[k] = [{"w": i, "date": r["date"],
                "cs_idx": round(r["c_s"]/base["c_s"]*100,1),
                "cl_idx": round(r["c_l"]/base["c_l"]*100,1),
                "px_idx": round(r["px"]/base["px"]*100,1) if r["px"] and base["px"] else None,
                "cp": round(r["cp"],1), "cs": round(r["cs"],1) if "cs" in r else None,
                "cs_pct_oi": round(r["c_s"]/r["oi"]*100,1),
                "px": r["px"]} for i, r in enumerate(seg)]
    print(f"\n{k}: {len(seg)} 周  c_s {base['c_s']}→{seg[-1]['c_s']} ({seg[-1]['c_s']/base['c_s']*100-100:+.0f}%)"
          f"  c_net/OI {base['cp']:.1f}→{seg[-1]['cp']:.1f}  价格 {base['px']}→{seg[-1]['px']}"
          f" ({(seg[-1]['px']/base['px']-1)*100:+.1f}%)")

json.dump({"traj": traj}, open(OUT,"w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nwrote", OUT)

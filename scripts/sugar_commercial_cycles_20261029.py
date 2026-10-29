# -*- coding: utf-8 -*-
"""周期对齐：以周期起点为第 0 周，比较各轮 c_s/OI、c_net/OI、价格"""
import csv, json, os

ROOT = r"C:\Users\Administrator\Desktop\农业"
IN = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_cot_1986_2026.csv")

rows = []
for r in csv.DictReader(open(IN, encoding="utf-8")):
    for k in ("oi","nc_l","nc_s","nc_sp","c_l","c_s","nr_l","nr_s","c_net","nc_net","nr_net"):
        r[k] = int(r[k])
    rows.append(r)
n = len(rows)
for r in rows:
    r["cp"] = r["c_net"]/r["oi"]*100
    r["csp"] = r["c_s"]/r["oi"]*100
    r["clp"] = r["c_l"]/r["oi"]*100
    r["nrp"] = r["nr_net"]/r["oi"]*100

# 价格：日线(2011-12~2026-10-23) + 月线兜底(1989-11~)
px = {}
for r in csv.DictReader(open(os.path.join(ROOT,"data/price/sugar/sb_daily_spliced_20261014.csv"), encoding="utf-8")):
    px[r["date"]] = float(r["sb_close"])
for r in json.load(open(os.path.join(ROOT,"data/price/sugar/sb1h_daily_20261024.json"), encoding="utf-8")):
    px[r["date"]] = float(r["close"])
pd = sorted(px)
def px_daily(d):
    c = [x for x in pd if x <= d]
    return px[c[-1]] if c else None
mon = [(r["time"], float(r["close"])) for r in csv.DictReader(open(os.path.join(ROOT,"data/price/sugar/sb_price_monthly_tv.csv"), encoding="utf-8"))]
def px_month(d):
    c = [x for x in mon if x[0] <= d]
    return c[-1][1] if c else None
def getpx(d):
    v = px_daily(d)
    return v if v is not None else px_month(d)

for r in rows:
    r["px"] = getpx(r["date"])

CYC = {
    "2010/11": "2010-05-04",
    "2016/17": "2016-02-02",
    "2021/22": "2021-01-05",
    "2026/27": "2026-07-07",
}
print("起点(w0)                c_net/OI  c_s/OI  c_l/OI  价格   周期最高价(后52周)")
cyc = {}
for k, d0 in CYC.items():
    i0 = next(i for i, r in enumerate(rows) if r["date"] >= d0)
    seg = rows[i0:i0+60]
    cyc[k] = {"start": seg[0]["date"], "w0": {
        "cp": round(seg[0]["cp"],1), "csp": round(seg[0]["csp"],1),
        "clp": round(seg[0]["clp"],1), "px": seg[0]["px"],
        "oi": seg[0]["oi"], "c_s": seg[0]["c_s"], "c_l": seg[0]["c_l"]}}
    print(f'{k} {seg[0]["date"]}  {seg[0]["cp"]:>7.1f} {seg[0]["csp"]:>7.1f} {seg[0]["clp"]:>6.1f} {str(seg[0]["px"]):>7}')

print("\n固定周数对比（第 k 周的 c_net/OI，单位 %）")
print("k     " + "".join(f"{k:>10}" for k in CYC))
for k_off in (0, 4, 8, 12, 15, 20, 26, 39, 52):
    line = f"{k_off:>3}   "
    for k, d0 in CYC.items():
        i0 = next(i for i, r in enumerate(rows) if r["date"] >= d0)
        if i0+k_off < n:
            line += f'{rows[i0+k_off]["cp"]:>10.1f}'
        else:
            line += f'{"-":>10}'
    print(line)

print("\n固定周数对比（第 k 周的 c_s/OI，单位 %）")
print("k     " + "".join(f"{k:>10}" for k in CYC))
for k_off in (0, 4, 8, 12, 15, 20, 26, 39, 52):
    line = f"{k_off:>3}   "
    for k, d0 in CYC.items():
        i0 = next(i for i, r in enumerate(rows) if r["date"] >= d0)
        if i0+k_off < n:
            line += f'{rows[i0+k_off]["csp"]:>10.1f}'
        else:
            line += f'{"-":>10}'
    print(line)

print("\n周期内 c_net/OI 极值（前 52 周）")
for k, d0 in CYC.items():
    i0 = next(i for i, r in enumerate(rows) if r["date"] >= d0)
    seg = rows[i0:i0+52]
    lo = min(seg, key=lambda r: r["cp"])
    print(f'{k}: 最低 {lo["cp"]:.1f} @ {lo["date"]} (c_s/OI {lo["csp"]:.1f}), 起点 {seg[0]["cp"]:.1f}, 变动 {lo["cp"]-seg[0]["cp"]:+.1f}pp')

# 全样本：c_l/OI 与 c_s/OI 的年代中位数已验证；此处输出 2011+ 的年度中位数
print("\n年度中位数")
print("year   n   c_net/OI  c_s/OI  c_l/OI  OI(med)")
for y in range(2005, 2027):
    seg = [r for r in rows if r["date"][:4] == str(y)]
    if not seg: continue
    med = lambda k: sorted(r[k] for r in seg)[len(seg)//2]
    print(f"{y} {len(seg):>4} {med('cp'):>9.1f} {med('csp'):>7.1f} {med('clp'):>7.1f} {sorted(r['oi'] for r in seg)[len(seg)//2]:>8d}")

json.dump(cyc, open(os.path.join(ROOT,"data/fundamentals/sugar/sugar_commercial_cycles_20261029.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)

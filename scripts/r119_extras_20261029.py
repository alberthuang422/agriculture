# -*- coding: utf-8 -*-
"""报告 119 附加数据：flip 事件、相关性、周期固定周数表"""
import csv, json, os, statistics

ROOT = r"C:\Users\Administrator\Desktop\农业"
IN = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_cot_1986_2026.csv")
OUTD = os.path.join(ROOT, "data/fundamentals/sugar/r119")

rows = []
for r in csv.DictReader(open(IN, encoding="utf-8")):
    for k in ("oi","c_l","c_s","c_net","nc_net","nr_net"): r[k] = int(r[k])
    r["cp"] = r["c_net"]/r["oi"]*100
    r["csp"] = r["c_s"]/r["oi"]*100
    r["clp"] = r["c_l"]/r["oi"]*100
    rows.append(r)
n = len(rows)

px = {}
for r in csv.DictReader(open(os.path.join(ROOT,"data/price/sugar/sb_daily_spliced_20261014.csv"), encoding="utf-8")):
    px[r["date"]] = float(r["sb_close"])
for r in json.load(open(os.path.join(ROOT,"data/price/sugar/sb1h_daily_20261024.json"), encoding="utf-8")):
    px[r["date"]] = float(r["close"])
pd = sorted(px)
def P(d):
    c = [x for x in pd if x <= d]
    return px[c[-1]] if c else None
def f(i, h):
    j = i+h
    if j >= n: return None
    a, b = P(rows[i]["date"]), P(rows[j]["date"])
    return round((b/a-1)*100, 1) if a and b else None

# ---- flip 事件 ----
ev = []
for i in range(12, n):
    if rows[i]["date"][:4] < "2011": continue
    if rows[i]["csp"] > 60 and min(r["csp"] for r in rows[i-12:i]) < 52:
        if not ev or (i-ev[-1]["i"]) > 26:
            ev.append({"i": i, "d": rows[i]["date"], "csp": round(rows[i]["csp"],1),
                       "cp": round(rows[i]["cp"],1), "px": P(rows[i]["date"]),
                       "h13": f(i,13), "h26": f(i,26), "h52": f(i,52)})
print("flip 事件", len(ev))
for e in ev: print(" ", e)

# ---- 相关性 ----
def corr(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    cov = sum((x-ma)*(y-mb) for x, y in zip(a,b))
    sa = sum((x-ma)**2 for x in a)**.5; sb = sum((y-mb)**2 for y in b)**.5
    return round(cov/(sa*sb), 3) if sa and sb else None

dcorr = {}
for h in (1, 4, 13, 26):
    xs, ys = [], []
    for i in range(1, n):
        if rows[i]["date"][:4] < "2012": continue
        rr = f(i, h)
        if rr is None: continue
        xs.append((rows[i]["c_net"]-rows[i-1]["c_net"])/rows[i]["oi"]*100)
        ys.append(rr)
    dcorr[str(h)] = {"r": corr(xs, ys), "n": len(xs)}
lcorr = {}
for lo, hi, lab in (("2012","2015","2012–15"),("2016","2019","2016–19"),
                    ("2020","2023","2020–23"),("2024","2026","2024–26")):
    a = [(r["cp"], P(r["date"])) for r in rows if lo <= r["date"][:4] <= hi and P(r["date"])]
    lcorr[lab] = {"r": corr([x for x,_ in a], [y for _,y in a]), "n": len(a)}
print("Δ相关", dcorr); print("水平相关", lcorr)

# ---- 周期固定周数表 ----
CYC = {"2010/11": "2010-05-04", "2016/17": "2016-02-02",
       "2021/22": "2021-01-05", "2026/27": "2026-07-07"}
OFF = [0,4,8,12,15,20,26,39,52]
fx = {"cp": {}, "csp": {}}
for k, d0 in CYC.items():
    i0 = next(i for i,r in enumerate(rows) if r["date"] >= d0)
    for field in ("cp","csp"):
        fx[field][k] = [round(rows[i0+o][field],1) if i0+o < n else None for o in OFF]

json.dump({"flip": ev, "dcorr": dcorr, "lcorr": lcorr, "offsets": OFF, "fx": fx},
          open(os.path.join(OUTD,"extras.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote extras.json")
print("fx.cp:", json.dumps(fx["cp"], ensure_ascii=False))
print("fx.csp:", json.dumps(fx["csp"], ensure_ascii=False))

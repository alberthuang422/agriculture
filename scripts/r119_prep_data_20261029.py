# -*- coding: utf-8 -*-
"""报告 119：白糖商业持仓分析 —— 数据准备（输出多个 json 供 HTML 内联）"""
import csv, json, os, statistics

ROOT = r"C:\Users\Administrator\Desktop\农业"
IN = os.path.join(ROOT, "data/fundamentals/sugar/sugar_commercial_cot_1986_2026.csv")
OUTD = os.path.join(ROOT, "data/fundamentals/sugar/r119")
os.makedirs(OUTD, exist_ok=True)

rows = []
for r in csv.DictReader(open(IN, encoding="utf-8")):
    for k in ("oi","nc_l","nc_s","nc_sp","c_l","c_s","nr_l","nr_s","c_net","nc_net","nr_net","tot_l","tot_s"):
        r[k] = int(r[k])
    rows.append(dict(r))
n = len(rows)

# 价格
px = {}
for r in csv.DictReader(open(os.path.join(ROOT,"data/price/sugar/sb_daily_spliced_20261014.csv"), encoding="utf-8")):
    px[r["date"]] = float(r["sb_close"])
for r in json.load(open(os.path.join(ROOT,"data/price/sugar/sb1h_daily_20261024.json"), encoding="utf-8")):
    px[r["date"]] = float(r["close"])
pd = sorted(px)
def P(d):
    c = [x for x in pd if x <= d]
    return px[c[-1]] if c else None
mon = [(r["time"], float(r["close"])) for r in csv.DictReader(open(os.path.join(ROOT,"data/price/sugar/sb_price_monthly_tv.csv"), encoding="utf-8"))]
def PM(d):
    c = [x for x in mon if x[0] <= d]
    return c[-1][1] if c else None

for r in rows:
    r["px"] = P(r["date"])
    r["csp"] = round(r["c_s"]/r["oi"]*100, 2)
    r["clp"] = round(r["c_l"]/r["oi"]*100, 2)
    r["cp"]  = round(r["c_net"]/r["oi"]*100, 2)
    r["ncp"] = round(r["nc_net"]/r["oi"]*100, 2)
    r["nrp"] = round(r["nr_net"]/r["oi"]*100, 2)

# ---------- 1. 主图：2011-12 起周度 ----------
seg = [r for r in rows if r["date"] >= "2011-12-20"]
d_main = {k: [] for k in ("date","px","cl","cs","cnet_pct","ncnet_pct","nrnet_pct","oi","cl_pct","cs_pct")}
for r in seg:
    d_main["date"].append(r["date"])
    d_main["px"].append(r["px"])
    d_main["cl"].append(r["c_l"])
    d_main["cs"].append(r["c_s"])
    d_main["cnet_pct"].append(r["cp"])
    d_main["ncnet_pct"].append(r["ncp"])
    d_main["nrnet_pct"].append(r["nrp"])
    d_main["oi"].append(r["oi"])
    d_main["cl_pct"].append(r["clp"])
    d_main["cs_pct"].append(r["csp"])
json.dump(d_main, open(os.path.join(OUTD,"main_2011_2026.json"),"w",encoding="utf-8"), ensure_ascii=False)
print("main:", len(d_main["date"]), d_main["date"][0], "->", d_main["date"][-1])

# ---------- 2. 40 年结构：年度中位数 ----------
d_year = []
for y in range(1986, 2027):
    s = [r for r in rows if r["date"][:4] == str(y)]
    if len(s) < 8: continue
    md = lambda k: round(statistics.median(x[k] for x in s), 1)
    d_year.append({"y": y, "n": len(s), "clp": md("clp"), "csp": md("csp"),
                   "cp": md("cp"), "ncp": md("ncp"), "nrp": md("nrp"),
                   "oi": int(statistics.median(x["oi"] for x in s))})
json.dump(d_year, open(os.path.join(OUTD,"year_median_1986_2026.json"),"w",encoding="utf-8"), ensure_ascii=False)
print("year rows:", len(d_year))

# ---------- 3. 2026 年周度明细 ----------
s26 = [r for r in rows if r["date"] >= "2025-06-03"]
d_2026 = []
prev = None
for r in s26:
    d_2026.append({
        "d": r["date"], "oi": r["oi"],
        "cl": r["c_l"], "cs": r["c_s"], "cnet": r["c_net"],
        "cp": r["cp"], "clp": r["clp"], "csp": r["csp"],
        "ncn": r["nc_net"], "nrn": r["nr_net"],
        "dcl": (r["c_l"]-prev["c_l"]) if prev else None,
        "dcs": (r["c_s"]-prev["c_s"]) if prev else None,
        "dcnet": (r["c_net"]-prev["c_net"]) if prev else None,
        "px": r["px"],
    })
    prev = r
json.dump(d_2026, open(os.path.join(OUTD,"weekly_2025_2026.json"),"w",encoding="utf-8"), ensure_ascii=False)
print("2025-26 rows:", len(d_2026))

# ---------- 4. 周期对齐 ----------
CYC = {"2010/11": ("2010-05-04","2011-08-30"),
       "2016/17": ("2016-02-02","2017-02-28"),
       "2021/22": ("2021-01-05","2022-04-12"),
       "2026/27": ("2026-07-07","2026-10-20")}
d_cycle = {}
for k,(d0,d1) in CYC.items():
    s = [r for r in rows if d0 <= r["date"] <= d1]
    if not s: continue
    b = s[0]
    d_cycle[k] = {"start": b["date"], "weeks": len(s), "w0": {"cp": b["cp"], "csp": b["csp"], "clp": b["clp"], "oi": b["oi"], "px": b["px"] or PM(b["date"])},
                  "path": [{"w": i, "d": r["date"], "cp": r["cp"], "csp": r["csp"],
                            "px": r["px"] or PM(r["date"]),
                            "cs": r["c_s"]} for i, r in enumerate(s)]}
json.dump(d_cycle, open(os.path.join(OUTD,"cycle_paths.json"),"w",encoding="utf-8"), ensure_ascii=False)
for k,v in d_cycle.items():
    print(k, v["start"], v["weeks"], "w", "cp0=", v["w0"]["cp"], "cp_end=", v["path"][-1]["cp"])

# ---------- 5. 分桶前瞻收益 ----------
def f(i, h):
    j = i+h
    if j >= n or not rows[i]["px"] or not rows[j]["px"]: return None
    return rows[j]["px"]/rows[i]["px"]*100-100
def bucket(field, buckets):
    out = []
    for lo, hi in buckets:
        sel = [i for i, r in enumerate(rows) if lo <= r[field] < hi and r["px"]]
        rec = {"lo": lo, "hi": hi, "n": len(sel)}
        for h in (13, 26, 52):
            v = [f(i,h) for i in sel]; v = [x for x in v if x is not None]
            rec["h%d" % h] = round(statistics.median(v), 1) if v else None
            if h == 26:
                rec["pos26"] = round(sum(1 for x in v if x > 0)/len(v)*100, 1) if v else None
        rec["years"] = sorted({rows[i]["date"][:4] for i in sel})
        out.append(rec)
    return out
d_bucket = {
  "csp": bucket("csp", [(0,45),(45,55),(55,65),(65,72),(72,78),(78,85)]),
  "cp":  bucket("cp",  [(-100,-35),(-35,-30),(-30,-25),(-25,-20),(-20,-15),(-15,-10),(-10,0),(0,100)]),
  "clp": bucket("clp", [(0,38),(38,44),(44,50),(50,56),(56,62)]),
}
json.dump(d_bucket, open(os.path.join(OUTD,"bucket_fwd.json"),"w",encoding="utf-8"), ensure_ascii=False)
for kk, vv in d_bucket.items():
    print("--", kk)
    for b in vv: print("  ", b)
print("\nDONE ->", OUTD)

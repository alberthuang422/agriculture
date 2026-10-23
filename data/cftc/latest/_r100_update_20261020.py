# -*- coding: utf-8 -*-
"""报告100 周更 2026-10-20 报告日（8 品种全量，幂等脚本）
数据源:
- COT: data/cftc/latest/cot_rows_20261020.json (deacot2026_fresh_20261024.zip, 已过锚校验)
- traders: CFTC Socrata 6dca-aqww (10-13 已对齐报告现值)
- SB close: ICEUS:SB1! TV 周二 2026-10-20 收盘 20.52 (口径=报告日周二收盘, 10-13 校验 21.11 一致)
- CT close: ICEUS:CT1! TV 报告周周五 2026-10-23 收盘 80.34 (口径=报告周周五收盘, 10-16 校验 80.0 一致)
"""
import io, json, sys

HP = r"C:\Users\Administrator\Desktop\农业\reports\100_CFTC\cftc持仓.html"
RP = r"C:\Users\Administrator\Desktop\农业\data\cftc\latest\cot_rows_20261020.json"

rows = json.load(open(RP, encoding="utf-8"))["new"]

t = io.open(HP, encoding="utf-8").read()

if '2026-10-20", "close": 20.52' in t and "422027" in t:
    print("ALREADY UPDATED"); sys.exit(0)

def append_series(text, varname, entry_json):
    """在 var <name> = {"series":[...]}; 行尾 ]}; 前插入一条"""
    i = text.index("var " + varname + " =")
    j = text.index("]};", i)
    return text[:j] + "," + entry_json + text[j:]

def f9(r):
    return [r["nc_l"], r["nc_s"], r["nc_sp"], r["comm_l"], r["comm_s"],
            r["tot_l"], r["tot_s"], r["nr_l"], r["nr_s"]]

# ---- 1. DATA_SUGAR 追加 2026-10-20 ----
sb = rows["sb"]
t = append_series(t, "DATA_SUGAR",
    '{"date": "2026-10-20", "close": 20.52, "nc_net": %d, "nc_l": %d, "nc_s": %d, "oi": %d}'
    % (sb["nc_l"] - sb["nc_s"], sb["nc_l"], sb["nc_s"], sb["oi"]))

# ---- 2. DATA_COTTON 追加 2026-10-20 ----
ct = rows["ct"]
t = append_series(t, "DATA_COTTON",
    '{"date":"2026-10-20","close":80.34,"nc_net":%d,"nc_l":%d,"nc_s":%d,"oi":%d}'
    % (ct["nc_l"] - ct["nc_s"], ct["nc_l"], ct["nc_s"], ct["oi"]))

# ---- 3. 其余 6 品种 DATA 追加（close:null 与既有条目一致）----
OTHER = {"zw": "DATA_ZW", "zc": "DATA_ZC", "zs": "DATA_ZS", "zm": "DATA_ZM",
         "kc": "DATA_KC", "cc": "DATA_CC"}
for key, var in OTHER.items():
    r = rows[key]
    t = append_series(t, var,
        '{"date":"2026-10-20","close":null,"nc_net":%d,"nc_l":%d,"nc_s":%d,"oi":%d}'
        % (r["nc_l"] - r["nc_s"], r["nc_l"], r["nc_s"], r["oi"]))

# ---- 4. COT_SNAP sb / ct 块整体替换 ----
old_sb = """  sb: {
    date: '2026-10-13', unit: '112,000 POUNDS', code: '080732',
    oi: 1179144, chg_oi: 20200, totalTraders: 301,
    vals: [418594, 191620, 202786, 453716, 740906, 1075096, 1135312, 104048, 43832],
    chg:  [12308,   2609,   4707,   4962,  14808,   21977,   22124,  -1777,  -1924],
    traders: [144, 53, 91, 76, 78, 255, 191]
  },"""
new_sb = """  sb: {
    date: '2026-10-20', unit: '112,000 POUNDS', code: '080732',
    oi: %d, chg_oi: %d, totalTraders: 298,
    vals: [%s],
    chg:  [%s],
    traders: [134, 58, 92, 76, 80, 252, 193]
  },""" % (sb["oi"], sb["chg_oi_calc"], ", ".join(map(str, f9(sb))),
            ", ".join(map(str, sb["chg"])))
assert old_sb in t, "sb block not found"
t = t.replace(old_sb, new_sb, 1)

old_ct = """  ct: {
    date: '2026-10-13', unit: '50,000 POUNDS', code: '033661',
    oi: 395640, chg_oi: 13410, totalTraders: 342,
    vals: [128518, 34211, 77146, 173636, 275082, 379300, 386439, 16340, 9201],
    chg:  [175, 2226, 7965, 5062, 3003, 13202, 13194, 208, 216],
    traders: [167, 69, 116, 78, 81, 291, 228]
  }"""
new_ct = """  ct: {
    date: '2026-10-20', unit: '50,000 POUNDS', code: '033661',
    oi: %d, chg_oi: %d, totalTraders: 342,
    vals: [%s],
    chg:  [%s],
    traders: [164, 70, 123, 81, 84, 297, 234]
  }""" % (ct["oi"], ct["chg_oi_calc"], ", ".join(map(str, f9(ct))),
          ", ".join(map(str, ct["chg"])))
assert old_ct in t, "ct block not found"
t = t.replace(old_ct, new_ct, 1)

# ---- 5. COT_SNAP simple 条目 zw/zc/zs/zm/kc/cc 整行替换 ----
SIMPLE_OLD = {
  "zw": '  zw: {"simple":true,"date":"2026-10-06","unit":"5,000 BUSHELS","code":"001602","oi":497181,"chg_oi":14039,"vals":[124167,140215,155362,181339,167669],"chg":[9007,8593,-1580,5161,4942]},',
  "zc": '  zc: {"simple":true,"date":"2026-10-06","unit":"5,000 BUSHELS","code":"002602","oi":1859993,"chg_oi":2676,"vals":[581711,129238,412917,724595,1135547],"chg":[-51141,5887,39137,6961,-30595]},',
  "zs": '  zs: {"simple":true,"date":"2026-10-06","unit":"5,000 BUSHELS","code":"005602","oi":1121298,"chg_oi":31071,"vals":[360967,87071,222233,487194,737191],"chg":[15584,-1440,14164,332,17354]},',
  "zm": '  zm: {"simple":true,"date":"2026-10-06","unit":"100 SHORT TONS","code":"026603","oi":632133,"chg_oi":3024,"vals":[253946,31289,127903,202701,447307],"chg":[5516,-660,1455,-6026,2204]},',
  "kc": '  kc: {"simple":true,"date":"2026-10-06","unit":"37,500 POUNDS","code":"083731","oi":162806,"chg_oi":7898,"vals":[46693,30480,36707,71756,89268],"chg":[2588,-133,4093,948,3928]},',
  "cc": '  cc: {"simple":true,"date":"2026-10-06","unit":"10 METRIC TONS","code":"073732","oi":179765,"chg_oi":-4123,"vals":[31413,42061,38560,99395,89732],"chg":[953,-2518,-5552,512,3655]},',
}
UNIT = {"zw": "5,000 BUSHELS", "zc": "5,000 BUSHELS", "zs": "5,000 BUSHELS",
        "zm": "100 SHORT TONS", "kc": "37,500 POUNDS", "cc": "10 METRIC TONS"}
CODE = {"zw": "001602", "zc": "002602", "zs": "005602",
        "zm": "026603", "kc": "083731", "cc": "073732"}
for key, old in SIMPLE_OLD.items():
    r = rows[key]
    v5 = [r["nc_l"], r["nc_s"], r["nc_sp"], r["comm_l"], r["comm_s"]]
    p = rows  # chg 相对 10-13
    c5 = [r["nc_l"] - 0, 0, 0, 0, 0]  # placeholder replaced below
    # chg 相对 10-13 行（从 rows 的 chg 前五项）
    c5 = r["chg"][:5]
    new = ('  %s: {"simple":true,"date":"2026-10-20","unit":"%s","code":"%s","oi":%d,"chg_oi":%d,'
           '"vals":[%s],"chg":[%s]},') % (key, UNIT[key], CODE[key], r["oi"], r["chg_oi_calc"],
           ",".join(map(str, v5)), ",".join(map(str, c5)))
    assert old in t, key + " simple not found"
    t = t.replace(old, new, 1)

# ---- 6. meta / note ----
def rep(old, new, n=1):
    global t
    cnt = t.count(old)
    assert cnt == n, "count %d != %d for: %s" % (cnt, n, old)
    t = t.replace(old, new)

rep("数据窗口 2011-12 ~ 2026-10 · 773 个 CFTC 报告周",
    "数据窗口 2011-12 ~ 2026-10 · 774 个 CFTC 报告周")
rep("数据窗口 2009-01-06 ~ 2026-10-13 · 928 个 CFTC 报告周",
    "数据窗口 2009-01-06 ~ 2026-10-20 · 929 个 CFTC 报告周")
rep("数据窗口 2016-09-27 ~ 2026-10-06 · 524 个报告周",
    "数据窗口 2016-09-27 ~ 2026-10-20 · 525 个报告周", 4)
rep("数据窗口 1986-01-15 ~ 2026-10-06 · 1935 个报告周",
    "数据窗口 1986-01-15 ~ 2026-10-20 · 1936 个报告周", 2)
rep("最新（2026-10-13）：净多 9.4 万手、OI 39.6 万手，均处多年高位区。",
    "最新（2026-10-20）：净多 9.5 万手、OI 40.1 万手，均处多年高位区。")
rep("CFTC 持仓更新至 2026-10-06",
    "CFTC 持仓更新至 2026-10-20", 6)

io.open(HP, "w", encoding="utf-8", newline="").write(t)
print("UPDATED OK")

# -*- coding: utf-8 -*-
"""更新前探测: surge 阈值 / 简单条目精确文本 / meta 字符串计数"""
import io, re

P = r"C:\Users\Administrator\Desktop\农业\reports\100_CFTC\cftc持仓.html"
t = io.open(P, encoding="utf-8").read()

newchg = {"sb": 3433, "ct": -1893, "zw": 6878, "zc": -28902,
          "zs": -25738, "zm": -5833, "kc": 3038, "cc": -2376}
for tab in ["sb", "ct", "zw", "zc", "zs", "zm", "kc", "cc"]:
    i = t.index(tab + ": {")
    j = t.index("surge: [", i)
    seg = t[j:t.index("],", j) + 2]
    chgs = [int(x) for x in re.findall(r'chg"?\s*:\s*(-?\d+)', seg)]
    print(tab, "n=", len(chgs), "min_chg=", min(chgs), "new=", newchg[tab],
          "qualify=", newchg[tab] >= min(chgs))

n = len(re.findall(r"CFTC 持仓更新至 2026-10-06", t))
print("note-'CFTC 持仓更新至 2026-10-06' 次数:", n)

n1 = len(re.findall(r"数据窗口 2016-09-27 ~ 2026-10-06 · 524 个报告周", t))
n2 = len(re.findall(r"数据窗口 1986-01-15 ~ 2026-10-06 · 1935 个报告周", t))
n3 = len(re.findall(r"数据窗口 2011-12 ~ 2026-10 · 773 个 CFTC 报告周", t))
n4 = len(re.findall(r"数据窗口 2009-01-06 ~ 2026-10-13 · 928 个 CFTC 报告周", t))
print("meta counts:", n1, n2, n3, n4)

# 简单条目精确原文（供 replace 用）
for tab in ["zw", "zc", "zs", "zm", "kc", "cc"]:
    i = t.index("  " + tab + ": {")
    j = t.index("},\n", i)
    print(repr(t[i:j + 1])[:260])

# sb/ct 块原文确认
for tab in ["sb", "ct"]:
    i = t.index("  " + tab + ": {")
    j = t.index("\n  },", i)
    print("=====", tab, "block =====")
    print(t[i:j + 5])

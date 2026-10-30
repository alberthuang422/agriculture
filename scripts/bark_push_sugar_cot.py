# -*- coding: utf-8 -*-
"""Bark 推送：白糖（及棉花）CFTC 持仓周度要点

输入: data/cftc/latest/r100_week_summary_<YYYYMMDD>.json
用法: python bark_push_sugar_cot.py [--file PATH] [--dry]
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST = os.path.join(ROOT, "data", "cftc", "latest")
BARK = "https://api.day.app/ehGL5HsAui7weuiBEQFaY6"


def sym(v, digits=1):
    s = "▲" if v > 0 else ("▼" if v < 0 else "—")
    return "%s%.*f" % (s, digits, abs(v))


def fmt_wan(v, digits=1):
    return "%.*f" % (digits, v / 10000.0)


def build(s):
    d = s["sugar"]
    c = s["cotton"]
    net = d["nc_net"]
    side = "净多" if net >= 0 else "净空"
    lines = []
    lines.append("报告期 %s（上期 %s）" % (s["report_date"], s["prev_date"]))
    lines.append("")
    lines.append("非商业 %s %s 万手（%s）" % (side, fmt_wan(abs(net)), sym(d["d_net"] / 10000.0, 2)))
    lines.append("  多 %s 万（%s）｜空 %s 万（%s）"
                 % (fmt_wan(d["nc_l"]), sym(d["d_nc_l"] / 10000.0, 2),
                    fmt_wan(d["nc_s"]), sym(d["d_nc_s"] / 10000.0, 2)))
    lines.append("  归因：%s" % d["attrib"])
    lines.append("总持仓 %s 万（%s）" % (fmt_wan(d["oi"]), sym(d["oi_chg"] / 10000.0, 2)))
    if d.get("ratio") is not None:
        lines.append("净多/OI %.1f%%（全样本 %.0f 分位 · 年内 %.0f 分位）"
                     % (d["ratio"], d["pct_all"] or 0, d["pct_ytd"] or 0))
    cn = d["comm_net"]
    lines.append("商业 %s %s 万手（Δ%s 万）"
                 % ("净多" if cn >= 0 else "净空", fmt_wan(abs(cn)),
                    sym(d.get("d_comm_net", 0) / 10000.0, 2)))
    lines.append("棉花 净多 %s 万（%s）"
                 % (fmt_wan(c["nc_net"]), sym(c["d_net"] / 10000.0, 2)))
    lines.append("")
    lines.append("源：CFTC Legacy Futures-Only（deacot%s）" % s["report_date"][:4])
    lines.append("报告 100 已同步更新")
    title = "白糖 COT %s｜%s %s 万（%s）" % (s["report_date"][5:], side,
                                            fmt_wan(abs(net)), sym(d["d_net"] / 10000.0, 2))
    return title, "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=None)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    if a.file:
        path = a.file
    else:
        cands = sorted(f for f in os.listdir(LATEST) if f.startswith("r100_week_summary_"))
        if not cands:
            raise SystemExit("ERROR: 无 summary 文件")
        path = os.path.join(LATEST, cands[-1])
    s = json.load(io.open(path, encoding="utf-8"))
    title, body = build(s)
    print("TITLE:", title)
    print(body)
    if a.dry:
        print("--- DRY, not sent ---")
        return 0
    payload = {"device_key": BARK.rsplit("/", 1)[-1], "title": title, "body": body,
               "group": "agriculture", "sound": "bell", "isArchive": 1,
               "icon": "https://www.cftc.gov/sites/default/files/cftc-favicon.ico"}
    req = urllib.request.Request("https://api.day.app/push",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    print("PUSH:", urllib.request.urlopen(req, timeout=30).read().decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""CFTC COT 周度取数（报告 100 用）— 通用脚本

流程: 下载 deacot<YYYY>.zip -> 解压 annual.txt -> 解析 8 品种最近两期
       -> 输出 data/cftc/latest/cot_rows_<YYYYMMDD>.json（结构同历史 _update 脚本输入）

字段口径: legacy futures-only / All 块；0-based 列索引见 skill cftc-cot-agri
  7=OI 8=NC_L 9=NC_S 10=NC_SP 11=COM_L 12=COM_S 13=TOT_L 14=TOT_S 15=NR_L 16=NR_S

用法:
  python cftc_cot_weekly_fetch.py                 # 自动取最新报告期
  python cftc_cot_weekly_fetch.py --expect 2026-10-27   # 报告期不符则退出码 2（供轮询）
  python cftc_cot_weekly_fetch.py --zip PATH      # 用本地 zip 校验解析逻辑
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST = os.path.join(ROOT, "data", "cftc", "latest")

# 品种 -> annual.txt 中的市场全名（精确匹配，避免衍生/迷你合约重复计数）
MARKETS = {
    "sb": "SUGAR NO. 11 - ICE FUTURES U.S.",
    "ct": "COTTON NO. 2 - ICE FUTURES U.S.",
    "zw": "WHEAT-SRW - CHICAGO BOARD OF TRADE",
    "zc": "CORN - CHICAGO BOARD OF TRADE",
    "zs": "SOYBEANS - CHICAGO BOARD OF TRADE",
    "zm": "SOYBEAN MEAL - CHICAGO BOARD OF TRADE",
    "kc": "COFFEE C - ICE FUTURES U.S.",
    "cc": "COCOA - ICE FUTURES U.S.",
}
IDX = dict(oi=7, nc_l=8, nc_s=9, nc_sp=10, comm_l=11, comm_s=12,
           tot_l=13, tot_s=14, nr_l=15, nr_s=16)


def fetch_zip(year: int, dest: str) -> str:
    url = "https://www.cftc.gov/files/dea/history/deacot%d.zip" % year
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as fh:
        fh.write(r.read())
    return url


def load_rows(zip_path: str):
    """返回 {key: {date: {fields}}}"""
    out = {k: {} for k in MARKETS}
    with zipfile.ZipFile(zip_path) as z:
        name = [n for n in z.namelist() if n.lower().endswith(".txt")][0]
        raw = z.read(name).decode("utf-8", "replace")
    rdr = csv.reader(io.StringIO(raw))
    next(rdr, None)
    for row in rdr:
        if len(row) < 50:
            continue
        name = row[0].strip().strip('"')
        key = None
        for k, m in MARKETS.items():
            if name.upper() == m.upper():
                key = k
                break
        if key is None:
            continue
        d = row[2].strip().strip('"')
        rec = {"date": d}
        for f, i in IDX.items():
            rec[f] = int(float(row[i].replace(",", "").strip() or 0))
        # 官方 Δ 列（38/39 = ΔNC_L / ΔNC_S），仅作校验
        rec["d_nc_l"] = int(float(row[38].replace(",", "").strip() or 0))
        rec["d_nc_s"] = int(float(row[39].replace(",", "").strip() or 0))
        out[key][d] = rec
    return out


def build(rows: dict):
    dates = sorted({d for s in rows.values() for d in s})
    if len(dates) < 2:
        raise SystemExit("ERROR: 不足两期数据，日期=%s" % dates)
    cur_d, prev_d = dates[-1], dates[-2]
    new = {}
    for k, s in rows.items():
        if cur_d not in s or prev_d not in s:
            raise SystemExit("ERROR: %s 缺 %s 或 %s" % (k, prev_d, cur_d))
        c, p = s[cur_d], s[prev_d]
        r = dict(c)
        r["chg"] = [c[f] - p[f] for f in ("nc_l", "nc_s", "nc_sp", "comm_l", "comm_s",
                                          "tot_l", "tot_s", "nr_l", "nr_s")]
        r["chg_oi_calc"] = c["oi"] - p["oi"]
        # 校验：官方 Δ 应等于逐周差值
        warn = []
        if r["chg"][0] != c["d_nc_l"]:
            warn.append("ΔNC_L 官方 %d vs 计算 %d" % (c["d_nc_l"], r["chg"][0]))
        if r["chg"][1] != c["d_nc_s"]:
            warn.append("ΔNC_S 官方 %d vs 计算 %d" % (c["d_nc_s"], r["chg"][1]))
        r["warn"] = warn
        new[k] = r
    return cur_d, prev_d, new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect", default=None, help="期望报告期 YYYY-MM-DD；不符退出码 2")
    ap.add_argument("--zip", default=None, help="本地 zip 路径（跳过下载）")
    ap.add_argument("--keep", action="store_true", help="保留下载的 zip")
    a = ap.parse_args()

    tag = (a.expect or "").replace("-", "") or "probe"
    if a.zip:
        zp = a.zip
        src = "local:" + os.path.basename(zp)
    else:
        year = int((a.expect or "2026-01-01")[:4])
        zp = os.path.join(LATEST, "deacot%d_fresh_%s.zip" % (year, tag))
        url = fetch_zip(year, zp)
        src = url + " -> " + os.path.basename(zp)
        print("downloaded", os.path.getsize(zp), "bytes")

    rows = load_rows(zp)
    cur_d, prev_d, new = build(rows)
    print("report date =", cur_d, " prev =", prev_d, "| src:", src)
    for k, r in new.items():
        print("  %-3s oi=%9d nc_l=%8d nc_s=%8d net=%9d chg=%s %s"
              % (k, r["oi"], r["nc_l"], r["nc_s"], r["nc_l"] - r["nc_s"],
                 r["chg"][0], ("WARN " + ";".join(r["warn"])) if r["warn"] else ""))

    if a.expect and cur_d != a.expect:
        print("EXPECT_MISMATCH: latest=%s expect=%s" % (cur_d, a.expect))
        sys.exit(2)

    out = os.path.join(LATEST, "cot_rows_%s.json" % cur_d.replace("-", ""))
    payload = {"rows": rows, "new": new, "report_date": cur_d, "prev_date": prev_d, "source": src}
    with io.open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    print("WROTE", out)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""报告 100（CFTC 四窗联动图）周更 — 通用幂等脚本

输入: data/cftc/latest/cot_rows_<YYYYMMDD>.json（由 cftc_cot_weekly_fetch.py 产出）
动作:
  1) 8 条 DATA_* 序列各追加一条
  2) COT_SNAP 的 sb/ct 整块 + 6 条 simple 行重写
  3) 元信息（数据窗口周计数 / 更新日期 / 最新一句话）同步
  4) sugar、cotton 长序列 CSV 追加当期（供全样本分位）
  5) 输出 data/cftc/latest/r100_week_summary.json（含推送所需统计）

用法:
  python r100_weekly_update.py --cot data/cftc/latest/cot_rows_20261027.json \
      --ct-close 77.87 [--sb-close 20.1] [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "reports", "100_CFTC", "cftc持仓.html")
LATEST = os.path.join(ROOT, "data", "cftc", "latest")
SUGAR_LONG = os.path.join(ROOT, "data", "cftc", "sugar", "sugar_cftc_futonly_1986_2026.csv")
COTTON_LONG = os.path.join(ROOT, "data", "cftc", "cotton", "cotton_cftc_futonly_1995_2026.csv")

SIMPLE = {"zw": ("5,000 BUSHELS", "001602"), "zc": ("5,000 BUSHELS", "002602"),
          "zs": ("5,000 BUSHELS", "005602"), "zm": ("100 SHORT TONS", "026603"),
          "kc": ("37,500 POUNDS", "083731"), "cc": ("10 METRIC TONS", "073732")}
VARS = {"sb": "DATA_SUGAR", "ct": "DATA_COTTON", "zw": "DATA_ZW", "zc": "DATA_ZC",
        "zs": "DATA_ZS", "zm": "DATA_ZM", "kc": "DATA_KC", "cc": "DATA_CC"}


def series_span(t, var):
    j = t.index("var " + var + " =")
    k = t.index("]};", j)
    return j, k


def append_series(t, var, entry):
    j, k = series_span(t, var)
    return t[:k] + "," + entry + t[k:]


def rebuild_cot_snap(t, rows, cur_d):
    """重写 COT_SNAP 的 sb/ct 块（保留 unit/code/traders/totalTraders 原值）"""
    start = t.index("  sb: {", t.index("COT_SNAP"))
    end = t.index("  zw: {", start)
    seg = t[start:end]
    m_tt = re.findall(r"totalTraders: (\d+)", seg)
    m_tr = re.findall(r"traders: \[([^\]]*)\]", seg)
    if len(m_tt) < 2 or len(m_tr) < 2:
        raise SystemExit("ERROR: 无法解析 COT_SNAP sb/ct 的 traders 字段")
    out = []
    for i, key in enumerate(("sb", "ct")):
        r = rows[key]
        vals = [r["nc_l"], r["nc_s"], r["nc_sp"], r["comm_l"], r["comm_s"],
                r["tot_l"], r["tot_s"], r["nr_l"], r["nr_s"]]
        unit = "112,000 POUNDS" if key == "sb" else "50,000 POUNDS"
        code = "080732" if key == "sb" else "033661"
        tail = ",\n" if key == "sb" else "\n,\n"
        out.append(
            "  %s: {\n    date: '%s', unit: '%s', code: '%s',\n"
            "    oi: %d, chg_oi: %d, totalTraders: %s,\n"
            "    vals: [%s],\n    chg:  [%s],\n    traders: [%s]\n  }%s"
            % (key, cur_d, unit, code, r["oi"], r["chg_oi_calc"], m_tt[i],
               ", ".join(map(str, vals)), ", ".join(map(str, r["chg"])),
               m_tr[i], tail))
    # 原结构: "  }\n,\n  zw:" —— 第二个块结尾后保留原分隔
    return t[:start] + "".join(out) + t[end:]


def rebuild_simple(t, rows, cur_d):
    for key, (unit, code) in SIMPLE.items():
        r = rows[key]
        v5 = [r["nc_l"], r["nc_s"], r["nc_sp"], r["comm_l"], r["comm_s"]]
        new = ('  %s: {"simple":true,"date":"%s","unit":"%s","code":"%s","oi":%d,"chg_oi":%d,'
               '"vals":[%s],"chg":[%s]},'
               % (key, cur_d, unit, code, r["oi"], r["chg_oi_calc"],
                  ",".join(map(str, v5)), ",".join(map(str, r["chg"][:5]))))
        pat = re.compile(r"  %s: \{\"simple\":true[^\n]*?\}," % key)
        t2, n = pat.subn(lambda m: new, t, count=1)
        if n != 1:
            raise SystemExit("ERROR: %s simple 行未找到" % key)
        t = t2
    return t


def update_meta(t, cur_d, ct_row):
    # 1) 数据窗口计数 +1、止期同步（10 位日期则更新到日，否则到月）
    def win(m):
        start, end, n = m.group(1), m.group(2), int(m.group(3))
        ne = cur_d if len(end) == 10 else cur_d[:7]
        return "数据窗口 %s ~ %s · %d 个" % (start, ne, n + 1)
    t, c1 = re.subn(r"数据窗口 (\S+) ~ (\d{4}-\d{2}(?:-\d{2})?) · (\d+) 个", win, t)

    # 2) 更新日期
    t, c2 = re.subn(r"CFTC 持仓更新至 \d{4}-\d{2}-\d{2}", "CFTC 持仓更新至 " + cur_d, t)

    # 3) 最新一句话（棉花 Tab 说明位）
    net = ct_row["nc_l"] - ct_row["nc_s"]
    word = "净多" if net >= 0 else "净空"
    sent = "最新（%s）：%s %.1f 万手、OI %.1f 万手，均处多年高位区。" % (
        cur_d, word, abs(net) / 10000, ct_row["oi"] / 10000)
    t, c3 = re.subn(r"最新（\d{4}-\d{2}-\d{2}）：[^']*", sent, t)
    return t, (c1, c2, c3)


def append_long(path, cur_d, r):
    """向长序列 CSV 追加当期（幂等，已存在则跳过）"""
    if not os.path.exists(path):
        return "MISSING"
    with io.open(path, encoding="utf-8-sig") as fh:
        txt = fh.read()
    lines = txt.rstrip("\n").split("\n")
    if lines[-1].startswith(cur_d):
        return "SKIP"
    hdr = lines[0].lstrip("\ufeff").split(",")
    rec = {h: "" for h in hdr}
    rec.update({"date": cur_d, "oi": r["oi"], "nc_l": r["nc_l"], "nc_s": r["nc_s"],
                "nc_sp": r["nc_sp"], "c_l": r["comm_l"], "c_s": r["comm_s"],
                "nr_l": r["nr_l"], "nr_s": r["nr_s"],
                "nc_net": r["nc_l"] - r["nc_s"],
                "c_net": r["comm_l"] - r["comm_s"],
                "nr_net": r["nr_l"] - r["nr_s"],
                "nc_l_chg": r["chg"][0], "nc_s_chg": r["chg"][1],
                "c_l_chg": r["chg"][3], "c_s_chg": r["chg"][4]})
    row = ",".join(str(rec.get(h, "")) for h in hdr)
    with io.open(path, "a", encoding="utf-8", newline="") as fh:
        fh.write("\n" + row)
    return "OK"


def pct_rank(sample, value):
    if not sample:
        return None
    lo = sum(1 for v in sample if v < value)
    return round(lo / len(sample) * 100, 1)


def sugar_stats(cot, cur_d, r):
    """净多 /OI 归一 + 年内、全样本分位"""
    hist = []
    if os.path.exists(SUGAR_LONG):
        with io.open(SUGAR_LONG, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                hist.append((row["date"], float(row["nc_net"]) / float(row["oi"])))
    # 用当年 zip 全部周覆盖历史尾部（长序列可能有滞后）
    for d, s in cot["rows"]["sb"].items():
        hist.append((d, (s["nc_l"] - s["nc_s"]) / s["oi"]))
    hist = sorted({d: v for d, v in hist}.items())
    vals = [v for d, v in hist if d < cur_d]
    ratio = (r["nc_l"] - r["nc_s"]) / r["oi"]

    ytd = [v for d, v in hist if d.startswith(cur_d[:4]) and d < cur_d]
    # 商业净头寸历史分位（负值越小=商业越空）
    cvals = []
    if os.path.exists(SUGAR_LONG):
        with io.open(SUGAR_LONG, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                cvals.append(float(row["c_net"]) / float(row["oi"]))
    cvals.append((r["comm_l"] - r["comm_s"]) / r["oi"])
    return {
        "ratio": round(ratio * 100, 2),
        "pct_all": pct_rank(vals, ratio),
        "pct_ytd": pct_rank(ytd, ratio),
        "n_all": len(vals),
        "comm_ratio": round((r["comm_l"] - r["comm_s"]) / r["oi"] * 100, 2),
        "comm_pct_all": pct_rank(sorted(cvals), (r["comm_l"] - r["comm_s"]) / r["oi"]),
    }


def attribution(chg_net, dl, ds):
    if chg_net > 0 and dl > 0 and ds <= 0:
        return "多头主动增仓（趋势可信）"
    if chg_net > 0 and dl < 0 and ds < 0:
        return "空头回补主导（动能脆弱）"
    if chg_net < 0 and dl < 0 and ds > 0:
        return "主动转空（看跌信号最强）"
    if chg_net < 0 and dl > 0 and ds > 0:
        return "多空双增、空增更多（分歧扩大偏空）"
    if chg_net > 0:
        return "多空双增、多增更多（分歧扩大偏多）"
    return "其他组合"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cot", required=True)
    ap.add_argument("--sb-close", type=float, default=None)
    ap.add_argument("--ct-close", type=float, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--html", default=HTML, help="目标 HTML（回归测试用副本）")
    ap.add_argument("--out", default=None, help="dry-run 时把结果另存以便 diff")
    ap.add_argument("--force", action="store_true", help="跳过幂等状态检查（仅测试）")
    a = ap.parse_args()

    cot = json.load(io.open(a.cot, encoding="utf-8"))
    rows = cot["new"]
    cur_d = cot["report_date"]
    prev_d = cot["prev_date"]

    t = io.open(a.html, encoding="utf-8").read()
    j, k = series_span(t, "DATA_SUGAR")
    if (not a.force) and ('"date": "%s"' % cur_d) in t[j:k]:
        print("ALREADY UPDATED %s" % cur_d)
        return 0

    if a.dry_run:
        t_orig = t

    # 1) 序列追加
    for key, var in VARS.items():
        r = rows[key]
        close = a.sb_close if key == "sb" else (a.ct_close if key == "ct" else None)
        cval = ("%.2f" % close) if close is not None else "null"
        net = r["nc_l"] - r["nc_s"]
        if key == "sb":
            # DATA_SUGAR 历史写法带空格；DATA_COTTON 为紧凑格式
            entry = ('{"date": "%s", "close": %s, "nc_net": %d, "nc_l": %d, "nc_s": %d, "oi": %d}'
                     % (cur_d, cval, net, r["nc_l"], r["nc_s"], r["oi"]))
        else:
            entry = ('{"date":"%s","close":%s,"nc_net":%d,"nc_l":%d,"nc_s":%d,"oi":%d}'
                     % (cur_d, cval, net, r["nc_l"], r["nc_s"], r["oi"]))
        t = append_series(t, var, entry)

    # 2) COT_SNAP
    t = rebuild_cot_snap(t, rows, cur_d)
    t = rebuild_simple(t, rows, cur_d)

    # 3) 元信息
    t, counts = update_meta(t, cur_d, rows["ct"])

    # 4) 写出
    if not a.dry_run:
        io.open(a.html, "w", encoding="utf-8", newline="").write(t)
        st = {"sugar": append_long(SUGAR_LONG, cur_d, rows["sb"]),
              "cotton": append_long(COTTON_LONG, cur_d, rows["ct"])}
    else:
        if a.out:
            io.open(a.out, "w", encoding="utf-8", newline="").write(t)
        st = {"sugar": "DRY", "cotton": "DRY"}

    # 5) 汇总 + 统计
    sb, ct = rows["sb"], rows["ct"]
    psb = cot["rows"]["sb"][prev_d]
    net = sb["nc_l"] - sb["nc_s"]
    dnet = net - (psb["nc_l"] - psb["nc_s"])
    comm_net = sb["comm_l"] - sb["comm_s"]
    d_comm = comm_net - (psb["comm_l"] - psb["comm_s"])
    stats = sugar_stats(cot, cur_d, sb)
    summary = {
        "report_date": cur_d, "prev_date": prev_d,
        "sugar": {
            "oi": sb["oi"], "oi_chg": sb["chg_oi_calc"],
            "nc_l": sb["nc_l"], "nc_s": sb["nc_s"], "nc_net": net,
            "d_nc_l": sb["chg"][0], "d_nc_s": sb["chg"][1], "d_net": dnet,
            "comm_l": sb["comm_l"], "comm_s": sb["comm_s"],
            "comm_net": comm_net, "d_comm_net": d_comm,
            "attrib": attribution(dnet, sb["chg"][0], sb["chg"][1]),
            **stats,
        },
        "cotton": {"oi": ct["oi"], "nc_net": ct["nc_l"] - ct["nc_s"],
                   "d_net": ct["chg"][0] - ct["chg"][1],
                   "nc_l": ct["nc_l"], "nc_s": ct["nc_s"]},
        "close": {"sb": a.sb_close, "ct": a.ct_close},
        "meta": {"win_counts": counts, "long_csv": st},
    }
    out = os.path.join(LATEST, "r100_week_summary_%s.json" % cur_d.replace("-", ""))
    if a.dry_run:
        out = os.path.join(LATEST, "r100_week_summary_%s.dry.json" % cur_d.replace("-", ""))
    json.dump(summary, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("report=%s prev=%s dry=%s" % (cur_d, prev_d, a.dry_run))
    print("meta replacements: windows=%d date=%d note=%d" % counts)
    print("sugar: net=%d d_net=%d (dL=%+d dS=%+d) oi=%d (%+d) | net/OI=%.2f%% "
          "全样本分位=%.1f%% 年内分位=%.1f%% | %s"
          % (net, dnet, sb["chg"][0], sb["chg"][1], sb["oi"], sb["chg_oi_calc"],
             stats["ratio"], stats["pct_all"] or 0, stats["pct_ytd"] or 0,
             summary["sugar"]["attrib"]))
    print("cotton: net=%d d_net=%d oi=%d" % (summary["cotton"]["nc_net"],
                                             summary["cotton"]["d_net"], ct["oi"]))
    print("close: sb=%s ct=%s | long csv: %s" % (a.sb_close, a.ct_close, st))
    if not a.dry_run:
        print("WROTE", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

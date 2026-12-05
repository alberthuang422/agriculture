#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""报告 125：印度 ISMA 榨季累计产糖（2015/16–2026/27）

数据源：data/fundamentals/sugar/india_isma_monthly_cumulative_2015_2027.csv
横轴：11月起（用户要求），11 个 category：11,12,1,2,3,4,5,6,7,8,9
"""
import csv, json, os
from datetime import datetime
from collections import OrderedDict, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV = os.path.join(ROOT, "data", "fundamentals", "sugar",
                   "india_isma_monthly_cumulative_2015_2027.csv")
OUT = os.path.join(ROOT, "reports", "125_印度ISMA榨季累计产糖_2015_2027.html")

MONTHS = ["11月", "12月", "1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月"]
SEASONS = ["2015/16", "2016/17", "2017/18", "2018/19", "2019/20", "2020/21",
           "2021/22", "2022/23", "2023/24", "2024/25", "2025/26", "2026/27"]
CUR = "2026/27"


def load():
    rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig")))
    sugar, mills, basis = defaultdict(dict), defaultdict(dict), {}
    meta = {}
    for r in rows:
        s, mi = r["season"], int(r["month_idx"])
        pos = mi - 1                       # 11月 -> 0
        if not (0 <= pos < len(MONTHS)):
            raise ValueError("month_idx 越界: %s %s" % (s, mi))
        v = r["cum_sugar_lakh_t"].strip()
        if v and v != "NA":
            sugar[s][pos] = float(v)
        m = r["mills"].strip()
        if m and m != "NA":
            mills[s][pos] = int(m)
        basis[s] = r["basis"]
        meta.setdefault(s, {})[pos] = r
    return sugar, mills, basis, meta


def series(dct, s):
    return [dct[s].get(i) for i in range(len(MONTHS))]


def lab(s):
    a, b = s.split("/")
    return a[2:] + "/" + b


def fmt(v, nd=1):
    return "—" if v is None else f"{v:,.{nd}f}"


def delta(cur, prev):
    """同比单元格：▲/▼/＝ + 颜色类（色弱安全，符号非仅靠颜色）"""
    if cur is None or prev is None or prev == 0:
        return '<td class="num">—</td>'
    pct = (cur / prev - 1) * 100
    if abs(pct) < 0.05:
        return '<td class="num">＝ 0.0%</td>'
    cls = "pos" if pct > 0 else "neg"
    sym = "▲" if pct > 0 else "▼"
    return f'<td class="num {cls}">{sym} {pct:+.1f}%</td>'


def main():
    sugar, mills, basis, meta = load()

    # ---- 季末总表（11 月、2 月、9 月末三点 + 全季） ----
    trs = []
    for i, s in enumerate(SEASONS):
        prev = SEASONS[i - 1] if i > 0 else None
        cls = ' class="cur"' if s == CUR else ""
        nov, feb, end = sugar[s].get(0), sugar[s].get(3), sugar[s].get(10)
        pnov = sugar[prev].get(0) if prev else None
        pfeb = sugar[prev].get(3) if prev else None
        pend = sugar[prev].get(10) if prev else None
        # 26/27 的 9 月末为 ISMA 首估（预估），不参与同比——与「不拿预估值算同比」的纪律一致
        end_cell = fmt(end) + " <span style=\"color:#8b98a5;font-size:11px\">预</span>" if s == CUR and end is not None else fmt(end)
        end_delta = '<td class="num">—</td>' if s == CUR else delta(end, pend)
        bd = "净" if basis[s] == "net" else "毛"
        trs.append(
            f'<tr{cls}><td>{lab(s)}</td><td class="num">{fmt(nov)}</td>{delta(nov, pnov)}'
            f'<td class="num">{fmt(feb)}</td>{delta(feb, pfeb)}'
            f'<td class="num">{end_cell}</td>{end_delta}'
            f'<td class="num">{bd}</td></tr>'
        )
    table_html = "\n".join(trs)

    # ---- 图中数据 ----
    # 作图纪律：只画「真实月末实测点」。
    #   - 26/27 的 9 月值 265 是 ISMA 首估（预估），不进入曲线，仅用于 KPI 进度率
    #   - 22/23 的 4 月槽位实为 4/15 半月值，非月末，剔除以免与月末点混轴
    EXCLUDE = {("2026/27", 10), ("2022/23", 5)}
    raw = []
    for s in SEASONS:
        sug = [None if (s, i) in EXCLUDE else v for i, v in enumerate(series(sugar, s))]
        mil = [None if (s, i) in EXCLUDE else v for i, v in enumerate(series(mills, s))]
        raw.append({
            "season": s,
            "sugar": sug,
            "mills": mil,
            "basis": basis[s],
        })
    data_js = json.dumps(raw, ensure_ascii=False)

    # ---- KPI ----
    c_nov = sugar[CUR][0]
    p_nov = sugar["2025/26"][0]
    nov_yoy = (c_nov / p_nov - 1) * 100
    c_mills = mills[CUR][0]
    p_mills = mills["2025/26"][0]
    # 近 5 季 11 月箱体（同口径净糖，22/23–25/26）
    net_nov = [sugar[s][0] for s in ["2022/23", "2023/24", "2024/25", "2025/26"]]
    # 26/27 季末预估进度（预估口径，仅参考）
    est_end = 265.0   # ISMA 2026-11-25 首次预估，与 CSV 的 9 月行一致
    prog = c_nov / est_end * 100 if est_end else None

    tpl = open(os.path.join(ROOT, "scripts", "_tpl_125.html"), encoding="utf-8").read()
    html = (tpl.replace("__TABLE__", table_html)
               .replace("__DATA__", data_js)
               .replace("__MONTHS__", json.dumps(MONTHS, ensure_ascii=False))
               .replace("__NOV__", f"{c_nov:.2f}")
               .replace("__NOVYOY__", f"{nov_yoy:+.1f}")
               .replace("__NOVPREV__", f"{p_nov:.2f}")
               .replace("__MILLS__", str(c_mills))
               .replace("__MILLSYOY__", f"{c_mills - p_mills:+d}")
               .replace("__MILLSPREV__", str(p_mills))
               .replace("__BOXLO__", f"{min(net_nov):.1f}")
               .replace("__BOXHI__", f"{max(net_nov):.1f}")
               .replace("__EST__", f"{est_end:.0f}")
               .replace("__PROG__", f"{prog:.1f}")
               .replace("__GEN__", datetime.now().strftime("%Y-%m-%d %H:%M")))
    open(OUT, "w", encoding="utf-8").write(html)
    print("written:", OUT, len(html), "chars")


if __name__ == "__main__":
    main()
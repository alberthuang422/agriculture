#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
生成报告 116：巴西中南部榨季累计压榨量 / 累计产糖量 交互折线（2014/15–2026/27）。

数据源（均为本地已校验文件，勿手改数字）：
  data/fundamentals/sugar/brazil_ytd_apr_dec_crush_2015_2026_wide.csv   （CS，Mt；文件名沿用，
      2026-11-07 起内含 2014/15 榨季）
  data/fundamentals/sugar/brazil_ytd_apr_dec_wide_2015_2026.csv         （CS，万吨；同上）
  data/fundamentals/sugar/mapa/mapa_hist_cumulative_long.csv            （取各季 10/15 半月点）
  data/fundamentals/sugar/mapa/mapa_sucro_cumulative_long.csv           （26/27 的 10/15 半月点覆盖）
底层 = MAPA/SAPCANA 累计报表，vintage 2026-10-15。
2014/15 榨季 2026-11-07 补齐：官方半月刊 PDF（arquivos-2014-2015，01-/16- 期次共 32 份）+
官方合并版 xls（Acompanhamentodaproduo20142015.xls，季末总量与 PDF 一致）。

月度锚点文件保持「月末」语义不变；10/15 是半月进度点，运行时从 MAPA 累计长表注入，
在横轴 9月 与 10月 之间单列一个 category。14/15 及 18/19 起共 10 个季有 10/15 值；
2015/16–2017/18 为月刊、只有月末版，该点为 null（真实缺口，非缺失），connectNulls 跨过。

输出：reports/116_巴西中南部累计压榨与产糖_2014_2026.html
用法：python scripts/build_report116_brazil_ytd_20261028.py
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F_CRUSH = os.path.join(ROOT, "data", "fundamentals", "sugar",
                       "brazil_ytd_apr_dec_crush_2015_2026_wide.csv")
F_SUGAR = os.path.join(ROOT, "data", "fundamentals", "sugar",
                       "brazil_ytd_apr_dec_wide_2015_2026.csv")
F_CUM = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa",
                     "mapa_sucro_cumulative_long.csv")
F_HIST = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa",
                      "mapa_hist_cumulative_long.csv")
OUT = os.path.join(ROOT, "reports", "116_巴西中南部累计压榨与产糖_2014_2026.html")

# 9 个月末 + 1 个半月进度点（10/15 插在 9月 与 10月 之间，索引 6）
MONTHS = ["4月", "5月", "6月", "7月", "8月", "9月", "10/15", "10月", "11月", "12月"]
OCT_IDX = 6


def load(path):
    out = {}
    with open(path, encoding="utf-8-sig") as fh:
        for r in csv.reader(fh):
            if not r or r[0] == "region":
                continue
            if r[0] == "CS":
                out[r[1]] = [float(x) if x else None for x in r[2:]]
    return out


def _season_key(s):
    """把 '2026/27' 与 '2025/2026' 统一成 '2025/2026' 形式。"""
    parts = s.replace("-", "/").replace("_", "/").split("/")
    y = int(parts[0][:4])
    return f"{y}/{y + 1}"


def oct15_map():
    """从 MAPA 累计长表取各季 CS 的 10/15 半月累计 → {season: (crush Mt, sugar 万吨)}。

    先读历史长表（14/15 及 18/19–25/26），再用当期长表覆盖 26/27。
    15/16–17/18 为月刊、无 10/15 期次，不在返回结果中（图上该点为 null）。
    """
    out = {}
    for path in (F_HIST, F_CUM):
        with open(path, encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if r["region"] != "CS":
                    continue
                if not r["period_end"].endswith("-10-15"):
                    continue
                if not r["cane_t"] or not r["sugar_t"]:
                    continue
                out[_season_key(r["season"])] = (
                    float(r["cane_t"]) / 1e6,
                    float(r["sugar_t"]) / 1e4,
                )
    if "2026/2027" not in out:
        raise SystemExit("缺少 2026/27 CS @2026-10-15")
    return out


def build_data():
    crush, sugar = load(F_CRUSH), load(F_SUGAR)
    o15 = oct15_map()
    rows = []
    for s in sorted(sugar):
        c = list(crush.get(s, [None] * 9))
        g = list(sugar[s])
        # 在 9 月后插入半月点：有 10/15 期次的榨季填值，月刊季（15/16–17/18）留 null
        hit = o15.get(s)
        if hit:
            c.insert(OCT_IDX, round(hit[0], 1))
            g.insert(OCT_IDX, round(hit[1], 1))
        else:
            c.insert(OCT_IDX, None)
            g.insert(OCT_IDX, None)
        n = len(g)
        kg = [round(g[i] / c[i] * 10, 1) if g[i] and c[i] else None for i in range(n)]
        rows.append(dict(season=s, crush=c, sugar=g, kg=kg))
    return rows


def label(season):
    a, b = season.split("/")
    return a[2:] + "/" + b[2:]


def table_html(rows):
    trs = []
    for i, d in enumerate(rows):
        p = rows[i - 1] if i else None
        c9, g9, k9 = d["crush"][5], d["sugar"][5], d["kg"][5]

        def delta(cur, prev, unit=""):
            if prev in (None, 0) or cur is None:
                return '<td class="num">—</td>'
            v = cur / prev - 1
            cls = "pos" if v > 0 else ("neg" if v < 0 else "")
            sym = "▲" if v > 0.0005 else ("▼" if v < -0.0005 else "＝")
            return f'<td class="num {cls}">{sym} {v*100:+.1f}%</td>'

        cls_cur = ' class="cur"' if d["season"] == "2026/2027" else ""
        trs.append(
            f"<tr{cls_cur}><td>{label(d['season'])}</td>"
            f"<td class=\"num\">{c9:,.1f}</td>{delta(c9, p['crush'][5] if p else None)}"
            f"<td class=\"num\">{g9:,.1f}</td>{delta(g9, p['sugar'][5] if p else None)}"
            f"<td class=\"num\">{k9:,.1f}</td>{delta(k9, p['kg'][5] if p else None)}</tr>"
        )
    return "\n".join(trs)


TPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>巴西中南部：榨季累计压榨 × 累计产糖（2014/15–2026/27）</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
:root{--bg:#0d1117;--card:#161b22;--line:#2d333b;--ink:#e6edf3;--muted:#8b98a5;--blue:#58a6ff;--sky:#56B4E9;--orange:#E69F00;--purple:#CC79A7;--verm:#F0643C;--ok:#009E73;--up:#F0643C;--dn:#56B4E9}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.65 "Microsoft YaHei","PingFang SC",Arial,sans-serif}
.wrap{max-width:1320px;margin:0 auto;padding:26px 22px 46px}
h1{font-size:24px;line-height:1.35;margin:0 0 6px}
.subtitle{color:var(--muted);font-size:13px}
.top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}
.badge{background:#1f2a3a;color:var(--blue);border:1px solid #2f4156;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:700;white-space:nowrap}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px;margin:20px 0 14px}
.kpi,.panel{background:var(--card);border:1px solid var(--line);border-radius:12px}
.kpi{padding:12px 14px}
.kpi .lab{color:var(--muted);font-size:12px}
.kpi .val{font-size:19px;font-weight:750;margin-top:3px;font-variant-numeric:tabular-nums}
.kpi .sub{color:var(--muted);font-size:11px;margin-top:2px}
.pos{color:var(--up)}.neg{color:var(--dn)}
.panel{padding:14px 16px;margin-top:14px}
.panel h2{font-size:16px;margin:0 0 4px;color:#cfe3f5}
.panel .desc{color:var(--muted);font-size:12px;margin:0 0 10px}
.chart{width:100%;height:460px}
.verdict{margin-top:16px;padding:14px 16px;border:1px solid #4a3c1d;background:#231d10;border-radius:10px;color:#f5e3b0;font-size:13.5px}
.verdict b{color:#ffd766}
.ctl{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 14px}
.preset{display:flex;flex-wrap:wrap;gap:7px;padding-bottom:10px;margin-bottom:10px;border-bottom:1px dashed #222933}
.btn{font:12px/1 "Microsoft YaHei",Arial;cursor:pointer;border:1px solid var(--line);background:#12171e;color:#c3d0dc;border-radius:8px;padding:7px 11px}
.btn:hover{border-color:#3d4a5c}
.chip{display:inline-flex;align-items:center;gap:7px;cursor:pointer;user-select:none;border:1px solid var(--line);background:#12171e;color:#8b98a5;border-radius:8px;padding:6px 11px;font-size:12.5px;font-variant-numeric:tabular-nums}
.chip.on{background:#1b2532;border-color:#3f5872;color:#e6edf3}
.chip .sw{width:20px;height:0;border-top-width:3px;border-top-style:solid;display:inline-block}
.chip.cur{border-width:2px;border-color:#6b7f96}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin-top:8px}
th,td{border-bottom:1px solid #222933;padding:7px 8px;text-align:right;white-space:nowrap}
th{background:#1b222b;color:#a9bcd0;font-weight:700}
th:first-child,td:first-child{text-align:left}
td.num,th.num{font-variant-numeric:tabular-nums}
tr.cur td{background:#1a2431;color:#fff;font-weight:700}
.table-scroll{overflow-x:auto}
.note{color:var(--muted);font-size:11.5px;margin-top:12px;line-height:1.75}
.note b{color:#b9c6d2}
.foot{margin-top:16px;color:#69788a;font-size:11px;text-align:right}
@media(max-width:980px){.kpis{grid-template-columns:repeat(3,1fr)}}
@media(max-width:640px){.kpis{grid-template-columns:repeat(2,1fr)}.chart{height:380px}}
</style>
</head>
<body>
<main class="wrap">
<header class="top">
  <div>
    <h1>巴西中南部：榨季累计压榨 × 累计产糖</h1>
    <div class="subtitle">2014/15 – 2026/27 · 12 个完整榨季 + 1 个进行中 · 榨季自 4/1 起算，横轴为月末累计值；9 月后另列一个 10/15 半月进度点（14/15 及 18/19 起有该期次）</div>
    <div class="subtitle">数据口径：MAPA/SAPCANA 累计报表（官方一手）· vintage 2026-10-15 · 26/27 的 10 月后半月至次年 3 月尚未发生</div>
  </div>
  <div class="badge">榨季进度 116</div>
</header>

<div class="verdict"><b>核心结论：26/27 的糖产量缺口约八成来自出糖强度下降，压榨量只占两成，不是主因。</b>
截至 <b>10/15</b>，累计压榨 <b>509.7 Mt</b>，同比 <b>−2.9%</b>；累计产糖 <b>3,080.3 万吨</b>，同比 <b>−14.6%</b>。出糖强度从 68.7 掉到 <b>60.4 kg/t</b>（−12.0%）。
两因子分解（恒等式 sugar = cane × yield，残差 0.00）：压榨量效应 <b>−105.2 万吨（20.0%）</b>、出糖强度效应 <b>−419.6 万吨（80.0%）</b>。
需要留意节奏：9/30→10/15 这半月压榨仅 <b>27.3 Mt（同比 −21.3%）</b>，累计压榨同比从 −1.6% 扩大到 <b>−2.9%</b>——压榨端的拖累在季末加速而非收窄。三因子口径（8/31 可比，mix 46.15% vs 52.50%）显示制糖比贡献 −330 万吨，是出糖强度下降的主因。</div>

<div class="kpis">
  <div class="kpi"><div class="lab">26/27 累计压榨（10/15）</div><div class="val">509.7 Mt</div><div class="sub neg">▼ 同比 −2.9%</div></div>
  <div class="kpi"><div class="lab">26/27 累计产糖（10/15）</div><div class="val">3,080.3 万吨</div><div class="sub neg">▼ 同比 −14.6%</div></div>
  <div class="kpi"><div class="lab">26/27 出糖强度</div><div class="val">60.4 kg/t</div><div class="sub neg">▼ 25/26 为 68.7</div></div>
  <div class="kpi"><div class="lab">26/27 累计制糖比（至8月）</div><div class="val">46.15%</div><div class="sub neg">▼ 25/26 为 52.50%</div></div>
  <div class="kpi"><div class="lab">压榨量历史最高季</div><div class="val">653.2 Mt</div><div class="sub">23/24（全季）</div></div>
  <div class="kpi"><div class="lab">12 季全季压榨箱体</div><div class="val">525 – 653 Mt</div><div class="sub">无系统性扩张</div></div>
</div>

<section class="panel">
  <h2>榨季显示控制</h2>
  <p class="desc">点击榨季标签可切换显隐，两张图同步生效；也可用右侧预设。</p>
  <div class="preset">
    <button class="btn" data-preset="all">全部 13 季</button>
    <button class="btn" data-preset="recent">近六季 21/22–26/27</button>
    <button class="btn" data-preset="early">前六季 14/15–19/20</button>
    <button class="btn" data-preset="cur">仅 26/27 + 25/26</button>
    <button class="btn" data-preset="none">清空</button>
  </div>
  <div class="ctl" id="ctl"></div>
</section>

<section class="panel">
  <h2>图 1 · 累计甘蔗压榨量</h2>
  <p class="desc">单位 Mt（百万吨）。横轴 4月–9月、10月–12月为月末累计，中间单列一个 <b>10/15 半月进度点</b>：14/15 及 18/19–26/27 共 10 季在该点有值（26/27 为白点，其余季连线穿过，悬停可读同日期数值）；15/16–17/18 三季为月刊、无 10/15 期次，该点为 null 并直接连过 9月→10月。</p>
  <div id="chartCrush" class="chart"></div>
</section>

<section class="panel">
  <h2>图 2 · 累计白糖产量</h2>
  <p class="desc">单位万吨。与图 1 同横轴、同榨季筛选，可逐月对照「同样的甘蔗产出多少糖」。</p>
  <div id="chartSugar" class="chart"></div>
</section>

<section class="panel">
  <h2>9 月末累计值总表</h2>
  <p class="desc">同比为对上一年榨季同月末（即同为 9/30 累计）。出糖强度 = 累计产糖 ÷ 累计压榨。最新 10/15 半月进度见上方 KPI（26/27：509.7 Mt / 3,080.3 万吨 / 60.4 kg/t）。</p>
  <div class="table-scroll">
    <table>
      <thead><tr>
        <th>榨季</th><th class="num">累计压榨 Mt</th><th class="num">同比</th>
        <th class="num">累计产糖 万吨</th><th class="num">同比</th>
        <th class="num">出糖强度 kg/t</th><th class="num">同比</th>
      </tr></thead>
      <tbody>
__TABLE__
      </tbody>
    </table>
  </div>
</section>

<div class="note">
  <b>口径说明。</b>① 榨季 = 4/1–次年 3/31；「9 月」指 4/1–9/30 累计，非单月。② 累计值取 MAPA 报表「Período final ≤ 月末」的最后一期：<b>2014/15 与 2018/19 起为半月刊</b>（每月 15 日与月末各一期），<b>2015/16–2017/18 为月刊</b>（每季 17–18 期，只有月末版），故部分月末取数为相邻期次近似（gap ≤ 15 天）。③ 产糖为实物糖吨（as produced），未折白糖当量；与 UNICA、Secex 同口径可直接比较，对 ISO 白砂糖当量需再 ÷1.07。④ 26/27 累计制糖比 46.15% 为截至 8 月底的机构转引值（UNICA 8/6 起停发双周报，6/8/9 月官方 mix 缺失），仅供参考；出糖强度与压榨量均为 MAPA 官方值。⑤ MAPA 会对历史期初值做小幅修订，个别期次累计值可能微降 0.1–0.5%。<b>⑥ 图上的 10/15 点是半月进度点</b>（4/1–10/15 累计），<b>14/15 及 18/19 起共 10 个榨季都有该期次</b>，可直接同日期横比；15/16–17/18 三季为月刊、只有月末版，该点为空是<b>原始数据不存在</b>，不是抓取遗漏。该半月点不写入月度锚点文件（保持月末语义），同比一律以同为 10/15 的期次计算（如 25/26 压榨 524.98 Mt、糖 3,605.1 万吨；14/15 压榨 480.9 Mt、糖 2,719.7 万吨）。
  <br><b>与 UNICA 的偏差。</b>季末中南部糖产量：15/16 MAPA 3085 万吨对 UNICA 3122（−1.2%）、18/19 2651 对 2650、23/24 4245 对 4243。除 17/18 差 2.0% 外，MAPA 是 UNICA 的低偏差替代。
</div>

<div class="foot">报告 116 · 生成于 __GEN__ · 数据文件 brazil_ytd_apr_dec_{crush,}wide_2015_2026.csv</div>
</main>

<script>
const RAW = __DATA__;
const MONTHS = __MONTHS__;
const C = {blue:"#0072B2",orange:"#E69F00",sky:"#56B4E9",purple:"#CC79A7",ok:"#009E73",verm:"#D55E00",yellow:"#F0E442",white:"#FFFFFF"};
/* 颜色 + 线型双线索：前 6 季实线，中间 6 季虚线；当前季白色加粗（色弱安全） */
const STYLE = [
  {c:C.blue,   t:"solid"}, {c:C.orange, t:"solid"}, {c:C.sky,    t:"solid"},
  {c:C.purple, t:"solid"}, {c:C.ok,     t:"solid"}, {c:C.verm,   t:"solid"},
  {c:C.yellow, t:"dashed"},{c:C.blue,   t:"dashed"},{c:C.orange, t:"dashed"},
  {c:C.sky,    t:"dashed"},{c:C.purple, t:"dashed"},{c:C.verm,   t:"dashed"},
  {c:C.white,  t:"solid", w:3.2}
];
const PREV = ["2026/2027","2025/2026","2024/2025","2023/2024","2022/2023","2021/2022"];
const EARLY = ["2014/2015","2015/2016","2016/2017","2017/2018","2018/2019","2019/2020"];
const lab = s => { const p = s.split("/"); return p[0].slice(2) + "/" + p[1].slice(2); };
let visible = new Set(PREV);

const AXIS = {
  axisLine:{lineStyle:{color:"#3a4654"}},
  axisTick:{show:false},
  axisLabel:{color:"#8b98a5",fontSize:12},
  splitLine:{lineStyle:{color:"#1f2630"}}
};
const TIP = {
  trigger:"axis", axisPointer:{type:"line", lineStyle:{color:"#3a4654"}},
  backgroundColor:"#12171e", borderColor:"#2d333b",
  textStyle:{color:"#e6edf3",fontSize:12}, padding:[8,12], confine:true
};

function seriesFor(key, unit){
  const out = [];
  RAW.forEach((d, i) => {
    if (!visible.has(d.season)) return;
    const st = STYLE[i], isCur = d.season === "2026/2027";
    out.push({
      name: lab(d.season), type:"line", data:d[key], smooth:false,
      symbol: isCur ? "circle" : "none", symbolSize: isCur ? 6 : 4,
      connectNulls:true, z: isCur ? 10 : 2,
      lineStyle:{color:st.c, width: st.w || 2, type: st.t},
      itemStyle:{color:st.c},
      emphasis:{focus:"series", lineStyle:{width:4}}
    });
  });
  return out;
}
function option(key, unit, ymax){
  const ss = seriesFor(key, unit);
  return {
    tooltip: Object.assign({}, TIP, { valueFormatter: v => v == null ? "—" : v.toLocaleString("en-US",{maximumFractionDigits:1}) + " " + unit }),
    legend:{show:false},
    grid:{left:64,right:26,top:24,bottom:38},
    xAxis: Object.assign({type:"category", boundaryGap:false, data:MONTHS}, AXIS),
    yAxis: Object.assign({type:"value", name:unit, min:0, max:ymax, nameTextStyle:{color:"#8b98a5",fontSize:12,padding:[0,0,0,-30]}}, AXIS),
    series: ss,
    graphic: ss.length ? [] : [{type:"text", left:"center", top:"middle",
      style:{text:"未选择任何榨季 —— 点击上方标签选择", fill:"#6b7484", fontSize:13}}]
  };
}

const chCrush = echarts.init(document.getElementById("chartCrush"));
const chSugar = echarts.init(document.getElementById("chartSugar"));
const OPT = {
  crush: () => option("crush", "Mt", 700),
  sugar: () => option("sugar", "万吨", 4400)
};
function draw(){
  chCrush.setOption(OPT.crush(), true);
  chSugar.setOption(OPT.sugar(), true);
}

const ctl = document.getElementById("ctl");
RAW.forEach((d, i) => {
  const b = document.createElement("span");
  const st = STYLE[i];
  b.className = "chip" + (visible.has(d.season) ? " on" : "") + (d.season === "2026/2027" ? " cur" : "");
  b.dataset.season = d.season;
  b.innerHTML = '<i class="sw" style="border-top-color:' + st.c + ';border-top-style:' +
                (st.t === "dashed" ? "dashed" : "solid") + '"></i>' + lab(d.season);
  b.addEventListener("click", () => {
    visible.has(d.season) ? visible.delete(d.season) : visible.add(d.season);
    b.classList.toggle("on", visible.has(d.season));
    draw();
  });
  ctl.appendChild(b);
});
document.querySelectorAll("[data-preset]").forEach(btn => {
  btn.addEventListener("click", () => {
    const p = btn.dataset.preset;
    const all = RAW.map(d => d.season);
    visible = new Set(p === "all" ? all : p === "recent" ? PREV : p === "early" ? EARLY
              : p === "cur" ? ["2026/2027","2025/2026"] : []);
    document.querySelectorAll(".chip").forEach(c => c.classList.toggle("on", visible.has(c.dataset.season)));
    draw();
  });
});
draw();
window.addEventListener("resize", () => { chCrush.resize(); chSugar.resize(); });
</script>
</body>
</html>
"""


def main():
    rows = build_data()
    data_js = json.dumps(
        [dict(season=r["season"], crush=r["crush"], sugar=r["sugar"]) for r in rows],
        ensure_ascii=False, separators=(",", ":"))
    html = (TPL
            .replace("__TABLE__", table_html(rows))
            .replace("__DATA__", data_js)
            .replace("__MONTHS__", json.dumps(MONTHS, ensure_ascii=False))
            .replace("__GEN__", datetime.now().strftime("%Y-%m-%d %H:%M")))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(html)
    print(f"written {OUT}  ({len(html):,} chars)")
    print(f"seasons={len(rows)}  26/27 crush@9={rows[-1]['crush'][5]}  sugar@9={rows[-1]['sugar'][5]}"
          f"  |  crush@10/15={rows[-1]['crush'][OCT_IDX]}  sugar@10/15={rows[-1]['sugar'][OCT_IDX]}"
          f"  kg@10/15={rows[-1]['kg'][OCT_IDX]}")


if __name__ == "__main__":
    main()

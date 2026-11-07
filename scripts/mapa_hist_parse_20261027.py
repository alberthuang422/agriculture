#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
解析 MAPA「Acompanhamento da Produção Sucroalcooleira」历史榨季报表（xls + pdf），
输出长表：每份报表 × 每个区域一行（累计值，自榨季起始日累计）。

输入：data/fundamentals/sugar/mapa_raw/hist/<子目录>/*.xls|*.pdf
输出：
  data/fundamentals/sugar/mapa/mapa_hist_cumulative_long.csv
  字段：season, period_end, region, cane_t, sugar_t, ethanol_m3, src_file, src_type

区域口径：
  NE = Nordeste（东北，含 AL/BA/CE/PE/PB/RN/SE 等，10–4 月榨季）
  N  = Norte（北，Amazonas/Pará 等，5–4 月榨季）
  CS = Centro-Sul（中南部，4–3 月榨季，主产区）
  BR = TOTAL BRASIL（全巴西）

用法：python scripts/mapa_hist_parse_20261027.py
"""
from __future__ import annotations

import glob
import os
import re
from datetime import date

import xlrd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa_raw", "hist")
OUT_DIR = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa")
OUT = os.path.join(OUT_DIR, "mapa_hist_cumulative_long.csv")

REGION_MAP = {
    "centro-sul": "CS",
    "nordeste": "NE",
    "norte": "N",
    "centro oeste": "CO",
    "sudeste": "SE",
}

RE_REGIÃO = re.compile(r"Regi[ãa]o:\s*([A-Za-zÀ-ÿ\- ]+?)\s*(?:\||Per[íi]odo|$)", re.I)
RE_PERIODO = re.compile(r"Per[íi]odo\s+final:\s*(\d{2}/\d{2}/\d{4})", re.I)
RE_SAFRA = re.compile(r"Safra:\s*(\d{4})\s*/\s*(\d{4})")


def _norm_date(tok: str) -> str | None:
    """dd/mm/yyyy -> yyyy-mm-dd"""
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})$", tok.strip())
    if not m:
        return None
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"


def _num(tok) -> float:
    if tok is None:
        return 0.0
    s = str(tok).strip().replace(".", "").replace(",", ".") if isinstance(tok, str) else str(tok)
    try:
        return float(s)
    except ValueError:
        try:
            return float(tok)
        except (TypeError, ValueError):
            return 0.0


def _region_of(txt: str):
    m = RE_REGIÃO.search(txt)
    if not m:
        return None
    key = re.sub(r"\s+", " ", m.group(1)).strip().lower()
    return REGION_MAP.get(key), key


def _finish(txt: str, fname: str, rows: list, cur: dict | None):
    """把 cur 段落的 Tot. 写入 rows。"""
    pass  # 逻辑内联在 parse_* 中，此处保留占位


def parse_xls(path: str) -> list[dict]:
    wb = xlrd.open_workbook(path)
    sh = wb.sheet_by_index(0)
    season = None
    cur_region = None
    cur_end = None
    last_end = None
    recs = []
    for r in range(sh.nrows):
        vals = [sh.cell_value(r, c) for c in range(sh.ncols)]
        joined = " | ".join(str(v) for v in vals if str(v).strip())

        m = RE_SAFRA.search(joined)
        if m and season is None:
            season = f"{m.group(1)}/{m.group(2)}"
        p = RE_PERIODO.search(joined)
        if p:
            dd, mm, yy = p.group(1).split("/")
            cur_end = f"{yy}-{mm}-{dd}"
            last_end = cur_end
        rg = _region_of(joined)
        if rg and rg[0]:
            cur_region = rg[0]
            continue

        label = str(vals[0]).strip()
        if label.upper().startswith("TOTAL BRASIL"):
            # 下一篇是 Tot. 行，BR 期间末 = 紧邻的 Período final（若同段未给则沿用）
            if r + 1 < sh.nrows:
                nxt = [sh.cell_value(r + 1, c) for c in range(sh.ncols)]
                recs.append(dict(season=season, period_end=cur_end or last_end, region="BR",
                                 cane_t=_num(nxt[1]), sugar_t=_num(nxt[2]),
                                 ethanol_m3=_num(nxt[5]), src_file=os.path.basename(path),
                                 src_type="xls"))
            cur_region = None
            continue
        if label in ("Tot.", "Total") and cur_region:
            recs.append(dict(season=season, period_end=cur_end or last_end, region=cur_region,
                             cane_t=_num(vals[1]), sugar_t=_num(vals[2]),
                             ethanol_m3=_num(vals[5]), src_file=os.path.basename(path),
                             src_type="xls"))
            cur_region = None
    return recs


def _pdf_text(path: str) -> str:
    import pdfplumber
    parts = []
    with pdfplumber.open(path) as pdf:
        for pg in pdf.pages:
            parts.append(pg.extract_text() or "")
    return "\n".join(parts)


NUM_RE = re.compile(r"^-?\d{1,3}(?:\.\d{3})+(?:,\d+)?$|^-?\d+(?:,\d+)?$")


def parse_pdf(path: str) -> list[dict]:
    txt = _pdf_text(path)
    lines = [l.strip() for l in txt.split("\n") if l.strip()]
    flat = "\n".join(lines)
    m = RE_SAFRA.search(flat)
    season = f"{m.group(1)}/{m.group(2)}" if m else None

    recs = []
    cur_region = None
    cur_end = None
    last_end = None
    for i, line in enumerate(lines):
        p = RE_PERIODO.search(line)
        if p:
            cur_end = _norm_date(p.group(1)) or cur_end
            last_end = cur_end
        rg = _region_of(line)
        if rg and rg[0]:
            cur_region = rg[0]
            continue
        if line.upper().startswith("TOTAL BRASIL"):
            # BR 的 Tot. 行可能被页脚（页码/时间戳）隔开，向后最多找 20 行
            for j in range(i + 1, min(i + 20, len(lines))):
                toks = lines[j].split()
                if not toks:
                    continue
                if lines[j].startswith("Safra:"):
                    break
                if toks[0].lower().startswith("tot"):
                    nums = [t for t in toks[1:] if NUM_RE.match(t)]
                    if len(nums) >= 2:
                        recs.append(dict(season=season, period_end=cur_end or last_end,
                                         region="BR", cane_t=_num(nums[0]), sugar_t=_num(nums[1]),
                                         ethanol_m3=_num(nums[5]) if len(nums) > 5 else 0.0,
                                         src_file=os.path.basename(path), src_type="pdf"))
                    break
            cur_region = None
            continue
        toks = line.split()
        if toks and toks[0].lower() in ("tot.", "tot", "total") and cur_region:
            nums = [t for t in toks[1:] if NUM_RE.match(t)]
            if len(nums) >= 2:
                recs.append(dict(season=season, period_end=cur_end or last_end,
                                 region=cur_region, cane_t=_num(nums[0]), sugar_t=_num(nums[1]),
                                 ethanol_m3=_num(nums[5]) if len(nums) > 5 else 0.0,
                                 src_file=os.path.basename(path), src_type="pdf"))
            cur_region = None
    return recs


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    files = sorted(glob.glob(os.path.join(RAW, "**", "*.xls"), recursive=True)) + \
            sorted(glob.glob(os.path.join(RAW, "**", "*.xlsx"), recursive=True))
    pdfs = sorted(glob.glob(os.path.join(RAW, "**", "*.pdf"), recursive=True)) + \
           sorted(glob.glob(os.path.join(RAW, "**", "*.PDF"), recursive=True))

    rows = []
    bad = []
    for p in files:
        try:
            rows.extend(parse_xls(p))
        except Exception as exc:  # noqa: BLE001
            bad.append((os.path.basename(p), str(exc)[:60]))
    for p in pdfs:
        try:
            rows.extend(parse_pdf(p))
        except Exception as exc:  # noqa: BLE001
            bad.append((os.path.basename(p), str(exc)[:60]))

    rows = [r for r in rows if r.get("period_end") and r.get("season")]

    # ── 步骤 1：去重 (season, period_end, region)；冲突时优先 xls，其次取较大的累计糖量 ──
    best: dict[tuple, dict] = {}
    conflicts = 0
    for r in rows:
        k = (r["season"], r["period_end"], r["region"])
        cur = best.get(k)
        if cur is None:
            best[k] = r
            continue
        if abs(cur["sugar_t"] - r["sugar_t"]) > 1:
            conflicts += 1
        if r["src_type"] == "xls" and cur["src_type"] != "xls":
            best[k] = r
        elif r["src_type"] == cur["src_type"] and r["sugar_t"] > cur["sugar_t"]:
            best[k] = r
    rows = list(best.values())
    print(f"step1 dedup: {len(rows)} unique rows, conflicts={conflicts}")

    # ── 步骤 2：按期次重组，做一致性重建 ──
    by_period: dict[tuple, dict] = {}
    for r in rows:
        by_period.setdefault((r["season"], r["period_end"]), {})[r["region"]] = r

    # ②-a：MAPA 个别期次 CS 段糖量留空（如 2024-12-31），用 BR − NE − N 反推
    derived_cs = 0
    for key, d in by_period.items():
        cs = d.get("CS")
        if not cs or cs["sugar_t"] > 0 or cs["cane_t"] <= 0:
            continue
        need = [d.get(x) for x in ("BR", "NE", "N")]
        if all(x is not None and x["sugar_t"] > 0 for x in need):
            rebuilt = need[0]["sugar_t"] - need[1]["sugar_t"] - need[2]["sugar_t"]
            if rebuilt > 0:
                cs["sugar_t"] = rebuilt
                cs["derived"] = 1
                derived_cs += 1

    # ②-b：BR 与 CS+NE+N 加总做交叉校验。偏差 >2% 视为解析错配（2015/16–2017/18 的 PDF
    # 报表「TOTAL BRASIL」Tot. 行跨页错位），改用加总重建。
    # 已验证：2015-04-30 官方 BR 41,780,203 = CS 41,245,477 + NE 108,583 + N 426,143。
    fixed_br = 0
    for key, d in by_period.items():
        cs, ne, n, br = d.get("CS"), d.get("NE"), d.get("N"), d.get("BR")
        if not cs:
            continue
        s_ne = ne["sugar_t"] if ne else 0.0
        s_n = n["sugar_t"] if n else 0.0
        sum3 = cs["sugar_t"] + s_ne + s_n
        bad_br = br is None or br["sugar_t"] < cs["sugar_t"] - 1
        if br is not None and not bad_br and sum3 > 0:
            if abs(br["sugar_t"] - sum3) / sum3 > 0.02:
                bad_br = True
        if bad_br and sum3 > 0:
            d["BR"] = dict(season=cs["season"], period_end=cs["period_end"], region="BR",
                           cane_t=cs["cane_t"] + (ne["cane_t"] if ne else 0) + (n["cane_t"] if n else 0),
                           sugar_t=sum3,
                           ethanol_m3=cs["ethanol_m3"] + (ne["ethanol_m3"] if ne else 0) + (n["ethanol_m3"] if n else 0),
                           src_file=cs["src_file"], src_type=cs["src_type"], derived=1)
            fixed_br += 1
    print(f"step2 rebuilt CS cells={derived_cs}  BR rows={fixed_br}")

    rows = sorted((r for d in by_period.values() for r in d.values()),
                  key=lambda x: (x["season"], x["region"], x["period_end"]))
    with open(OUT, "w", encoding="utf-8-sig", newline="") as fh:
        fh.write("season,period_end,region,cane_t,sugar_t,ethanol_m3,src_file,src_type,derived\n")
        for r in rows:
            fh.write(f"{r['season']},{r['period_end']},{r['region']},{r['cane_t']:.0f},"
                     f"{r['sugar_t']:.0f},{r['ethanol_m3']:.0f},{r['src_file']},{r['src_type']},"
                     f"{r.get('derived', 0)}\n")
    print(f"written {OUT} rows={len(rows)} files_xls={len(files)} files_pdf={len(pdfs)} bad={len(bad)}")
    for b in bad[:15]:
        print("  [bad]", b)

    # 覆盖率诊断：每季 CS 的不同 period_end 数
    from collections import defaultdict
    cov = defaultdict(set)
    for r in rows:
        if r["region"] == "CS":
            cov[r["season"]].add(r["period_end"])
    for s in sorted(cov):
        print(f"  {s} CS 期数={len(cov[s])}  {min(cov[s])} .. {max(cov[s])}")


if __name__ == "__main__":
    main()

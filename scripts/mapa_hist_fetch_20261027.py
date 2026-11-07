#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
抓取 MAPA「Acompanhamento da Produção Sucroalcooleira」历史榨季报表文件。

来源（Tier 1 官方一手，公开无需登录）：
  https://www.gov.br/agricultura/pt-br/assuntos/sustentabilidade/agroenergia/
      acompanhamento-da-producao-sucroalcooleira/<YYYY-YYYY>[后缀]/

策略：
  - .xls 全量下载（体积小，约 25KB/份）
  - .pdf 只下载「日=01」的期次（2015/16–2017/18 榨季仅有 PDF），体积大

输出：data/fundamentals/sugar/mapa_raw/hist/<子目录>/<原文件名>
清单：data/fundamentals/sugar/mapa_raw/hist/_download_manifest.csv

用法：python scripts/mapa_hist_fetch_20261027.py [--pdf-all]
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import ssl
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "fundamentals", "sugar", "mapa_raw", "hist")

BASE = ("https://www.gov.br/agricultura/pt-br/assuntos/sustentabilidade/"
        "agroenergia/acompanhamento-da-producao-sucroalcooleira")

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

SEASON_PAGES = [f"{y}-{y+1}" for y in range(2015, 2027)]


def list_links(season: str) -> list[str]:
    url = f"{BASE}/{season}"
    req = urllib.request.Request(url, headers=UA)
    html = urllib.request.urlopen(req, timeout=90, context=CTX).read().decode("utf-8", "ignore")
    links = set(re.findall(r'href="([^"]+\.(?:xls|pdf|PDF)[^"]*)"', html))
    return sorted(l for l in links if "acompanhamento-da-producao-sucroalcooleira" in l)


def parse_day(fname: str):
    """从文件名提取 (yyyy, mm, dd)。支持 DDMMYYYY / DDMMYY / DD-MM-YYYY。"""
    stem = os.path.splitext(fname)[0]
    # DD-MM-YYYY
    m = re.search(r"(\d{2})-(\d{2})-(\d{4})", stem)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= d <= 31 and 1 <= mo <= 12 and 2000 <= y <= 2035:
            return y, mo, d
    # 8-digit DDMMYYYY
    for m in re.finditer(r"(\d{8})", stem):
        s = m.group(1)
        d, mo, y = int(s[0:2]), int(s[2:4]), int(s[4:8])
        if 1 <= d <= 31 and 1 <= mo <= 12 and 2000 <= y <= 2035:
            return y, mo, d
    # 6-digit DDMMYY
    for m in re.finditer(r"(\d{6})", stem):
        s = m.group(1)
        d, mo, y = int(s[0:2]), int(s[2:4]), 2000 + int(s[4:6])
        if 1 <= d <= 31 and 1 <= mo <= 12 and 2000 <= y <= 2035:
            return y, mo, d
    return None


def dl(url: str, dest: str) -> tuple[str, str, int]:
    if os.path.exists(dest) and os.path.getsize(dest) > 2000:
        return url, "cached", os.path.getsize(dest)
    req = urllib.request.Request(url, headers=UA)
    data = urllib.request.urlopen(req, timeout=120, context=CTX).read()
    with open(dest, "wb") as fh:
        fh.write(data)
    return url, "ok", len(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-all", action="store_true", help="下载全部 PDF（默认只下 1 日）")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    jobs = []
    for season in SEASON_PAGES:
        try:
            links = list_links(season)
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] {season}: {exc}", file=sys.stderr)
            continue
        print(f"{season}: {len(links)} links")
        for u in links:
            path = urlparse(u).path
            fname = unquote(os.path.basename(path))
            sub = unquote(path.split("/acompanhamento-da-producao-sucroalcooleira/")[-1].split("/")[0])
            ext = os.path.splitext(fname)[1].lower()
            d = parse_day(fname)
            if ext == ".xls":
                pass
            elif ext == ".pdf":
                if not args.pdf_all and (d is None or d[2] != 1):
                    continue
            else:
                continue
            dest = os.path.join(OUT, sub, fname)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            jobs.append((u, dest))

    print(f"to download: {len(jobs)}")
    man = os.path.join(OUT, "_download_manifest.csv")
    done = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(dl, u, d): (u, d) for u, d in jobs}
        for i, f in enumerate(as_completed(futs), 1):
            u, d = futs[f]
            try:
                _, st, n = f.result()
                done.append((os.path.relpath(d, OUT).replace("\\", "/"), st, n, u))
            except Exception as exc:  # noqa: BLE001
                done.append((os.path.relpath(d, OUT).replace("\\", "/"), "FAIL", 0, f"{u} :: {exc}"))
            if i % 40 == 0:
                print(f"  {i}/{len(jobs)}")

    with open(man, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "status", "bytes", "url"])
        for r in sorted(done):
            w.writerow(r)
    ok = sum(1 for r in done if r[1] in ("ok", "cached"))
    fail = sum(1 for r in done if r[1] == "FAIL")
    print(f"done ok={ok} fail={fail} manifest={man}")


if __name__ == "__main__":
    main()

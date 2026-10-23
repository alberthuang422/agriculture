# -*- coding: utf-8 -*-
"""解析 deacot2026_fresh_20261024.zip，提取 8 品种最近两周 COT 行并校验列映射。
输出: data/cftc/latest/cot_rows_20261020.json
校验: 2026-10-13 行必须与报告 100 现值一致。
"""
import io, os, zipfile, csv, json, sys

LATEST = r"C:\Users\Administrator\Desktop\农业\data\cftc\latest"
ZIP = os.path.join(LATEST, "deacot2026_fresh_20261024.zip")

CODES = {
    "080732": "sb", "033661": "ct", "001602": "zw", "002602": "zc",
    "005602": "zs", "026603": "zm", "083731": "kc", "073732": "cc",
}

def num(s):
    s = s.strip().replace(",", "")
    try:
        return int(s)
    except ValueError:
        return None

rows = {}  # code -> {date: row(list)}
z = zipfile.ZipFile(ZIP)
tn = [x for x in z.namelist() if x.lower().endswith(".txt")][0]
n_total = 0
with z.open(tn) as f:
    for r in csv.reader(io.StringIO(f.read().decode("latin-1"))):
        if len(r) < 20:
            continue
        code = r[3].strip()
        if code not in CODES:
            continue
        # 名称须为主合约，排除衍生
        nm = r[0].upper()
        if "MIDAM" in nm or "SPOT" in nm:
            continue
        yy = r[1][:2]
        d = f"{19 if yy >= '70' else 20}{yy}-{r[1][2:4]}-{r[1][4:]}"
        rows.setdefault(code, {})[d] = r
        n_total += 1

print("matched rows:", n_total)
for c, dd in sorted(rows.items()):
    print(c, CODES[c], sorted(dd)[-3:])

out = {}
for code, key in CODES.items():
    dd = rows[code]
    dates = sorted(dd)
    out[key] = {}
    for d in dates[-3:]:
        r = dd[d]
        out[key][d] = {
            "date": d,
            "oi": num(r[7]),
            "nc_l": num(r[8]), "nc_s": num(r[9]), "nc_sp": num(r[10]),
            "comm_l": num(r[11]), "comm_s": num(r[12]),
            "tot_l": num(r[13]), "tot_s": num(r[14]),
            "nr_l": num(r[15]), "nr_s": num(r[16]),
            "chg_oi": num(r[35]) if len(r) > 35 else None,
            "chg_nc_l": num(r[38]) if len(r) > 38 else None,
            "chg_nc_s": num(r[39]) if len(r) > 39 else None,
        }

with open(os.path.join(LATEST, "cot_rows_20261020.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

# ---- 校验: 10-13 行 vs 报告现值 ----
def vals9(r):
    return [r["nc_l"], r["nc_s"], r["nc_sp"], r["comm_l"], r["comm_s"],
            r["tot_l"], r["tot_s"], r["nr_l"], r["nr_s"]]

# 报告现值快照: sb/ct=10-13 行, 其余=10-06 行（上次更新时点）
expect = {
    "sb": {"at": "2026-10-13", "oi": 1179144, "vals": [418594, 191620, 202786, 453716, 740906, 1075096, 1135312, 104048, 43832]},
    "ct": {"at": "2026-10-13", "oi": 395640, "vals": [128518, 34211, 77146, 173636, 275082, 379300, 386439, 16340, 9201]},
    "zw": {"at": "2026-10-06", "oi": 497181, "vals5": [124167, 140215, 155362, 181339, 167669]},
    "zc": {"at": "2026-10-06", "oi": 1859993, "vals5": [581711, 129238, 412917, 724595, 1135547]},
    "zs": {"at": "2026-10-06", "oi": 1121298, "vals5": [360967, 87071, 222233, 487194, 737191]},
    "zm": {"at": "2026-10-06", "oi": 632133, "vals5": [253946, 31289, 127903, 202701, 447307]},
    "kc": {"at": "2026-10-06", "oi": 162806, "vals5": [46693, 30480, 36707, 71756, 89268]},
    "cc": {"at": "2026-10-06", "oi": 179765, "vals5": [31413, 42061, 38560, 99395, 89732]},
}
ok = True
for k, e in expect.items():
    cur = out[k].get(e["at"])
    if not cur:
        print("MISSING", e["at"], "for", k); ok = False; continue
    v9 = vals9(cur)
    if "vals" in e:
        if cur["oi"] != e["oi"] or v9 != e["vals"]:
            print("MISMATCH", k); print("  got ", cur["oi"], v9); ok = False
    else:
        v5 = [cur["nc_l"], cur["nc_s"], cur["nc_sp"], cur["comm_l"], cur["comm_s"]]
        if cur["oi"] != e["oi"] or v5 != e["vals5"]:
            print("MISMATCH", k); print("  got", cur["oi"], v5); ok = False

print("VALIDATION:", "PASS" if ok else "FAIL")
if not ok:
    sys.exit(1)

# ---- 计算 10-20 相对 10-13 的变化（自行差分，不信官方 Δ 列）----
print("\n===== 2026-10-20 新行（含自行差分 chg）=====")
summary = {}
for code, key in CODES.items():
    cur = out[key]["2026-10-20"]
    prev = out[key]["2026-10-13"]
    v9c, v9p = vals9(cur), vals9(prev)
    chg = [v9c[i] - v9p[i] for i in range(9)]
    cur["chg"] = chg
    cur["chg_oi_calc"] = cur["oi"] - prev["oi"]
    summary[key] = cur
    print(key, "OI", cur["oi"], f"({cur['chg_oi_calc']:+d})", "nc_l", cur["nc_l"],
          f"({chg[0]:+d})", "nc_s", cur["nc_s"], f"({chg[1]:+d})",
          "nc_net", cur["nc_l"] - cur["nc_s"])

with open(os.path.join(LATEST, "cot_rows_20261020.json"), "w", encoding="utf-8") as f:
    json.dump({"rows": out, "new": summary}, f, ensure_ascii=False, indent=1)

# -*- coding: utf-8 -*-
"""构建 ICE 11 号原糖(080732) 商业持仓全样本序列 1986-2026（Futures Only, Legacy）
源: data/cftc/latest/deacot*.zip  列: r[7]=OI r[8]=nc_l r[9]=nc_s r[10]=nc_sp
    r[11]=comm_l r[12]=comm_s r[13]=tot_l r[14]=tot_s r[15]=nr_l r[16]=nr_s
输出: data/fundamentals/sugar/sugar_commercial_cot_1986_2026.csv
"""
import io, os, zipfile, csv, json, re

base = r"C:\Users\Administrator\Desktop\农业\data\cftc\latest"
out_p = r"C:\Users\Administrator\Desktop\农业\data\fundamentals\sugar\sugar_commercial_cot_1986_2026.csv"

zips = sorted([f for f in os.listdir(base) if re.match(r"deacot.*\.zip$", f)])
print("zips:", len(zips), zips[:3], "...", zips[-3:])

CODE = "080732"
rows = {}   # date -> tuple
src = {}

def num(s):
    s = s.strip().replace(",", "")
    try:
        return int(s)
    except ValueError:
        return None

for zf in zips:
    z = zipfile.ZipFile(os.path.join(base, zf))
    tns = [x for x in z.namelist() if x.lower().endswith(".txt")]
    if not tns:
        continue
    with z.open(tns[0]) as f:
        for r in csv.reader(io.StringIO(f.read().decode("latin-1"))):
            if len(r) < 17:
                continue
            if r[3].strip() != CODE:
                continue
            nm = r[0].upper()
            if "MIDAM" in nm or "SPOT" in nm:
                continue
            yy = r[1][:2]
            try:
                d = f"{19 if yy >= '70' else 20}{yy}-{r[1][2:4]}-{r[1][4:]}"
            except Exception:
                continue
            rec = (num(r[7]), num(r[8]), num(r[9]), num(r[10]),
                   num(r[11]), num(r[12]), num(r[13]), num(r[14]),
                   num(r[15]), num(r[16]))
            if rec[0] is None:
                continue
            # 后处理的 zip 更"新"，直接覆盖
            if d not in rows or zf >= src.get(d, ""):
                rows[d] = rec
                src[d] = zf

dates = sorted(rows)
print("rows:", len(dates), dates[0], "->", dates[-1])

os.makedirs(os.path.dirname(out_p), exist_ok=True)
with open(out_p, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["date", "oi", "nc_l", "nc_s", "nc_sp", "c_l", "c_s",
                "tot_l", "tot_s", "nr_l", "nr_s", "c_net", "nc_net", "nr_net"])
    bad_ident = 0
    for d in dates:
        oi, ncl, ncs, ncsp, cl, cs, tl, ts, nrl, nrs = rows[d]
        c_net = cl - cs
        nc_net = ncl - ncs
        nr_net = nrl - nrs
        # 恒等式: 商业净 + 非商业净 + 非报告净 = 0
        if abs(c_net + nc_net + nr_net) > max(200, 0.002 * oi):
            bad_ident += 1
        w.writerow([d, oi, ncl, ncs, ncsp, cl, cs, tl, ts, nrl, nrs, c_net, nc_net, nr_net])
    print("identity violations:", bad_ident)
print("wrote", out_p)

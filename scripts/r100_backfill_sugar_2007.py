# -*- coding: utf-8 -*-
"""回补 cftc持仓.html 白糖 DATA_SUGAR 历史至 2007-01-02（仅历史，不加新周）。
持仓: data/cftc/results_cot/agri_cot_futonly_1986_2026.csv (futures-only, 市场名'糖 11号 (ICE)')
价格: data/price/sugar/sb_yahoo_daily_20261122.csv (COT 周二当日收盘, 与旧源中位差=0)
不动: 其他 7 个 DATA_*、COT_SNAP、surge 数组（本身覆盖 1986 起）
"""
import io, json, csv, sys, shutil, datetime

SRC = 'reports/100_CFTC/cftc持仓.html'
MASTER = 'data/cftc/results_cot/agri_cot_futonly_1986_2026.csv'
YAHOO = 'data/price/sugar/sb_yahoo_daily_20261122.csv'
START = '2007-01-02'

s = io.open(SRC, encoding='utf-8').read()
j = s.index('var DATA_SUGAR =')
k = s.index(']};', j)
seg = s[j:k + 2]
cur = json.loads(seg[seg.index('=') + 1:].strip().rstrip(';'))['series']
first = cur[0]['date']
print('existing: n=%d %s ~ %s' % (len(cur), first, cur[-1]['date']))

# master COT rows in window
cot = {}
for r in csv.DictReader(io.open(MASTER, encoding='utf-8-sig')):
    if r['market'] == '糖 11号 (ICE)' and START <= r['date'] < first:
        cot[r['date']] = r
print('master rows to prepend: %d (%s ~ %s)' % (len(cot), min(cot), max(cot)))

# yahoo price
px = {r['date']: float(r['close']) for r in csv.DictReader(io.open(YAHOO, encoding='utf-8-sig'))}

new_rows = []
null_px = 0
for d in sorted(cot):
    r = cot[d]
    c = px.get(d)
    if c is None:
        null_px += 1
    new_rows.append({
        'date': d,
        'close': c,
        'nc_net': int(round(float(r['nc_net']))),
        'nc_l': int(round(float(r['nc_l']))),
        'nc_s': int(round(float(r['nc_s']))),
        'oi': int(round(float(r['oi']))),
    })
print('null close in backfill: %d' % null_px)

# junction continuity check
prev_by = cot.get(first)
y_junc = px.get(first)
print('junction %s: existing close=%s  yahoo=%s' % (first, cur[0]['close'], y_junc))

series = new_rows + cur
new_var = 'var DATA_SUGAR = ' + json.dumps({'series': series}, ensure_ascii=False,
                                           separators=(', ', ': ')) + ';'
s2 = s[:j] + new_var + s[k + 2:]

# --- meta string update (sugar tab only) ---
old_meta = "meta: '数据窗口 2011-12 ~ 2026-10 · 775 个 CFTC 报告周 · 单位：价格=美分/磅，持仓=手'"
new_meta = ("meta: '数据窗口 2007-01 ~ 2026-10 · %d 个 CFTC 报告周 · 单位：价格=美分/磅，持仓=手"
            "（2007-2011 价格源: Yahoo SB=F 连续合约）'" % len(series))
assert old_meta in s2, 'sugar meta string not found'
s2 = s2.replace(old_meta, new_meta, 1)

# --- TABS comment update ---
old_c = '// 非商业多头单周增仓>=3万手事件（1986-2026，期货Only；2007-10-16 在数据窗口前未标）'
new_c = '// 非商业多头单周增仓>=3万手事件（1986-2026，期货Only）'
if old_c in s2:
    s2 = s2.replace(old_c, new_c, 1)
    print('TABS comment updated')

# --- sanity: other DATA vars untouched ---
for var in ['DATA_COTTON', 'DATA_ZW', 'DATA_ZC', 'DATA_ZS', 'DATA_ZM', 'DATA_KC', 'DATA_CC']:
    assert ('var %s =' % var) in s2
a1 = s.index('var DATA_COTTON ='); b1 = s.index(']};', a1) + 2
a2 = s2.index('var DATA_COTTON ='); b2 = s2.index(']};', a2) + 2
assert s[a1:b1] == s2[a2:b2], 'DATA_COTTON changed!'
print('other series untouched OK')

# --- verify new var parses & counts ---
jj = s2.index('var DATA_SUGAR =')
kk = s2.index(']};', jj)
chk = json.loads(s2[jj:kk + 2][s2[jj:kk + 2].index('=') + 1:].strip().rstrip(';'))['series']
assert len(chk) == len(series) and chk[0]['date'] == min(cot)
nn = sum(1 for r in chk if r['close'] is None)
print('new series: n=%d %s ~ %s null_close=%d' % (len(chk), chk[0]['date'], chk[-1]['date'], nn))
print('first 3:', [(r['date'], r['close'], r['nc_net']) for r in chk[:3]])
print('junction 3:', [(r['date'], r['close'], r['nc_net']) for r in chk[259:262]])

io.open(SRC, 'w', encoding='utf-8', newline='\n').write(s2)
print('written', SRC, 'len', len(s2))

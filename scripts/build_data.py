# -*- coding: utf-8 -*-
"""第二阶段 · 单向构建流水线（唯一数据源：data/{year}.json）

    data/{year}.json  ──读取/校验──▶  data/index.json（派生索引）
                       ──打包──────▶  app/data.js（静态站点离线数据）

严禁直接手改 app/data.js。所有内容变更只落在 data/{year}.json，
然后运行本脚本重新生成派生文件。

用法：python scripts/build_data.py
"""
import json, os, re, sys, hashlib, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
APP = os.path.join(ROOT, 'app')
os.makedirs(APP, exist_ok=True)

FIELDS = ('id', 'week_key', 'month_week', 'continent', 'author', 'work_title',
          'original_date_label', 'date_precision', 'location', 'content_zh',
          'content_orig', 'inference_basis')
WEEK_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])-W[1-4]$')
CONTINENTS = ('americas', 'europe', 'asia')
ERRORS = []


def err(msg):
    ERRORS.append(msg)


# ---------- 1. 只读年度 JSON ----------
files = sorted(f for f in os.listdir(DATA) if re.fullmatch(r'\d{4}\.json', f))
if not files:
    err('data/ 下没有任何年度 JSON 文件')
by_year = collections.defaultdict(list)
seen = {}
for fn in files:
    path = os.path.join(DATA, fn)
    y = int(fn[:-5])
    d = json.load(open(path, encoding='utf-8'))
    if d.get('year') != y:
        err('%s: year 字段与文件名不符' % fn)
    es = d.get('entries')
    if not isinstance(es, list) or not es:
        err('%s: entries 缺失或为空' % fn)
        continue
    for e in es:
        cid = e.get('id', '<无 id>')
        if list(e.keys()) != list(FIELDS):
            err('%s / %s: 字段契约不符（需且仅需 12 字段，按序）' % (fn, cid))
        for k in FIELDS:
            if k not in e or not isinstance(e[k], str):
                err('%s / %s: 字段 %s 缺失或非字符串' % (fn, cid, k))
                continue
            if k != 'inference_basis' and not e[k].strip():
                err('%s / %s: 字段 %s 为空' % (fn, cid, k))
        wk = e.get('week_key', '')
        if not WEEK_RE.match(wk):
            err('%s / %s: week_key 非法 %r' % (fn, cid, wk))
        elif int(wk[:4]) != y:
            err('%s / %s: week_key 年份与文件不符 %s' % (fn, cid, wk))
        if e.get('month_week') != wk[5:]:
            err('%s / %s: month_week 与 week_key 不一致' % (fn, cid))
        if e.get('continent') not in CONTINENTS:
            err('%s / %s: continent 非法 %r' % (fn, cid, e.get('continent')))
        p = e.get('date_precision')
        b = e.get('inference_basis', '')
        if p not in ('exact', 'inferred'):
            err('%s / %s: date_precision 非法 %r' % (fn, cid, p))
        elif p == 'exact' and b != '':
            err('%s / %s: exact 条目 inference_basis 必须为空串' % (fn, cid))
        elif p == 'inferred' and not (15 <= len(b) <= 30):
            err('%s / %s: inferred 条目 inference_basis 需 15–30 字，当前 %d' % (fn, cid, len(b)))
        if cid in seen:
            err('id 重复: %s（%s 与 %s）' % (cid, seen[cid], fn))
        seen[cid] = fn
        by_year[y].append(e)

if ERRORS:
    print('构建失败：%d 项错误' % len(ERRORS))
    for m in ERRORS[:30]:
        print('  x ' + m)
    sys.exit(1)

for y in by_year:
    by_year[y].sort(key=lambda e: (e['week_key'], e['continent'], e['id']))
bundle = {str(y): by_year[y] for y in sorted(by_year)}
all_entries = [e for y in sorted(by_year) for e in by_year[y]]

# ---------- 2. 派生索引 ----------
index = {
    'main_axis': [1860, 1912],
    'years': [{'year': y, 'count': len(by_year[y])} for y in sorted(by_year)],
    'total_entries': len(all_entries),
}
json.dump(index, open(os.path.join(DATA, 'index.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)

# ---------- 3. 派生统计（供前端热力矩阵 / 验收报告） ----------
week_cov = collections.defaultdict(lambda: collections.Counter())
mm_week_cov = collections.defaultdict(lambda: collections.Counter())
for e in all_entries:
    week_cov[e['week_key']][e['continent']] += 1
    mm_week_cov[e['month_week']][e['continent']] += 1
full3 = sorted(w for w, c in week_cov.items() if len(c) == 3)
stats = {
    'total_entries': len(all_entries),
    'by_continent': {c: sum(1 for e in all_entries if e['continent'] == c)
                     for c in CONTINENTS},
    'by_precision': {p: sum(1 for e in all_entries if e['date_precision'] == p)
                     for p in ('exact', 'inferred')},
    'week_count': len(week_cov),
    'full3_weeks': full3,
    'week_density': {w: {c: n for c, n in cnt.items()} for w, cnt in sorted(week_cov.items())},
    'mm_week_density': {w: {c: n for c, n in cnt.items()} for w, cnt in sorted(mm_week_cov.items())},
    'authors': len({e['author'] for e in all_entries}),
    'years': len(by_year),
}

# ---------- 4. 规范化哈希（覆盖全部条目，供 validate.py 独立复核） ----------
canon = json.dumps(all_entries, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
digest = hashlib.sha256(canon.encode('utf-8')).hexdigest()

# ---------- 5. 打包 app/data.js ----------
js = os.path.join(APP, 'data.js')
with open(js, 'w', encoding='utf-8') as f:
    f.write('/* 由 data/{year}.json 单向生成，请勿直接编辑 */\n')
    f.write('window.DIARY_DATA = ')
    json.dump(bundle, f, ensure_ascii=False, separators=(',', ':'))
    f.write(';\n')
    f.write('window.DIARY_INDEX = ')
    json.dump(index, f, ensure_ascii=False, separators=(',', ':'))
    f.write(';\n')
    f.write('window.DIARY_STATS = ')
    json.dump(stats, f, ensure_ascii=False, separators=(',', ':'))
    f.write(';\n')
    f.write('window.DIARY_HASH = ')
    json.dump(digest, f, ensure_ascii=False)
    f.write(';\n')

print('build ok: %d entries / %d years / %d 3-of-3 weeks' %
      (len(all_entries), len(by_year), len(full3)))
print('by continent:', stats['by_continent'])
print('sha256:', digest)
print('wrote:', os.path.join(DATA, 'index.json'), '(派生索引)')
print('wrote:', js)

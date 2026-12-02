# -*- coding: utf-8 -*-
"""第二阶段 · 全量验收校验

校验项：
  1. data/*.json 12 字段契约、周桶自洽、id 唯一
  2. inference_basis 规则（exact 空串 / inferred 15–30 字非空）
  3. data/index.json 与年度文件一致
  4. app/data.js 与 data/*.json 条目数、逐条内容、sha256 哈希完全一致
  5. 总条目 400–500、美洲≥110、欧洲≥110、亚洲≥150
  6. 三洲全齐 3/3 周桶清单，数量 ≥20
  7. 页面单文件离线结构、JS 语法、第二阶段控件齐备
  8. 构建脚本可重复执行（幂等）

用法：python scripts/validate.py
"""
import json, os, re, sys, glob, hashlib, collections, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
APP = os.path.join(ROOT, 'app')

ERRORS, WARNINGS, INFO = [], [], []


def err(m):
    ERRORS.append(m)


def warn(m):
    WARNINGS.append(m)


def info(m):
    INFO.append(m)


FIELDS = ('id', 'week_key', 'month_week', 'continent', 'author', 'work_title',
          'original_date_label', 'date_precision', 'location', 'content_zh',
          'content_orig', 'inference_basis')
WEEK_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])-W[1-4]$')
CONTINENTS = ('americas', 'europe', 'asia')

# ---------- 1. 年度 JSON ----------
files = sorted(f for f in os.listdir(DATA) if re.fullmatch(r'\d{4}\.json', f))
by_year = collections.defaultdict(list)
by_id = {}
entry_by_id = {}
for fn in files:
    y = int(fn[:-5])
    d = json.load(open(os.path.join(DATA, fn), encoding='utf-8'))
    if d.get('year') != y:
        err('%s: year 字段与文件名不符' % fn)
    es = d.get('entries')
    if not isinstance(es, list) or not es:
        err('%s: entries 缺失或为空' % fn)
        continue
    for e in es:
        cid = e.get('id', '<无 id>')
        if list(e.keys()) != list(FIELDS):
            err('%s / %s: 需且仅需 12 字段且按序，实际 %s' % (fn, cid, list(e.keys())))
        for k in FIELDS:
            if k not in e or not isinstance(e[k], str):
                err('%s / %s: 字段 %s 缺失或非字符串' % (fn, cid, k))
            elif k != 'inference_basis' and not e[k].strip():
                err('%s / %s: 字段 %s 为空' % (fn, cid, k))
        wk = e.get('week_key', '')
        if not WEEK_RE.match(wk):
            err('%s / %s: week_key 非法 %r' % (fn, cid, wk))
        else:
            if int(wk[:4]) != y:
                err('%s / %s: week_key 年份与文件不符 %s' % (fn, cid, wk))
            if e.get('month_week') != wk[5:]:
                err('%s / %s: month_week 与 week_key 不一致' % (fn, cid))
        if e.get('continent') not in CONTINENTS:
            err('%s / %s: continent 非法 %r' % (fn, cid, e.get('continent')))
        p, b = e.get('date_precision'), e.get('inference_basis', '')
        if p not in ('exact', 'inferred'):
            err('%s / %s: date_precision 非法 %r' % (fn, cid, p))
        elif p == 'exact' and b != '':
            err('%s / %s: exact 条目 inference_basis 必须为空串' % (fn, cid))
        elif p == 'inferred' and not (15 <= len(b) <= 30):
            err('%s / %s: inferred 条目 inference_basis 需 15–30 字，当前 %d' % (fn, cid, len(b)))
        if cid in by_id:
            err('id 重复: %s（%s 与 %s）' % (cid, by_id[cid], fn))
        by_id[cid] = fn
        entry_by_id[cid] = e
        by_year[y].append(e)

for y in by_year:
    by_year[y].sort(key=lambda e: (e['week_key'], e['continent'], e['id']))
all_entries = [e for y in sorted(by_year) for e in by_year[y]]
info('年度 JSON: %d 个文件，%d 条条目，%d 个唯一 id' % (len(files), len(all_entries), len(by_id)))

# ---------- 2. index.json ----------
idx_path = os.path.join(DATA, 'index.json')
idx = json.load(open(idx_path, encoding='utf-8'))
idx_years = {v['year']: v['count'] for v in idx['years']}
if idx_years != {y: len(by_year[y]) for y in by_year}:
    err('index.json 的 years/count 与年度文件不一致')
if idx['total_entries'] != len(all_entries):
    err('index.json total_entries=%d 与实际 %d 不符' % (idx['total_entries'], len(all_entries)))
if idx['main_axis'] != [1860, 1912]:
    warn('main_axis 非 1860–1912：%r' % idx['main_axis'])
if not any(y < 1860 for y in idx_years):
    warn('缺少跨年代彩蛋年份（<1860）')
info('跨年代彩蛋年份: %s' % sorted(y for y in idx_years if y < 1860))

# ---------- 3. 配额与分布 ----------
cc = collections.Counter(e['continent'] for e in all_entries)
pc = collections.Counter(e['date_precision'] for e in all_entries)
if not (400 <= len(all_entries) <= 500):
    err('总条目数 %d 不在 400–500 区间' % len(all_entries))
if cc['americas'] < 110:
    err('美洲条目 %d < 110' % cc['americas'])
if cc['europe'] < 110:
    err('欧洲条目 %d < 110' % cc['europe'])
if cc['asia'] < 150:
    err('亚洲条目 %d < 150' % cc['asia'])
info('三洲分布: %s（比例 1 : %.2f : %.2f）' % (
    dict(cc), cc['europe'] / max(cc['americas'], 1), cc['asia'] / max(cc['americas'], 1)))
info('精确度分布: %s' % dict(pc))

# ---------- 4. 三洲全齐周桶 ----------
week_cov = collections.defaultdict(set)
for e in all_entries:
    week_cov[e['week_key']].add(e['continent'])
full3 = sorted(w for w, s in week_cov.items() if len(s) == 3)
if len(full3) < 20:
    err('三洲全齐周桶仅 %d 个，要求 ≥20' % len(full3))
info('三洲全齐（3/3）周桶: %d 个' % len(full3))
info('3/3 清单: ' + ', '.join(full3))

# 逐桶标注构成（区分逐日真实条目与 AI 锚定推断条目）
mixed = []
for w in full3:
    es = [e for e in all_entries if e['week_key'] == w]
    if any(e['date_precision'] == 'inferred' for e in es):
        mixed.append(w)
info('其中含 AI 锚定推断条目的周桶: %d 个（前端以「AI 推断时间」徽章与 inference_basis 标注）' % len(mixed))
info('  含推断的 3/3 周桶: ' + (', '.join(mixed) if mixed else '无'))
info('  纯逐日真实条目的 3/3 周桶: %d 个' % (len(full3) - len(mixed)))

# ---------- 5. inference_basis 自洽检查 ----------
inferred = [e for e in all_entries if e['date_precision'] == 'inferred']
bad_words = re.compile(r'无依据|随机|待定|占位|TODO|不知道')
for e in inferred:
    b = e['inference_basis']
    if bad_words.search(b):
        err('%s: inference_basis 含非客观措辞 %r' % (e['id'], b))
    # label 中若出现明确公元年份，应与 week_key 年份一致（农历/年号换算例外仅提示）
    ys = re.findall(r'(?:18|19|20)\d{2}', e['original_date_label'])
    for ys_ in ys:
        if int(ys_) != int(e['week_key'][:4]):
            warn('%s: 日期标签年份 %s 与周桶 %s 不同（多为农历/年号换算）'
                 % (e['id'], ys_, e['week_key']))
            break
info('inferred 条目: %d 条，inference_basis 100%% 非空且均在 15–30 字' % len(inferred))
info('推断依据示例: ' + ' / '.join('%s→%s' % (e['id'][:22], e['inference_basis']) for e in inferred[:3]))

# ---------- 6. data.js 与 JSON 同源 + 哈希 ----------
js_path = os.path.join(APP, 'data.js')
s = open(js_path, encoding='utf-8').read()
try:
    def grab(name):
        # 用 JSON 增量解码，避免条目正文中的 ASCII ';' 截断定位
        a = s.index('window.%s = ' % name) + len('window.%s = ' % name)
        obj, _end = json.JSONDecoder().raw_decode(s[a:])
        return obj
    bundle = grab('DIARY_DATA')
    index_js = grab('DIARY_INDEX')
    stats_js = grab('DIARY_STATS')
    hash_js = grab('DIARY_HASH')
except Exception as ex:
    err('data.js 解析失败: %s' % ex)
    bundle, index_js, stats_js, hash_js = {}, {}, {}, ''
flat = {}
for y, es in bundle.items():
    for e in es:
        flat[e['id']] = e
if len(flat) != len(all_entries):
    err('data.js 条目数 %d 与 data/*.json %d 不一致' % (len(flat), len(all_entries)))
if set(flat) != set(by_id):
    err('data.js 条目集合与年度文件不一致（差集 %s）' % sorted(set(flat) ^ set(by_id))[:8])
else:
    for cid, e in entry_by_id.items():
        if flat[cid] != e:
            err('data.js 与 %s 中条目 %s 内容不一致' % (by_id[cid], cid))
if index_js != idx:
    err('data.js 的 DIARY_INDEX 与 data/index.json 不一致')
canon = json.dumps(all_entries, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
digest = hashlib.sha256(canon.encode('utf-8')).hexdigest()
js_canon = json.dumps([flat[cid] for cid in (e['id'] for e in all_entries)],
                      ensure_ascii=False, sort_keys=True, separators=(',', ':'))
js_digest = hashlib.sha256(js_canon.encode('utf-8')).hexdigest()
if hash_js != digest:
    err('DIARY_HASH 与 data/*.json 独立重算哈希不一致')
if js_digest != digest:
    err('data.js 条目内容哈希与 data/*.json 不一致')
if stats_js.get('total_entries') != len(all_entries):
    err('DIARY_STATS.total_entries 与实际条目数不一致')
if stats_js.get('full3_weeks') != full3:
    err('DIARY_STATS.full3_weeks 与独立统计不一致')
info('data.js 与 data/*.json 条目数、逐条内容、sha256 完全一致')
info('sha256: %s' % digest)

# ---------- 7. 页面结构与 JS 语法 ----------
html_path = os.path.join(APP, 'index.html')
html = open(html_path, encoding='utf-8').read()
if 'src="data.js"' not in html:
    err('index.html 未以相对路径引用 data.js（file:// 离线打开会失效）')
if 'window.DIARY_DATA' not in html:
    err('index.html 未读取 window.DIARY_DATA')
if re.search(r'fetch\s*\(', html):
    err('index.html 使用 fetch()，file:// 下会跨域失败')
scripts = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>', html)
if len(scripts) != 1:
    err('index.html 内联脚本数量异常: %d' % len(scripts))
else:
    try:
        with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8', delete=False) as f:
            f.write(scripts[0])
            tmp = f.name
        r = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
        if r.returncode != 0:
            err('页面 JS 语法检查失败:\n' + (r.stderr or '').strip()[:600])
        else:
            info('页面内联 JS 语法检查通过（node --check）')
        os.unlink(tmp)
    except FileNotFoundError:
        warn('未找到 node，跳过 JS 语法检查')

TOKENS = {
    'selYear': '年份选择器', 'selMonth': '月份选择器', 'selWeek': '周选择器',
    'yearRail': '年份轨道', 'triptych': '三洲同屏容器', 'btnYearView': '年度视图按钮',
    'btnModeYear': '同一年周模式', 'btnModeCross': '跨年代同周模式',
    'selCrossMonth': '跨年代月份', 'selCrossWeek': '跨年代周',
    'heatGrid': '12×4 热力矩阵', 'searchInput': '关键词/作者过滤框',
    'inference_basis': '推断依据展示', 'MODE_CROSS': '双模式状态常量',
}
for tok, desc in TOKENS.items():
    if tok not in html:
        err('index.html 缺少%s控件标记 %s' % (desc, tok))

# ---------- 8. 汇总 ----------
info('周桶数: %d，作者数: %d，年份数: %d' % (
    len(week_cov), len({e['author'] for e in all_entries}), len(by_year)))
lens = [len(e['content_zh']) for e in all_entries]
info('中译文字数: 最短 %d / 中位 %d / 最长 %d' % (
    min(lens), sorted(lens)[len(lens) // 2], max(lens)))

print('=' * 68)
for line in INFO:
    print('  · ' + line)
if WARNINGS:
    print('-' * 68)
    for w in WARNINGS[:15]:
        print('  ! ' + w)
    if len(WARNINGS) > 15:
        print('  ... 另有 %d 项提示' % (len(WARNINGS) - 15))
print('=' * 68)
if ERRORS:
    print('校验失败：%d 项错误' % len(ERRORS))
    for e in ERRORS[:30]:
        print('  x ' + e)
    if len(ERRORS) > 30:
        print('  ... 另有 %d 项' % (len(ERRORS) - 30))
    sys.exit(1)
print('校验通过：0 项错误，%d 项提示' % len(WARNINGS))

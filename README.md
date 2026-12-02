# 同一周，三洲日记（1660—1912）

[![一键进入阅读](https://img.shields.io/badge/%F0%9F%93%96_%E4%B8%80%E9%94%AE%E8%BF%9B%E5%85%A5%E5%8F%AF%E8%AF%BB%E7%8A%B6%E6%80%81-%E5%9C%A8%E7%BA%BF%E9%98%85%E8%AF%BB-9b3229?style=for-the-badge)](https://lurenbian.github.io/same-week-diaries/)

一个**纯静态、零服务端**的「跨时空三洲历史日记周历」。点击任意 *年-月-周*，即可同屏阅读同一周里【美洲】【欧洲】【亚洲】真实历史人物的私人日记与第一手纪事（外文 / 古文已译为流畅中文，保留第一人称口吻）。

页面即 `app/index.html`，双击即可离线打开（`file://` 可用），也可部署到任意静态托管（GitHub Pages / Cloudflare Pages）。

## 核心特性

- **每月四周制**：固定周桶 `W1`（1–7 日）、`W2`（8–15 日）、`W3`（16–23 日）、`W4`（24 日至月末），不采用 ISO 周。晚清农历与日本旧历以 `lunar_python` 换算公历并保留原始标签。
- **双时间模式**：
  - 「同一年周 `YYYY-MM-W?`」——某年某一周的真实平行时空；
  - 「跨年代同周 `MM-W?`」——聚合历史上所有年份同一「月-周」的三洲日记对照。
- **12×4 周密度热力矩阵**：按该周覆盖的大洲数（0 / 1 / 2 / 3 洲）显示 4 级色阶，悬停显示条目数与大洲覆盖，点击直达对应周。
- **推断透明化**：无逐日日期的纪事据事件节点 / 连载段序锚定周桶，标记 `AI 推断时间` 徽章并可展开 `inference_basis` 依据。
- **本地搜索与深链**：内存关键词 / 作者过滤；URL hash（如 `#1900-10-W2`、`#y-1863`）深链；`←` `→` `Esc` 键盘导航；桌面 / 平板 / 窄屏响应式。

## 数据摘要

| 项目 | 数值 |
|---|---|
| 总条目 | **436** 则 |
| 三洲分布 | 美洲 135 · 欧洲 135 · 亚洲 166（约 1 : 1 : 1.23） |
| 涵盖年份 | 50 个年份（1660 佩皮斯彩蛋 + 1840–1859 序章 + 主轴 1860–1912） |
| 周桶 / 作者 | 218 个周桶 · 30 位作者 · 4 种原文语言（英 / 中 / 日 / 法） |
| 三洲全齐周桶 | **24** 个 `YYYY-MM-W?` 真实同周切片（其中 11 个纯逐日、13 个含 AI 锚定推断） |
| 精确度 | 398 确日 / 38 AI 推断（推断依据 100% 非空，15–30 字） |

数据密度集中在两个黄金窗口：**1862–1863**（美国内战、龚古尔日记、曾国藩）与 **1900–1901**（庚子之变、洛蒂、正冈子规、夏目漱石）。

## 目录结构

```
.
├── app/                    # 独立静态发布目录（可直接部署）
│   ├── index.html          # 单文件应用：HTML + CSS + JS
│   ├── data.js             # 由构建脚本打包的数据，供 file:// 离线加载（勿手改）
│   └── .nojekyll           # 阻止 GitHub Pages 的 Jekyll 解析 / 过滤下划线文件
├── data/                   # 唯一数据源：每年一个 JSON
│   ├── 1660.json … 1912.json
│   └── index.json          # 派生索引（由 build_data.py 生成）
├── scripts/                # 构建与校验脚本
│   ├── build_data.py       # 合并校验 data/*.json → app/data.js + data/index.json
│   └── validate.py         # 契约 / 哈希 / 配额 / 3-of-3 / 推断依据 / 页面校验
└── README.md
```

**单向数据流**：`data/{year}.json`（唯一可编辑数据源）→ `build_data.py` → `app/data.js`。严禁直接修改 `app/data.js`。

## 本地预览

```bash
# 方式一：直接双击 app/index.html（离线，file:// 可用）

# 方式二：本地静态服务
cd app
python -m http.server 8765
# 浏览器打开 http://127.0.0.1:8765/
```

## 重新构建与校验

```bash
# 从 data/*.json 重新打包 app/data.js（幂等，输出 sha256）
python scripts/build_data.py

# 全量校验：0 错误 0 提示方可发布
python scripts/validate.py
```

`validate.py` 检查：12 字段契约、id 唯一、`week_key` 与日期自洽、`data.js` 与 JSON 逐条内容 + sha256 一致、三洲配额、≥20 个三洲全齐周桶、`inference_basis` 规则、页面内联 JS 语法。

## 数据来源与署名

原文均取自**已进入公有领域**的历史典籍，通过公开 API 与纯文本仓库直取（未使用通用网页爬虫）：

- **Project Gutenberg** — 英文日记 / 书信 / 传记纯文本（Gutendex 不可用时使用官方目录与镜像 `.txt`）。
- **维基文库 Wikisource（CC BY-SA 4.0）** — 中文 / 法文晚清纪事，经 MediaWiki Action API 获取（自定义 User-Agent）。
- **青空文库 Aozora Bunko** — 日文明治日记，取自 `aozorabunko_text` 纯文本镜像。

**AI 透明化声明**：中文译文及标注「AI 推断时间」的周桶归属由大语言模型辅助生成；原文仅供历史阅读与对照参考。整理本依上述平台协议署名，谨致谢意。

## 开源协议与贡献（Copyleft）

- **强传染性开源许可（Copyleft）**：本项目代码与构建脚本采用 **GNU GPL v3.0**（见 [LICENSE](LICENSE)）；整理与译文文本沿用 **CC BY-SA 4.0** 相同方式共享协议。任何衍生修改或再分发须保持同等开源共享。
- **欢迎加入更多历史日记**：
  1. 在 `data/{year}.json` 中按既有 12 字段格式新增公有领域日记条目（或新增年份文件）；
  2. 运行 `python scripts/build_data.py` 重新打包 `app/data.js`；
  3. 运行 `python scripts/validate.py` 确认 0 错误后提交 Pull Request。

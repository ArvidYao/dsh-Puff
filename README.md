# 千层酥 · dsh-puff

> Paste a flat photo in, get an editable layered PSD out — products, hidden parts completed, **real shadows on their own layers**, and a background that's clean the moment you hide anything.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![DSH Skill](https://img.shields.io/badge/DSH-skill-blue.svg)](#install)
![version](https://img.shields.io/badge/version-0.2.0-orange.svg)

`dsh-puff` (Chinese name **千层酥**, "puff pastry") is a **skill** for AI clients — a folder of instructions + scripts an AI agent follows. It takes a flattened product/scene photo and splits it into Photoshop-editable layers by object: **clean subject mattes, occluded parts completed (amodal), real shadows on separate layers, and a PSD grouped by object**. The AI self-audits, fixes flaws with an image API, and only hands a passing result to the human for final sign-off.

It is **not** a Photoshop plugin and **not** a standalone app.

---

## 案例预览 · Preview

![千层酥 dsh-puff — case preview: full composite / product group only / turntable group only / all hidden](examples/preview_case.jpg)

真实案例（咖啡角场景，2048×2048）——四格依次为：**完整合成** → **只显示产品组**（主体 + 独立阴影层）→ **只显示唱机组**（被遮挡的左半已补全）→ **全部隐藏**（干净的空桌空墙背景）。

**原生可编辑文字层**（海报案例 589×871）：4 段文案是 Photoshop 原生 `text layer`（最接近字体 + 位置校准 ±2px），不是像素；隐藏「文字」组后底图干净，隐藏毛毯后可见重建的粉色花形环与柔边星光。（见 `examples/preview_poster_full.jpg` / `preview_poster_notext.jpg`）

A real case (coffee-corner scene, 2048×2048) — four panels in order: **full composite** → **product group only** (subject + its own shadow layer) → **turntable group only** (the occluded left half is completed) → **everything hidden** (clean empty table/wall background).

**Native editable text layers** — poster case (589×871): the four copy blocks are real Photoshop `text layer`s (matched fonts, calibrated ±2px), not pixels. Hiding the text group leaves a clean base; hidden product shows the reconstructed pink flower ring and sparkles.

![Poster — full composite](examples/preview_poster_full.jpg)
![Poster — text group hidden](examples/preview_poster_notext.jpg)

---

## English

### What problems it solves

| Pain point | How `dsh-puff` handles it |
|---|---|
| Jagged, haloed or blue-fringed cutout edges | Model matte → binary + 1px anti-aliasing + **original photo pixels**; no colour unmixing, no shadow absorption (see `references/pitfalls.md`) |
| Moving a product exposes a hole where it hid other objects/background | **Amodal completion** with an image API: remove the foreground, let the hidden object become whole, register it back and merge |
| Objects look "pasted on", no grounded shadows | Extract **real shadows** from the source luminance difference (local-baseline method) as independent per-object shadow layers |
| Hiding a layer leaves a dirty background | Background is one clean empty environment; each object is a **group** (subject + shadow) — hide the group and both vanish |
| Human has to point out flaws over and over | **Pre-delivery self-audit**: hide each layer/group and check 4 gates: edges · natural shadow · overall look · nothing added or lost |
| Several API repairs give inconsistent results | Keep only the best **local** patch from each attempt, register and merge it back — never replace the whole image |

### Install

For DSH (DeepSeek Harness):

```bash
git clone https://github.com/ArvidYao/dsh-Puff.git
cp -R dsh-Puff ~/.dsh/skills/dsh-puff      # or symlink it
# then say: 用 千层酥 处理这张图   /   use dsh-puff on this photo
```

Other clients that read `~/.agents/skills/`: put the folder at `~/.agents/skills/dsh-puff`.

### Requirements

- **Python 3.10+**: `pip install -r requirements.txt` (numpy / opencv-python / Pillow / scipy)
- **Node 18+**: `npm install` (only `ag-psd`, used to write native PSDs)
- **Optional · matting models**: `rembg` (recommended `bria-rmbg`, then `birefnet-general-lite`); without it, hand-traced polygons / GrabCut still work
- **Optional · image edit/generate API**: uses whatever image tool the calling client already has configured (e.g. DSH `edit_image` / `generate_image`). **This repo ships no keys.**

### Layout

```
dsh-puff/
├── SKILL.md                 # main instructions for the AI: when to use + 7 rules + 9-step workflow
├── references/
│   ├── pitfalls.md          # real failure log: blue fringes, bright seams, mis-assigned shadows, AI redraw, background carrying objects…
│   ├── acceptance.md        # audit checklist: must-have previews + 4 gates + fail signals
│   └── recipes.md           # commands & parameters: rembg, AA, GrabCut, shadow formula, registration, PSD
├── scripts/
│   ├── ag_psd_build.py/.mjs # manifest-driven grouped PSD writer (ag-psd) + readback check
│   └── shadow_tools.py      # shadow extract / owner assignment / component cleaning + self-check
└── examples/                # manifest sample
```

### Quick self-check

```bash
python scripts/shadow_tools.py            # shadow extract / assign / clean self-check
python scripts/ag_psd_build.py examples/layers examples/composite.png out.psd examples/manifest.json
```

`examples/manifest.json` shows the group structure (children are **bottom → top**: shadow layer first, subject above):

```json
[
 {"name":"00_empty_table_bg","file":"00_empty_table_bg.png"},
 {"name":"04-06_rack_product","group":[
    {"name":"04-06_rack_product_shadow","file":"04-06_rack_product_shadow.png"},
    {"name":"06_wooden_rack","file":"06_wooden_rack.png"},
    {"name":"05_coffee_capsules","file":"05_coffee_capsules.png"},
    {"name":"04_record_sleeve","file":"04_record_sleeve.png"}]}
]
```

### Workflow (summary)

1. **Read & plan** — list elements, define the group tree (each group = subject + shadow)
2. **Background** — one clean empty environment (API-generated, registered to original coordinates; verify no stray objects are baked in)
3. **Subject mattes** — rembg/bria, hand-traced polygons, GrabCut for sub-parts
4. **Occlusion completion** — API removes the foreground and rebuilds the hidden object; shape = original visible ∪ completion, content = generated (consistent style)
5. **Shadow extraction** — `shade = 1 − (src_lum / shadow-free composite_lum) / local baseline`, smooth + soft threshold
6. **Shadow ownership** — nearest object via the *original visible* masks; product shadow must be its own layer
7. **Shadow cleanup** — connected-component filter: drop wall triangles, isolated dark blobs, faint noise
8. **PSD assembly** — groups ([subject…, shadow] per object + background); written with `ag-psd`; verified by readback + Photoshop
9. **Self-audit** — full composite / all hidden / only each group / hide each group / hide each shadow layer → pass the 4 gates before delivery

Full details in `SKILL.md`.

### Design rules (non-negotiable)

1. Self-audit before delivery — never hand a flaw to the human to discover
2. Found a flaw → fix it with the API, don't keep grinding local algorithms
3. Multiple repairs → merge the best **local** result from each
4. Acceptance = hide each layer, 4 gates
5. Human only does the final sign-off
6. No offset (same canvas, original coordinates, bbox verified)
7. Keep original pixels for the core product; generated images are only used for matte / filled area / consistent whole-object replacement

### License

[MIT](LICENSE) © 2026 ArvidYao

The name **千层酥** ("thousand-layer pastry") comes from peeling a pastry layer by layer — the same way a flat picture is peeled into editable layers.

---

## 中文说明

`dsh-puff`（中文名 **千层酥**）是一个给 AI 客户端用的 skill（说明书 + 脚本）：把一张已经合成死的商品/场景图，按物体拆成 Photoshop 可编辑图层——
**主体 matte、遮挡处补全（amodal）、真实阴影独立成层、按物体分组的 PSD**，而且 AI 先自检、用生图 API 修到过检再交付，人工只在最后一步验收。

它不是 PS 插件，也不是独立软件。

### 它解决什么问题

| 痛点 | 做法 |
|---|---|
| 抠图边缘毛边/光晕/蓝边 | 模型 matte 二值 + 1px AA + **原图像素**，不反解颜色、不吸影（见 `references/pitfalls.md`） |
| 移动产品后，后面的物体/背景露洞 | 用生图 API 做 **amodal 补全**：移除前景、让被挡物体完整，再配准融合 |
| 物体「浮」在桌面、没有落地感 | 从原图亮度差提取**真实阴影**（局部基线法），拆成每个物体独立的阴影层 |
| 隐藏一层后背景脏 | 背景是整幅干净空环境；每个物体一个**组**（主体 + 阴影），隐藏组即无影无踪 |
| 需要人工反复指出瑕疵 | 交付前**逐层隐藏自检** 4 关：边缘 · 阴影自然 · 观感 · 不增不减元素 |
| 多次 API 修复结果不一致 | 每次只取最优的**局部**区块，配准后合并回主图，不整张替换 |

### 安装

DSH（DeepSeek Harness）：

```bash
git clone https://github.com/ArvidYao/dsh-Puff.git
cp -R dsh-Puff ~/.dsh/skills/dsh-puff      # 或直接软链
# 在对话里说：用 千层酥 处理这张图   /   use dsh-puff on this photo
```

其它客户端（读取 `~/.agents/skills/` 的）：把仓库目录放到 `~/.agents/skills/dsh-puff` 即可。

### 依赖

- **Python 3.10+**：`pip install -r requirements.txt`（numpy / opencv-python / Pillow / scipy）
- **Node 18+**：`npm install`（只依赖 `ag-psd`，用于写原生 PSD）
- **可选 · 抹图模型**：`rembg`（推荐 `bria-rmbg`，其次 `birefnet-general-lite`）；没有也能手描多边形 / GrabCut 兜底
- **可选 · 修图/生图 API**：使用调用方客户端已配置的图像编辑工具（例如 DSH 的 `edit_image` / `generate_image`）。**本仓库不携带任何密钥**

### 目录

```
dsh-puff/
├── SKILL.md                 # 主说明：何时用 + 7 条铁律 + 9 步工作流（给 AI 读）
├── references/
│   ├── pitfalls.md          # 踩坑实录：蓝边、亮线、错分阴影、AI 重画、背景夹带物件…
│   ├── acceptance.md        # 验收清单：必出检查图 + 4 关判据 + 不合格信号
│   └── recipes.md           # 命令/参数速查：rembg、AA、GrabCut、阴影公式、配准、PSD
├── scripts/
│   ├── ag_psd_build.py/.mjs # manifest 驱动的分组 PSD 生成（ag-psd）+ 回读校验
│   └── shadow_tools.py      # 阴影提取 / 归属 / 连通域清理 + 自检
└── examples/manifest.json   # manifest 样例
```

### 快速验证脚本

```bash
python scripts/shadow_tools.py            # 自检阴影提取/归属/清理
python scripts/ag_psd_build.py examples/layers examples/composite.png out.psd examples/manifest.json
```

组内顺序 = **底 → 顶**（阴影层在最下面，主体在上）。

### 工作流（摘要）

1. **读图规划** → 列元素、定分组树（每组 = 主体 + 阴影）
2. **背景** = 干净的空环境（API 生成，配准回原坐标；检查没有夹带物件）
3. **主体 matte** → rembg/bria、手描多边形、GrabCut 拆件
4. **遮挡补全** → API 移除前景 + 生成被挡物体完整形态，形状=原可见∪补全、内容取生成统一风格
5. **阴影提取** → `shade = 1 − (src_lum/无影合成_lum) / 局部基线`，平滑+软阈值
6. **阴影归属** → 用原始可见 mask 的最近物体；产品阴影必须独立层
7. **阴影清理** → 连通域过滤：删墙上三角残片、孤立暗斑、淡噪
8. **PSD 组装** → 分组（物体组[主体…, 阴影] + 背景）；`ag-psd` 写；回读 + Photoshop 验证
9. **自检** → 完整合成 / 全隐藏 / 只显示每组 / 隐藏每组 / 隐藏每个阴影层 → 过 4 关再交付

完整见 `SKILL.md`。

### 设计原则（铁律）

1. 先自检再交付，不把瑕疵留给人工指出
2. 有瑕疵 → 调 API 修，不死磕本地算法
3. 多次修复取**局部最优**合并
4. 验收 = 逐层隐藏、4 关判据
5. 人工只做最后终验
6. 不产生偏移（同画布、原始坐标、bbox 校验）
7. 核心产品保留原图像素；生成图只取 matte / 补全区 / 整机一致替换的备选

### License

[MIT](LICENSE) © 2026 ArvidYao

# 千层酥 · dsh-puff

> Paste a flat photo in, get an editable layered PSD out — products, hidden parts completed, **real shadows on their own layers**, and a background that's clean the moment you hide anything.

[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![DSH Skill](https://img.shields.io/badge/DSH-skill-blue.svg)](#install)
![version](https://img.shields.io/badge/version-0.1.0-orange.svg)

`dsh-puff`（中文名 **千层酥**）是一个给 AI 客户端用的 skill（说明书 + 脚本）：把一张已经合成死的商品/场景图，按物体拆成 Photoshop 可编辑图层——
**主体 matte、遮挡处补全（amodal）、真实阴影独立成层、按物体分组的 PSD**，
而且 AI 先自检、用生图 API 修到过检再交付，人工只在最后一步验收。

It is **not** a Photoshop plugin and not a standalone app: it's a folder of instructions + scripts an AI agent follows.

---

## 它解决什么问题

| 痛点 | 做法 |
|---|---|
| 抠图边缘毛边/光晕/蓝边 | 模型 matte 二值 + 1px AA + **原图像素**，不反解颜色、不吸影（见 `references/pitfalls.md`） |
| 移动产品后，后面的物体/背景露洞 | 用生图 API 做 **amodal 补全**：移除前景、让被挡物体完整，再配准融合 |
| 物体「浮」在桌面、没有落地感 | 从原图亮度差提取**真实阴影**（局部基线法），拆成每个物体独立的阴影层 |
| 隐藏一层后背景脏 | 背景是整幅干净空环境；每个物体一个**组**（主体 + 阴影），隐藏组即无影无踪 |
| 需要人工反复指出瑕疵 | 交付前**逐层隐藏自检** 4 关：边缘 · 阴影自然 · 观感 · 不增不减元素 |
| 多次 API 修复结果不一致 | 每次只取最优的**局部**区块，配准后合并回主图，不整张替换 |

## 安装

DSH（DeepSeek Harness）：

```bash
git clone https://github.com/ArvidYao/dsh-puff.git
cp -R dsh-puff ~/.dsh/skills/dsh-puff      # 或直接软链
# 在对话里说：用 千层酥 处理这张图   /   use dsh-puff on this photo
```

其它客户端（读取 `~/.agents/skills/` 的）：把仓库目录放到 `~/.agents/skills/dsh-puff` 即可。

## 依赖

- **Python 3.10+**：`pip install -r requirements.txt`（numpy / opencv-python / Pillow / scipy）
- **Node 18+**：`npm install`（只依赖 `ag-psd`，用于写原生 PSD）
- **可选 · 抹图模型**：`rembg`（推荐 `bria-rmbg`，其次 `birefnet-general-lite`）；没有也能手描多边形 / GrabCut 兜底
- **可选 · 修图/生图 API**：使用调用方客户端已配置的图像编辑工具（例如 DSH 的 `edit_image` / `generate_image`）。**本仓库不携带任何密钥**

## 目录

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
└── examples/                # manifest 样例
```

## 快速验证脚本

```bash
python scripts/shadow_tools.py            # 自检阴影提取/归属/清理
python scripts/ag_psd_build.py examples/layers examples/composite.png out.psd examples/manifest.json
```

`examples/manifest.json` 展示组结构：

```json
[
 {"name":"00_背景_空桌","file":"00_背景_空桌.png"},
 {"name":"04-06_收纳架产品","group":[
    {"name":"04-06_收纳架产品_阴影","file":"04-06_收纳架产品_阴影.png"},
    {"name":"06_木质收纳架","file":"06_木质收纳架.png"},
    {"name":"05_咖啡胶囊组","file":"05_咖啡胶囊组.png"},
    {"name":"04_唱片封套","file":"04_唱片封套.png"}]}
]
```

组内顺序 = **底 → 顶**（阴影层在最下面，主体在上）。

## 工作流（摘要）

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

## 设计原则（铁律）

1. 先自检再交付，不把瑕疵留给人工指出
2. 有瑕疵 → 调 API 修，不死磕本地算法
3. 多次修复取**局部最优**合并
4. 验收 = 逐层隐藏、4 关判据
5. 人工只做最后终验
6. 不产生偏移（同画布、原始坐标、bbox 校验）
7. 核心产品保留原图像素；生成图只取 matte / 补全区 / 整机一致替换的备选

## License

[MIT](LICENSE) © 2026 ArvidYao

Phrase "千层酥" / "dsh-puff" — 名字来自「一撕一层」的酥皮点心，对应把画面一层一层剥开。

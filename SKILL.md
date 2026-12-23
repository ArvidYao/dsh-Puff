---
name: dsh-puff
description: "千层酥 dsh-puff: split a flattened photo into an editable layered PSD — clean mattes, amodal completion of occluded objects, independent real-shadow layers, object-grouped PSD, and a per-layer hide self-audit; flaws are fixed with an image API before delivery. 把合成照片拆成可编辑分层 PSD——干净抠图、遮挡补全、真实阴影独立成层、按物体分组、逐层隐藏自检；有瑕疵先调 API 修复再交付。 Triggers / 触发词: 千层酥, dsh-puff, layered PSD, layer split, shadow layer, 分层, 图层拆分, 阴影分层, 补全被遮挡物体."
license: MIT
metadata:
  version: "0.2.0"
  author: ArvidYao
---

# 千层酥 · dsh-puff

把一张已经「合成死」的商品/场景照片，按物体拆成**可编辑的 Photoshop 图层**：
真实阴影独立成层、被遮挡的物体补全、背景是隐藏所有物体后的干净环境，
且**不允许人工来回验收**——AI 先自检，用 API 修到过检再交付。

---

## 何时使用

- 「把这张图分层 / 拆图层 / 输出可编辑 PSD / 做成修图工作台能用的分层」
- 「产品移走后后面/底下就露洞了」「阴影割裂」「边缘有色差/光晕/毛边」
- 电商主图、场景图、海报要二次编排：物体可移动、可缩放、可替换而不穿帮
- 关键词：千层酥、dsh-puff、分层 PSD、图层拆分、阴影层、补全阴影、amodal

## 铁律（全部必须遵守）

1. **先自检再交付**：禁止把「有瑕疵的半成品」交给人来指出问题。
2. **有瑕疵 → 调 API 修**（当前会话配置的 `edit_image` / `generate_image`），不要死磕本地算法。
3. **多次修复取局部最优合并**：每次生成只取「修得好的那块区域/那条边」，配准后拼进主图，不整张替换。
4. **验收 = 隐藏单一图层/组**逐项过 4 关：边缘干净 · 阴影符合自然现象 · 观感不割裂 · 不增不减元素。
5. **人工只做最后一步终验**。
6. **不要偏移**：所有层同一画布尺寸、原始像素坐标；每次换素材都要重新配准并校验 bbox。
7. **原始产品像素优先**：AI 生成图会重画细节（文字变乱码/排列变），不能整张替换核心产品；只能取生成图的 matte、补全区、或作为「整机一致替换」的备选。

## 工作流（按顺序执行）

### Step 0 · 读图规划 + 预检确认（先问，不先干）
- 只读图（**不调 API、不跑 rembg、不生成图**）→ 列要素并分级：

| 级别 | 定义 | 默认处理 |
|---|---|---|
| 一级 · 主元素 | 画面主角、要被移动/替换/编辑的对象 | 必须拆（可再拆子件） |
| 二级 · 次元素 | 独立摆放、可能单独移动的较大道具 | 建议拆 |
| 三级 · 递元素 | 墙饰、柜内陈列、小摆件、纹理 | **默认留在背景**，点名才拆 |
| 文字元素 | 标题/副标/价格/说明；注明语言、是否艺术字 | 询问「可编辑文字层」还是像素层 |
| 环境背景 | 墙、地、桌、窗、柜体、隔断 | 单独一层空环境 |

- 输出**带数量和位置的文字清单** → 给 2–3 档现成方案让用户选（不要只问「要分多少层」）：
  - **A 最小**：主产品组 + 背景（约 1 次 API）
  - **B 推荐（默认）**：A + 二级元素各自成组 + 独立阴影层（约 1–2 次 API）
  - **C 全拆**：B + 递元素逐件（约 3–5 次 API，耗时）
  - 阴影层默认每个物体组带独立阴影层（不用问）；文字层默认「平面文字→原生可编辑文字层；艺术字→像素层 + 可选可编辑替身层」。
- 用户明确说「直接做 / 全拆 / 按推荐」、或同类模板已确认过 → **免问**，按默认推荐执行；用户未答复时按 B 执行。
- **源图分辨率评估**（详见 `references/upscale.md`）：<1000px 或低质 JPEG 且主体是**照片/纹理类** → 建议先超分并问用户选策略；**扁平图形/矢量风**（纯色底、简单边）→ 不必超分（实测超分收益为负）。
- 定分层树：每个物体一个**组**，组内 = 主体层 + 阴影层（见 Step 7）。
- 工具：Python + PIL/numpy/opencv + scipy；rembg（bria-rmbg / birefnet-general-lite）；Node `ag-psd`。

### Step 1 · 背景 = 干净的空环境
- 用 `edit_image`：prompt 明确「移除全部摆放物，只保留空桌/空墙/柜体，同机位同光照同木纹，不要新增物品」。
- 核对：背景里不能残留任何物体的图案（本例翻车：空桌背景里还画着墙上黑胶 → 隐藏黑胶层无效 → 再调 API 去掉）。
- 生成图 1024/1254 → SIFT homography 配准回原图 2048 坐标再使用。

### Step 2 · 主体 matte（按元素选模型）
| 对象 | 方法 |
|---|---|
| 收纳架/块状主体 | rembg `bria-rmbg`（ROI），连续 alpha → 取 >0.5 二值 → 0.5px 高斯做 AA |
| 咖啡机（暗色） | bria-rmbg ROI，阈值可降到 0.06 保底座暗边 |
| 黑胶唱机（暗+半透明盖）| BiRefNet/BRIA 抓不住 → 手描多边形（4× supersample），关键边用每行亮度梯度定位 |
| 墙上圆盘 | 颜色/亮度阈值+闭运算填高光洞；有缺口就 RANSAC 圆拟合轮廓 |
| 内部拆分 | GrabCut（多边形区间做种子），把木纹/碎边归回大件 |

### Step 3 · 遮挡补全（amodal completion，必须做）
- 被产品挡住的后方物体（如唱机左部）→ 用 `edit_image`：「移除前景架子，补全被挡的唱机（盘面成整圆、盖子连续、木座延伸），其它不动」。
- 生成图配准 → 抠出 → 与原「可见部分」合并：
  - **形状** = 原可见轮廓 ∪ 生成物体在遮挡区内的补全；
  - **内容** = 整台用生成图（统一风格，无接缝）或保留原可见像素+融合（要色调 match + 羽化），二选一实测更优者。
- 洞内若是**真实结构缝**（开盖透光）可留透明；别留孤立破洞。

### Step 4 · 阴影提取（从原图真实阴影来）
- 参考：无影合成 = bg(空桌) + 物体层。
- 亮度比 `r = lum(src)/lum(无影合成)`；用**大尺度局部基线**去掉生成背景与原图的光照差：
  `base = masked_gaussian(r, bg区, σ≈80)`；`shade = clip(1 - r/base, 0, 1)`。
- 清理：median 5 + gaussian 1.6；软阈值 `alpha = clip((shade-0.035)/0.8, 0,1)*0.9`；限制在物体 200px 内。
- 阴影层 = 纯黑 RGB + alpha（Normal 混合）。**不要**把阴影吸收进物体层的 alpha（会产生蓝/亮边）。

### Step 5 · 阴影归属
- 用**原始可见 mask**（补全前的）做最近物体归属，而不是补全后的 mask（否则架子阴影会被错分给唱机）。
- 拆成独立层：`xx_物体_阴影`；产品阴影必须独立（用户硬要求）。
- 被前景遮住处阴影会断 → 在该处 inpaint 或被遮挡物体的阴影要补成连续柔和。

### Step 6 · 阴影层清理（必做，常见残影来源）
按连通域过滤：
- 产品阴影：只保留台面上（centroid y > 地面线）且面积 ≥2000 的域；删除墙上/空中的小三角残片、脱离的孤立暗斑。
- 唱机等大物体阴影：保留 mean≥0.2 或 mean≥0.3 的强域；删除 mean<0.12 的淡噪斑。
- 清理后重新出「只显示该组」的图目检。

### Step 7 · PSD 组装（分组）
- 顶层顺序（上→下）：`07_咖啡机` 组、`04-06_产品` 组、`03_大件` 组、`01-02_墙饰` 组、底部 `00_背景_空桌子`。
- 每组 `children`（上→下）：`主体层…` 在上，`该组阴影层` 在下。
- 写 PSD：Node + `ag-psd`（`writePsd`，children 底→顶）；每个叶子先把 PNG 紧裁 alpha bbox，传 `left/top/imageData`，不要丢坐标。
- 脚本见 `scripts/ag_psd_build.mjs`（manifest 驱动，支持组）。
- 验收：`readPsd` 回读 + Photoshop 真打开 + AppleScript 列出层名/组内层；无 PS 则至少回读 bounds 校验无偏移。

### Step 7b · 文字层（原生可编辑文字，详见 `references/text.md`）
- 判断：**A 类平面文字**（纯色、简单描边/排版）→ 做原生 text layer；**B 类艺术字/特效**（渐变、立体、发光、纹理填充、手写、透视变形）→ 保留像素层（保真），可选加一个隐藏的「可编辑文字替身层」。
- A 类流程：
  1. **检测识别**：取文字色（如白字）掩码 → 行带 → OCR 得文案/bbox/行数；OCR 结果列入 Step 0 清单让用户确认。
  2. **字体匹配**：枚举本机字体（含 .ttc 各 face）逐候选渲染同文案，按宽/高比对缩放到目标宽度后与原文字掩码做 IoU（允许 ±3px 平移）取最高分；确定 PS PostScript 名（如 `PTSans-Regular`、`AvenirNextCondensed-Heavy`）。
  3. **参数量化**：fontSize、fillColor、tracking、leading、对齐。
  4. **写层**：`ag-psd` text layer（见 `scripts/ag_psd_build.*` 的 text 节点）：
     `{name, text:{text, transform:[1,0,0,1,tx,ty], style:{font:{name}, fontSize, fillColor:{r,g,b}}, paragraphStyle:{justification:'left'}}}`；写入时 `writePsd(psd,{generateThumbnail:false, invalidateTextLayers:true})`。
     **transform 的 (tx,ty) = 基线左端**。用 Photoshop 回读 `bounds of layer` 迭代校准：`tx+=目标left-实际left; ty+=目标top-实际top; size*=目标宽/实际宽`，2–4 轮收敛到 ±2px。
  5. **抹掉底图原文字**：文字层下面的层（背景/物体）必须把原 raster 字去掉——纯色/渐变底直接填底色或 inpaint；复杂底用 `edit_image` 局部修复。否则出现「双字」。
  6. **验收**：PS 里该层 `kind = text layer`，`contents of text object` 读回正确；隐藏文字组后底图干净无字；显示后与原图叠加差在容差内；文字工具可直接改字。
- 原字体是商用/定制字体（如 Amazon Ember）本机没有 → 用 IoU 最高的本地替代并在交付报告注明；用户给字体后只需改 text layer 的 font 名。
- 文字附带的 logo 图形（如 amazon 微笑箭头）单独做像素层，不塞进文字层。
- 包装/产品本体上印的字属于产品像素，不做文字层。
- 文字层放进「文字」组，组放最上面。

### Step 8 · 自检（交付前强制）
逐层/逐组隐藏出图，至少覆盖：
1. 完整合成；2. 全隐藏（= 纯背景，应干净）；3. **只显示每个物体组**；4. 隐藏每个组；5. 隐藏每个独立阴影层；6. （若拆件）隐藏每个子件。
每张图按 4 关检查：边缘毛边/色边 · 阴影连续性/归属 · 观感割裂 · 元素增漏。
发现瑕疵 → 先尝试本地清理（阈值/连通域/inpaint/羽化）；本地救不了 → 调 API 局部重绘，配准后只回填瑕疵区。

### Step 9 · 交付
- PSD + layers/（含阴影层）+ 预览图（完整合成 / 隐藏主产品后 / 只显示各组）。
- 报告：用了什么、哪些是生成的、遗留边界；按项目 AGENTS 列草稿占用并等确认，不自删。

## 参考与脚本
- `references/pitfalls.md` — 踩坑实录（蓝边、亮线、错分阴影、AI 重画、背景夹带物件…）
- `references/acceptance.md` — 验收清单与判据
- `references/recipes.md` — 常用命令与参数
- `references/text.md` — 原生可编辑文字层实操（字体匹配/校准/验收/实测）
- `references/upscale.md` — 低清图先超分再分层？实测结论与决策规则
- `scripts/ag_psd_build.py/.mjs` — manifest 驱动的分组 PSD 生成（ag-psd，支持图片层/组/**文字层**）
- `scripts/shadow_tools.py` — 阴影提取/归属/连通域清理函数

## 成本
- 生图 API 只用在：空背景重建、遮挡补全、局部修补；每次约 0.03 元。其余全本地，0 元。

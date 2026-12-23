# 原生可编辑文字层 —— 实操记录

实测样本：589×871 促销海报，4 段白字（New price drop / Shop $2 flash finds / amazon haul / Limit 2 per customer）+ 1 个 logo 图形（amazon 微笑箭头）。

## 结论
ag-psd 写出的 `layer.text` 在 Photoshop 2026 里 `kind = text layer`，`contents of text object` 可读回原文 → **真·可编辑文字层**，文字工具可直接改字、改色、改字号。
实测命令：
```
osascript -e 'tell application "Adobe Photoshop 2026" to get {name, kind} of every layer of layer "文字" of current document'
osascript -e 'tell application "Adobe Photoshop 2026" to get contents of text object of layer "文字_01_New price drop" of layer "文字" of current document'
```

## 步骤
1. **文字掩码 → 行带**：`min(RGB)>225 & (max-min)<25`；按 y 行带分组 = 文本块。
2. **字体匹配**（原文为 Amazon Ember → 本机没有，需替代）：
   - 枚举 `/System/Library/Fonts`、`/System/Library/Fonts/Supplemental`、`/Library/Fonts`、`~/Library/Fonts` 全部 ttf/ttc/otf 的每个 face（PIL `ImageFont.truetype(fp,size,index=i)`；fontTools 取 PostScript 名：`name` 表 nameID=6）。
   - 渲染同文案 → 二等分查找使渲染宽度≈目标宽 → 与目标掩码做 IoU（允许 ±3px 平移）。扁平图常用近 = 无衬线族。
   - 本例匹配结果（IoU）：
     | 文本 | 选中字体 | PS 名 | 字号 | IoU |
     |---|---|---|---|---|
     | New price drop | PTSans-Regular | PTSans-Regular | 38.43 | 0.688 |
     | Shop $2 flash finds | Avenir Next Condensed Heavy | AvenirNextCondensed-Heavy | 65.60 | 0.761 |
     | amazon haul | Tamil Sangam MN Bold | TamilSangamMN-Bold | 46.82 | 0.753 |
     | Limit 2 per customer | PT Sans Caption | PTSans-Caption | 20.58 | 0.518 |
   - 注意：同名 ttc 里有 Italic 等变体（如 PTSans-BoldItalic），按 PostScript 名精确取。
3. **写 PSD**：manifest 节点 `{type:'text', name, text, font, fontSize, tx, ty, color:[r,g,b]}`；内部 `transform:[1,0,0,1,tx,ty]`。**（tx, ty）= 基线左端**（实测：fontSize 36、transform [1,0,0,1,21,50] → PS bounds (24,24)-(252,57)）。
4. **Photoshop 校准循环**（迭代 4–6 轮，收敛 ±2px）：
   ```
   osascript '… get bounds of layer "tX" of current document'   # 返回 left,top,right,bottom（浮点）
   tx += 目标Left - 实际Left
   ty += 目标Top  - 实际Top
   size *= 目标宽 / 实际宽（宽高按权重混合）
   重写 PSD → 重开 → 再读 bounds
   ```
5. **抹底**：文字层下面的背景/物体层必须不含原 raster 文字（纯色底直接填底色；复杂底 inpaint 或 edit_image 局部修复）。
6. **验收**：隐藏文字组 → 底图无字；显示 → 与原图叠加对比（差异主要来自替代字体的字形差）；PS 能改字。

## 限制
- 商用/定制字体（Amazon Ember 等）缺失 → 替代字体字形必然有差（宽度 ±1.5%、个别字形不同）；拿到原字体后只需改 `font` 名重写即可。
- 艺术字/渐变/立体/发光/纹理填充/手写/透视变形 → 原生层只能近似；默认保留像素层，可选加替身文字层。
- OCR（中文/艺术字）可能误识 → 识别结果列进 Step 0 清单让用户确认。
- 包装/产品本体上的字属于产品像素，不做文字层。

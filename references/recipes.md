# 千层酥 · 配方 / 命令速查

## 0. 依赖
- Python: `numpy` `opencv-python(cv2)` `Pillow` `scipy`
- Node: `ag-psd`（`npm i ag-psd`，或装入共享库 `aikit` 的 node 目录后用 `NODE_PATH`/`createRequire`）
- 抹图模型：`rembg`（`bria-rmbg` 最佳；`birefnet-general-lite` 次之）。模型缓存 `U2NET_HOME`。
- 生图/修图：会话已配置的 `edit_image` / `generate_image`（不要写死 provider/模型）。

## 1. rembg 抠 ROI
```bash
export U2NET_HOME=<models-home>
rembg i -m bria-rmbg roi.png out_rgba.png       # 透明 PNG，RGBA
```
- ROI 尽量只含目标物体（+少量背景）；大件/暗件用 bria；被遮挡的整组可用 bria 对整图抠出主连通域。
- `rembg` 的 RGB 可能重编码（差 ≤5）→ 图层 RGB 一律取**原图**。

## 2. matte 二值 + AA（推荐终态）
```python
a = (raw_alpha > 0.5).astype(np.float32)
a = cv2.GaussianBlur(a, (0,0), 0.5); a[a<0.02]=0; a[a>0.98]=1
rgba = np.dstack([src_rgb, (a*255).round().astype(np.uint8)])
```
- ⚠️ 不要 `F=(I-(1-a)B)/a`，不要按亮度 raise alpha（见 pitfalls）。
- 阈值经验：bria 一般 0.5；机器暗边可 0.06（然后边界带色差补）。
- 边界带色差补（漏掉的高光/暗边）：
  `band = dilate(hard, 4px) & ~hard; cand = band & (|src-gen_bg|>30); hard|=cand`。

## 3. 手描多边形（模型抓不住时）
- 直线边：逐行/逐列找亮度梯度最大或 `first lum<150`，最小二乘拟合直线；取 50% matte 位置。
- 4× supersample 画多边形 → LANCZOS 下采样 → 1px AA。
- 圆形物：`RANSAC 三点定圆` 拟合轮廓点，生成圆盘 mask；被顶边切断也成立。

## 4. GrabCut 内部拆件
```python
mask = np.full(roi_hw, cv2.GC_PR_BGD, np.uint8)
mask[poly] = cv2.GC_PR_FGD
mask[erode(poly, k)] = cv2.GC_FGD
mask[g_alpha < 30] = cv2.GC_BGD
cv2.grabCut(bgr, mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
```
- 种子多边形只做粗界；GrabCut 会吸附到颜色边。
- 拆完 `A * P_rec` / `A * P_cap` / `A * ~(P_rec|P_cap)` 三段之和不重不漏。

## 5. 阴影提取（局部基线法）
```python
r = np.where(U, 1.0, lum_src / np.maximum(lum_comp, 1.0))   # U=物体 mask
def mblur(v,B,s): return gaussian(v*B,s)/np.maximum(gaussian(B,s),1e-3)
base = mblur(r, ~U, 80.0)
shade = np.where(U, 0.0, 1.0 - r/base)
sh = gaussian(median_filter(shade, 5), 1.6)
alpha = np.clip((sh-0.035)/(0.85-0.035), 0, 1) * 0.9
alpha[U]=0; alpha[dist_to_U>200]=0; alpha[alpha<0.01]=0
```
- 阴影层 = `RGB=(0,0,0), alpha=alpha`（Normal 混合）。
- 归属：`EDT` 最近物体（用**原始可见** mask）。
- 被遮挡处续接：`cv2.inpaint((alpha*255).astype(uint8), occ_mask, 21, INPAINT_TELEA)`。

## 6. 阴影层连通域清理
```python
lab,k = ndimage.label(a>0.015)
for i in 1..k:
    m = lab==i; area=m.sum(); cy=ys.mean()
    # 产品：area>=2000 且 cy>地面线；小碎块 area>=400 且 cy>地面线 且 mean>0.03
    # 唱机：area>=3000 且 mean>=0.2，或 mean>=0.3
```

## 7. 配准（生成图 → 原图坐标）
```python
k1,d1 = sift.detectAndCompute(gen_gray,None); k2,d2 = sift.detectAndCompute(src_gray,None)
good = [m for m,n in BFMatcher().knnMatch(d1,d2,k=2) if m.distance<0.72*n.distance]
Hm,_ = cv2.findHomography(p1,p2,cv2.RANSAC,8.0)
warped = cv2.warpPerspective(gen,Hm,(W,H),flags=cv2.INTER_LANCZOS4,borderMode=cv2.BORDER_REPLICATE)
```
- 无特征时（纯空墙）用局部区域替换 + 大羽化。

## 8. 组装分组 PSD
```bash
python scripts/ag_psd_build.py <layers_dir> <composite.png> <out.psd> [manifest.json]
```
`manifest.json`（底→顶；组用 `group`）：
```json
[
 {"name":"00_背景_空桌子","file":"00_背景_空桌子.png"},
 {"name":"03_黑胶唱机","group":[
    {"name":"03_黑胶唱机_阴影","file":"03_黑胶唱机_阴影.png"},
    {"name":"03_黑胶唱机","file":"03_黑胶唱机.png"}]}
]
```
- 每个叶子先裁 alpha bbox，传 `left/top/imageData`。
- 回读验证：`readPsd(buf,{useRawData:true})` → 打印组与层 bounds。

## 9. Photoshop 验证（macOS）
```bash
open -a "Adobe Photoshop 2026" out.psd
osascript -e 'tell application "Adobe Photoshop 2026" to get name of every layer of current document'
osascript -e 'tell application "Adobe Photoshop 2026" to get name of every layer of layer "03_黑胶唱机" of current document'
```

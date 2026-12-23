# examples

`manifest.json` — 分组 PSD 的 manifest 样例（底 → 顶；组内同样是底 → 顶，即阴影层在最下面）。
把它和对应的 `*.png`（同画布尺寸，RGBA）放到同一目录即可：

```bash
python scripts/ag_psd_build.py <layers_dir> <composite.png> out.psd examples/manifest.json
```

> 本仓库不附带真实项目图片（版权 / 品牌素材原因）。示例图层需自备。

## preview_case.jpg

真实案例预览拼版（2×2）：完整合成 / 只显示产品组 / 只显示唱机组 / 全部隐藏（空桌背景）。
Real-case preview sheet: full composite / product group only / turntable group only / all hidden.

## preview_poster_*.jpg

促销海报实操预览（589×871，真实案例）：
- `preview_poster_full.jpg` — Photoshop 导出的完整合成（含 4 个原生可编辑文字层）
- `preview_poster_notext.jpg` — 隐藏「文字」组后的干净底图（无文字残留）
- `preview_poster_detail.jpg` — 星光/标题区放大
- `preview_poster_pinkedge.jpg` — 隐藏产品后粉色花形内缘（闭运算+平滑后的圆滑轮廓）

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

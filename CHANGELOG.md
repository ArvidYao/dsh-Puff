# Changelog

## 0.2.0 — 2026-12-23
### 新增 / Added
- **Step 0 预检确认**：先读图列要素并分级（一级主元素 / 二级次元素 / 三级递元素 / 文字 / 环境背景）→ 给 A/B/C 三档方案 + 默认推荐 B → 用户确认后再动手；含**源图分辨率评估**（是否需要先超分）。
- **Step 7b 原生可编辑文字层**：文字掩码→行带→字体逐一渲染 IoU 匹配→ag-psd text layer→Photoshop 回读 bounds 迭代校准（±2px）→抹掉底图原文字→验收（PS 中为 text layer、可直接改字）。
- **references/text.md** — 文字层实操记录（字体匹配、校准、实测数据、限制）。
- **references/upscale.md** — 「低清图先超分再分层」对照实验结论与决策规则（扁平图形不推荐；照片/纹理类可试，推荐「超分只做 matte」策略）。
- **scripts/ag_psd_build.py / .mjs** — manifest 支持文字节点：`{"type":"text","name","text","font","fontSize","tx","ty","color"}`；回读 dump 显示 `[文字]`。
- **examples/** — 新增海报分层实操预览图（完整合成 / 隐藏文字组 / 细节放大）。
### 变更 / Changed
- Step 0 由「直接读图规划」改为「先预检确认、再执行」；保留「直接做/按推荐」免问路径。
### 实测样本 / Tested on
- 2048×2048 咖啡角场景（遮罩补全/阴影分层/逐层自检）
- 1080×810 和室茶室（空房间重建、茶桌阴影）
- 589×871 促销海报（4 个原生可编辑文字层 + 粉色花形/星光软 alpha + 超分对照实验）


## 0.1.0 — 2026-12-23
- Initial release of 千层酥 / dsh-puff
- SKILL.md: rules + 9-step workflow (plan → empty background → matte → amodal completion → shadow extract/assign/clean → grouped PSD → self-audit → deliver)
- references: pitfalls.md, acceptance.md, recipes.md
- scripts: ag_psd_build.py/.mjs (manifest-driven grouped PSD with ag-psd, readback check), shadow_tools.py (extract / assign_owner / clean_shadow + self-check)

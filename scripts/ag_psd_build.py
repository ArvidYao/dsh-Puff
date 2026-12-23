#!/usr/bin/env python3
"""千层酥 · 组装分组 PSD。

用法:
  python ag_psd_build.py <layers_dir> <composite.png> <out.psd> [manifest.json]

- 不给 manifest：按文件名排序（底→顶）平铺写层（bg.png 必须最底）。
- 给 manifest：JSON 数组，底→顶；组节点 {"name": "...", "group":[子节点...]}，
  叶子 {"name":"...","file":"xxx.png"}；组内同样底→顶（阴影在下，主体在上）。
- 依赖：Node + ag-psd（优先同级/全局解析，失败时用 AG_PSD_PKG 指向含 ag-psd 的 package.json），
  Python：Pillow。
- 每层先裁 alpha bbox 再传 left/top，保证与原画布坐标一致（不偏移）。
"""
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    layers_dir, composite_png, out_psd = sys.argv[1:4]
    manifest_path = sys.argv[4] if len(sys.argv) > 4 else None
    os.makedirs(os.path.dirname(os.path.abspath(out_psd)), exist_ok=True)

    with Image.open(composite_png) as im:
        W, H = im.size
        comp_rgba = im.convert('RGBA')
    if W == 0 or H == 0:
        raise SystemExit('composite.png invalid')

    tmp = tempfile.mkdtemp(prefix='puff_psd_')
    meta = {}
    idx = 0

    def prep(file_name):
        nonlocal idx
        p = os.path.join(layers_dir, file_name)
        im = Image.open(p).convert('RGBA')
        if im.size != (W, H):
            raise SystemExit(f'{file_name} is {im.size}, expected {(W, H)} — 画布尺寸不一致')
        bb = im.getchannel('A').getbbox() or (0, 0, 1, 1)
        crop = im.crop(bb)
        raw = os.path.join(tmp, f'l{idx}.rgba')
        idx += 1
        with open(raw, 'wb') as f:
            f.write(crop.tobytes())
        return {'left': bb[0], 'top': bb[1], 'width': crop.width, 'height': crop.height, 'raw': raw}

    if manifest_path:
        with open(manifest_path, encoding='utf-8') as f:
            manifest = json.load(f)

        def walk(item):
            if 'group' in item:
                return item  # files resolved below
            if item.get('type') == 'text' or 'font' in item:
                return item  # text layers are built by ag_psd_build.mjs (no PNG file needed)
            file_name = item.get('file') or (item['name'] + '.png')
            meta[f'leaf:{item["name"]}'] = prep(file_name)
            return item
        # 这里只做预检：把所有叶子登记到 meta
        def collect(nodes):
            for it in nodes:
                if 'group' in it:
                    collect(it['group'])
                else:
                    walk(it)
        collect(manifest)
    else:
        manifest = [{'name': os.path.splitext(f)[0], 'file': f}
                    for f in sorted(os.listdir(layers_dir)) if f.lower().endswith('.png')]
        for it in manifest:
            meta[f'leaf:{it["name"]}'] = prep(it['file'])

    comp_raw = os.path.join(tmp, 'comp.rgba')
    with open(comp_raw, 'wb') as f:
        f.write(comp_rgba.tobytes())
    meta['__composite__'] = {'raw': comp_raw}
    meta['__size__'] = {'width': W, 'height': H}
    meta_path = os.path.join(tmp, 'meta.json')
    mani_path = os.path.join(tmp, 'manifest.json')
    json.dump(meta, open(meta_path, 'w', encoding='utf-8'))
    json.dump(manifest, open(mani_path, 'w', encoding='utf-8'), ensure_ascii=False)

    env = dict(os.environ, RAW_META=meta_path, MANIFEST=mani_path, OUT_PSD=os.path.abspath(out_psd))
    node_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ag_psd_build.mjs')
    subprocess.run(['node', node_script], env=env, check=True)


if __name__ == '__main__':
    main()

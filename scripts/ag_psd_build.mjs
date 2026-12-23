// 千层酥 · ag-psd writer（由 ag_psd_build.py 调用：env RAW_META / MANIFEST / OUT_PSD）
// 组结构：节点带 children → ag-psd 写成 Photoshop 图层组（opened:false 折叠）。
// children 顺序 = 底 → 顶；根 children 同理。
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'

let agpsd
try {
  agpsd = createRequire(import.meta.url)('ag-psd')   // resolves from scripts/ → ../node_modules (npm install)
} catch {
  if (!process.env.AG_PSD_PKG) {
    throw new Error('ag-psd not found: run `npm install` in the repo root, or set AG_PSD_PKG to a package.json that can resolve ag-psd')
  }
  agpsd = createRequire(process.env.AG_PSD_PKG)('ag-psd')
}
const { writePsd, readPsd } = agpsd

const meta = JSON.parse(readFileSync(process.env.RAW_META, 'utf8'))
const manifest = JSON.parse(readFileSync(process.env.MANIFEST, 'utf8'))
const OUT = process.env.OUT_PSD
const { width: W, height: H } = meta.__size__

function build(item) {
  if (item.group) {
    return { name: item.name, opened: false, children: item.group.map(build) }
  }
  if (item.type === 'text' || 'font' in item) {
    // native editable text layer. transform [1,0,0,1,tx,ty]: (tx,ty) = baseline-left origin.
    const c = item.color || [255, 255, 255]
    return {
      name: item.name,
      text: {
        text: item.text,
        transform: [1, 0, 0, 1, item.tx ?? 0, item.ty ?? 0],
        style: { font: { name: item.font }, fontSize: item.fontSize, fillColor: { r: c[0], g: c[1], b: c[2] } },
        paragraphStyle: { justification: item.justify || 'left' },
      },
    }
  }
  const m = meta['leaf:' + item.name]
  if (!m) throw new Error('missing layer meta: ' + item.name)
  const data = new Uint8Array(readFileSync(m.raw))
  if (data.length !== m.width * m.height * 4) throw new Error('bad raw size for ' + item.name)
  return { name: item.name, left: m.left, top: m.top, imageData: { width: m.width, height: m.height, data } }
}

const psd = {
  width: W, height: H,
  children: manifest.map(build),
  imageData: { width: W, height: H, data: new Uint8Array(readFileSync(meta.__composite__.raw)) },
}
const buf = writePsd(psd, { generateThumbnail: false })
writeFileSync(OUT, Buffer.from(buf))

// readback self-check（结构/层数/叶子 bounds）
const ck = readPsd(buf, { useRawData: true })
const dump = (layers, d = 0) => {
  for (const l of layers) {
    if (l.children) { console.log('  '.repeat(d) + '[组] ' + l.name + ' (' + l.children.length + ')'); dump(l.children, d + 1) }
    else if (l.text) console.log('  '.repeat(d) + '[文字] ' + l.name + ' = "' + l.text.text + '" font ' + (l.text.style?.font?.name || '?') + ' @' + (l.text.style?.fontSize || '?'))
    else console.log('  '.repeat(d) + '- ' + l.name + '  bounds ' + l.left + ',' + l.top + ' -> ' + l.right + ',' + l.bottom)
  }
}
console.log('WROTE ' + OUT + '  ' + buf.byteLength + ' bytes')
dump(ck.children)

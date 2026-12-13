/**
 * 把 ../reader-web 复制成 Capacitor 能吃的 www/。
 * 1) 绝对路径 /reader/xxx -> ./xxx
 * 2) 注入服务端地址到 index.html 的 __API_BASE__
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(here, '..', '..');
const SRC = path.resolve(ROOT, 'reader-web');
const DST = path.resolve(here, '..', 'www');

// 构建时注入的后端地址（改这里就能换服务器）
const API_BASE = process.env.API_BASE || 'https://modu.42.121.17.239.sslip.io';

if (!fs.existsSync(SRC)) {
  console.error('找不到 reader-web：', SRC);
  process.exit(1);
}

fs.rmSync(DST, { recursive: true, force: true });
fs.cpSync(SRC, DST, { recursive: true });

// 1) 路径重写
for (const f of ['index.html', 'reader.js', 'style.css', 'manifest.webmanifest']) {
  const p = path.join(DST, f);
  if (!fs.existsSync(p)) continue;
  let s = fs.readFileSync(p, 'utf8');
  s = s.replaceAll('/reader/', './');
  fs.writeFileSync(p, s, 'utf8');
}

// 2) 注入 API 地址（只替换字符串值，不能碰 window.__API_BASE__ 这个属性名）
const idx = path.join(DST, 'index.html');
let html = fs.readFileSync(idx, 'utf8');
html = html.replace('window.__API_BASE__ = "__API_BASE__"',
                    `window.__API_BASE__ = "${API_BASE}"`);
fs.writeFileSync(idx, html, 'utf8');

// 3) manifest 改成相对
const mf = path.join(DST, 'manifest.webmanifest');
if (fs.existsSync(mf)) {
  const j = JSON.parse(fs.readFileSync(mf, 'utf8'));
  j.start_url = '.';
  j.scope = '.';
  fs.writeFileSync(mf, JSON.stringify(j, null, 2), 'utf8');
}

// 4) Service Worker 在 App 里不需要（capacitor:// 协议）
const sw = path.join(DST, 'sw.js');
if (fs.existsSync(sw)) fs.rmSync(sw);

const count = fs.readdirSync(DST).length;
console.log(`www/ 就绪：${count} 个条目`);
console.log(`API_BASE = ${API_BASE}`);

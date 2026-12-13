/* ═══════════════════════════════════════════════════════════
   墨读 · 阅读器前端
   - Canvas 排字分页（含中文避头尾）
   - 仿真翻页（page curl：沿 PC 中垂线做镜像反射）
   - 覆盖翻页 / 淡入
   - 进度云同步（章节内字符偏移，字号变化不丢位置）
   - AI 流式共读
   ═══════════════════════════════════════════════════════════ */

const $ = (s) => document.querySelector(s);

const DEFAULTS = {
  fontSize: 19, lineHeight: 1.9,
  fontFamily: '"Songti SC","Noto Serif SC","SimSun",serif',
  padX: 22, padY: 34, paraGap: 0.7, theme: 0, turn: 'curl',
};
const THEMES = [
  { name: '米黄', bg: '#f5f1e8', fg: '#2b2b2b' },
  { name: '纸白', bg: '#ffffff', fg: '#1f1f1f' },
  { name: '护眼', bg: '#cce8cf', fg: '#20301f' },
  { name: '夜间', bg: '#16181c', fg: '#9aa0a6' },
  { name: '羊皮', bg: '#e8dcc0', fg: '#3a2f21' },
];
const TURNS = ['curl', 'slide', 'fade'];
const TURN_NAMES = { curl: '仿真', slide: '覆盖', fade: '淡入' };

const settings = Object.assign({}, DEFAULTS,
  JSON.parse(localStorage.getItem('md.settings') || '{}'));
const saveSettings = () =>
  localStorage.setItem('md.settings', JSON.stringify(settings));

/* ── 服务端地址 ──
   网页版：同源，不用配
   App 版：WKWebView 不信任自签证书，所以按顺序探测多个入口
*/
const _rawApi = (typeof window !== 'undefined' && window.__API_BASE__) || '';
// 网页版没做替换时是占位符，当成空
const BUILTIN_API = (_rawApi && _rawApi !== '__API_BASE__') ? _rawApi : '';

const PROBE_LIST = [
  'https://modu.42.121.17.239.sslip.io',
  'http://modu.42.121.17.239.sslip.io:8880',
  'http://modu.42.121.17.239.sslip.io',
  'http://42.121.17.239:8880',
];

let API = (localStorage.getItem('md.server') || BUILTIN_API || '').replace(/\/$/, '');
if (!API && location.protocol === 'file:') API = 'http://127.0.0.1:8000';

/** 探测哪个入口能用；返回可用的 base（找不到返回空串） */
async function probeApi() {
  // 网页环境直接用同源
  if (location.protocol.startsWith('http')) {
    try {
      const r = await fetch('/api/health', { cache: 'no-store' });
      if (r.ok) return '';
    } catch (_) { /* 继续探测远程 */ }
  }
  const list = [];
  if (BUILTIN_API) list.push(BUILTIN_API.replace(/\/$/, ''));
  for (const u of PROBE_LIST) if (!list.includes(u)) list.push(u);

  for (const base of list) {
    try {
      const ctl = new AbortController();
      const timer = setTimeout(() => ctl.abort(), 3500);
      const r = await fetch(base + '/api/health', {
        cache: 'no-store', signal: ctl.signal,
      });
      clearTimeout(timer);
      if (r.ok && (await r.json()).ok) return base;
    } catch (_) { /* 下一个 */ }
  }
  return '';
}

let token = localStorage.getItem('md.token') || '';
let user = null;

/* 成人区：解锁状态由服务端判定（卡密），客户端只做展示 */
let unlockState = { unlocked: false, expire_at: null };
const adultFlag = () => (unlockState.unlocked ? 2 : 0);

async function refreshUnlock() {
  try {
    unlockState = await api('/api/unlock/status');
  } catch (_) {
    unlockState = { unlocked: false, expire_at: null };
  }
  return unlockState;
}

/* ───────────────────────── API ───────────────────────── */
async function api(path, opt = {}) {
  const headers = Object.assign({ 'Content-Type': 'application/json' },
    opt.headers || {});
  if (token) headers.Authorization = 'Bearer ' + token;
  const r = await fetch(API + path, Object.assign({}, opt, { headers }));
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

async function ensureLogin() {
  if (token) {
    try { user = await api('/api/auth/me'); return; } catch (_) { token = ''; }
  }
  try {
    const r = await api('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email: 'demo@demo.com', password: 'demo1234' }),
    });
    token = r.token; user = r.user;
    localStorage.setItem('md.token', token);
  } catch (e) { console.warn('login failed', e); }
}

/* ───────────────────────── 路由 ───────────────────────── */
function go(id) {
  document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
  $('#' + id).classList.add('active');
}

/* ───────────────────────── 书城 ───────────────────────── */
let curCategory = '全部';

async function renderStore() {
  const home = await api(`/api/books/home`);
  $('#bannerRow').innerHTML = home.banners.map((b) => `
    <div class="banner" onclick="openBook(${b.id})">
      <div class="bt">${esc(b.title)}${b.age_rating === '18+' ? ' <span class="r18">18+</span>' : ''}</div>
      <div class="bs">${esc(b.author)} · ${esc(b.category)} · ${b.word_count} 字</div>
    </div>`).join('');

  $('#catRow').innerHTML = ['全部', ...home.categories.map((c) => c.name)]
    .map((c) => `<div class="cat ${c === curCategory ? 'on' : ''}"
      onclick="pickCat('${c}')">${c}</div>`).join('');

  $('#rankList').innerHTML = home.ranking.map((b, i) => `
    <div class="rank-item" onclick="openBook(${b.id})">
      <div class="rank-no ${i < 3 ? 'top' : ''}">${i + 1}</div>
      <div class="cover">${esc(b.title.slice(0, 6))}</div>
      <div class="rank-meta">
        <div class="t">${esc(b.title)}${b.age_rating === '18+' ? ' <span class="r18">18+</span>' : ''}</div>
        <div class="s">${esc(b.author)} · ${esc(b.intro)}</div>
      </div>
    </div>`).join('');

  $('#newGrid').innerHTML = home.newest.map((b) => `
    <div class="grid-item" onclick="openBook(${b.id})">
      <div class="cover">${esc(b.title.slice(0, 6))}</div>
      <div class="t">${esc(b.title)}</div>
    </div>`).join('');
}

async function pickCat(c) {
  curCategory = c;
  if (c === '全部') return renderStore();
  const r = await api(`/api/books?category=${encodeURIComponent(c)}&sort=heat&size=30`);
  $('#rankList').innerHTML = r.items.map((b, i) => `
    <div class="rank-item" onclick="openBook(${b.id})">
      <div class="rank-no ${i < 3 ? 'top' : ''}">${i + 1}</div>
      <div class="cover">${esc(b.title.slice(0, 6))}</div>
      <div class="rank-meta"><div class="t">${esc(b.title)}</div>
      <div class="s">${esc(b.author)} · ${esc(b.intro)}</div></div>
    </div>`).join('');
  document.querySelectorAll('.cat').forEach((e) =>
    e.classList.toggle('on', e.textContent === c));
}

$('#searchInput').addEventListener('keydown', async (e) => {
  if (e.key !== 'Enter') return;
  const q = e.target.value.trim();
  if (!q) return renderStore();
  const r = await api(`/api/books?q=${encodeURIComponent(q)}&size=30`);
  $('#rankList').innerHTML = r.items.length
    ? r.items.map((b, i) => `
      <div class="rank-item" onclick="openBook(${b.id})">
        <div class="rank-no">${i + 1}</div>
        <div class="cover">${esc(b.title.slice(0, 6))}</div>
        <div class="rank-meta"><div class="t">${esc(b.title)}</div>
        <div class="s">${esc(b.author)}</div></div>
      </div>`).join('')
    : '<div style="padding:20px;color:#888">没有找到</div>';
});

/* ───────────────────────── 详情 ───────────────────────── */
async function openBook(id) {
  const b = await api('/api/books/' + id);
  const p = await api('/api/progress/' + id).catch(() => null);
  $('#bookBody').innerHTML = `
    <div class="book-head">
      <div class="cover">${esc(b.title.slice(0, 6))}</div>
      <div class="book-info">
        <h2>${esc(b.title)}</h2>
        <div class="sub">${esc(b.author)} · ${esc(b.status)} ·
          ${(b.word_count / 10000).toFixed(1)} 万字</div>
        <div class="sub">${b.chapter_count} 章 · ${esc(b.category)}</div>
        <div class="tags">${b.tags.filter(Boolean)
          .map((t) => `<span class="tag">${esc(t)}</span>`).join('')}</div>
      </div>
    </div>
    <div class="intro">${esc(b.intro)}</div>
    <div class="actions">
      <div class="btn" onclick="startReading(${b.id}, ${p ? p.chapter_idx : 1}, ${p ? p.offset : 0})">
        ${p && !p.fresh ? '继续阅读 · 第' + p.chapter_idx + '章' : '开始阅读'}
      </div>
      <div class="btn ghost" onclick="addShelf(${b.id})">加入书架</div>
    </div>
    <h3 class="sec-title">目录（${b.chapter_count}）</h3>
    <div id="detailToc" class="sheet-body" style="padding:0"></div>`;
  go('view-book');
  const toc = await api(`/api/books/${b.id}/chapters`);
  $('#detailToc').innerHTML = toc.map((c) => `
    <div class="toc-item" onclick="startReading(${b.id}, ${c.idx}, 0)">
      ${esc(c.title)}</div>`).join('');
}

async function addShelf(id) {
  await api('/api/shelf/' + id, { method: 'POST' });
  alert('已加入书架');
}

/* ═══════════════════════════════════════════════════════════
   阅读器状态
   ═══════════════════════════════════════════════════════════ */
const R = {
  bookId: null, chapters: [], chapterIdx: 1,
  chapter: null, pages: [], pageIdx: 0,
  cache: new Map(),
};

const canvas = $('#readerCanvas');
const ctx = canvas.getContext('2d');
let CW = 0, CH = 0, DPR = 1;
let offA = null, offB = null;
let curTitle = '';

function resizeCanvas() {
  DPR = Math.min(window.devicePixelRatio || 1, 2);
  CW = canvas.clientWidth || window.innerWidth;
  CH = canvas.clientHeight || window.innerHeight;
  canvas.width = Math.round(CW * DPR);
  canvas.height = Math.round(CH * DPR);
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
}

function makeOffscreen() {
  const c = document.createElement('canvas');
  c.width = Math.round(CW * DPR);
  c.height = Math.round(CH * DPR);
  const g = c.getContext('2d');
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  return { c, g };
}

/* ───────── 字符宽度与避头尾 ───────── */
const isCJK = (code) =>
  (code >= 0x1100 && code <= 0x11ff) || (code >= 0x2e80 && code <= 0xa4cf) ||
  (code >= 0xac00 && code <= 0xd7a3) || (code >= 0xf900 && code <= 0xfaff) ||
  (code >= 0xfe30 && code <= 0xfe4f) || (code >= 0xff00 && code <= 0xff60) ||
  (code >= 0xffe0 && code <= 0xffe6);

// 行首禁则：这些标点不能出现在行首
// 注意：「—」和「…」是双字符标点（——、……），拆开处理会溢出，所以不放进禁则
const NO_START = '，。、；：？！）】》」』〉·"\'%‰℃”’';
const NO_END = '（【《「『〈“‘';

const measureCtx = document.createElement('canvas').getContext('2d');
const wCache = new Map();

function charWidth(ch, fs, family) {
  const key = ch + '|' + fs + '|' + (family || '');
  if (wCache.has(key)) return wCache.get(key);
  let w;
  const cp = ch.codePointAt(0);
  if (ch === '\n') w = 0;
  else if (isCJK(cp)) w = fs;                 // 中日韩全角：等宽 = 字号
  else if (ch === ' ') w = fs * 0.5;
  else if (ch === '\t') w = fs * 2;
  else {
    // 西文/数字：先按当前字号测一次（measureCtx.font 已在 paginate 里设好）
    measureCtx.font = `${fs}px ${family || settings.fontFamily}`;
    w = measureCtx.measureText(ch).width;
  }
  wCache.set(key, w);
  return w;
}

/* ───────── 分页 ───────── */
function paginate(content, title) {
  const fs = settings.fontSize;
  const lh = fs * settings.lineHeight;
  const paraGap = fs * settings.paraGap;
  const maxW = CW - settings.padX * 2;
  const maxH = CH - settings.padY * 2 - lh;
  measureCtx.font = `${fs}px ${settings.fontFamily}`;

  const pages = [];
  let page = { lines: [], h: 0, start: -1 };
  let offset = 0;

  const flush = () => {
    if (page.lines.length) pages.push(page);
    page = { lines: [], h: 0, start: -1 };
  };

  const pushLine = (text, start) => {
    if (page.h + lh > maxH && page.lines.length) flush();
    if (page.start < 0 && start >= 0) page.start = start;
    page.lines.push({ text, start });
    page.h += lh;
  };

  // 章标题
  if (title) {
    const need = lh * 1.9;
    if (page.h + need > maxH) flush();
    page.lines.push({ title: true, text: title, start: 0 });
    page.h += need;
    if (page.start < 0) page.start = 0;
  }

  const paras = content.split('\n');
  for (let pi = 0; pi < paras.length; pi++) {
    const para = paras[pi];
    const paraStart = offset;
    offset += para.length + 1;
    if (!para.trim()) { page.h += paraGap * 0.6; continue; }

    let line = '';
    let lineW = fs * 2;               // 首行缩进 2 字
    let lineStart = paraStart;

    for (let i = 0; i < para.length; i++) {
      const ch = para[i];
      const w = charWidth(ch, fs, settings.fontFamily);

      if (lineW + w > maxW && line.length) {
        // 避头：标点不能出现在行首 → 允许小幅悬挂，最多半个字
        if (NO_START.includes(ch) && lineW + w <= maxW + fs * 0.6) {
          line += ch;
          lineW += w;
          continue;
        }
        // 避尾：行末是开引号/开括号 → 带到下一行
        const lastCh = line[line.length - 1];
        if (NO_END.includes(lastCh)) {
          const head = line.slice(0, -1);
          pushLine(head, lineStart);
          lineStart = paraStart + i - 1;
          line = lastCh + ch;
          lineW = charWidth(lastCh, fs, settings.fontFamily) + w;
          continue;
        }
        pushLine(line, lineStart);
        lineStart = paraStart + i;
        line = ch;
        lineW = w;
        continue;
      }
      line += ch;
      lineW += w;
    }
    if (line) pushLine(line, lineStart);
    page.h += paraGap;
    if (page.h > maxH) flush();
  }
  flush();
  return pages.length ? pages : [{ lines: [], h: 0, start: 0 }];
}

/* ───────── 渲染一页到离屏画布 ───────── */
function renderPage(dst, page, pageNo, total) {
  const { g } = dst;
  const th = THEMES[settings.theme];
  const fs = settings.fontSize;
  const lh = fs * settings.lineHeight;

  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  g.clearRect(0, 0, CW, CH);
  g.fillStyle = th.bg;
  g.fillRect(0, 0, CW, CH);

  g.fillStyle = th.fg;
  g.textBaseline = 'alphabetic';
  let y = settings.padY + fs;

  for (const ln of page.lines) {
    if (ln.title) {
      g.font = `600 ${Math.round(fs * 1.3)}px ${settings.fontFamily}`;
      g.fillText(ln.text, settings.padX, y + fs * 0.25);
      y += lh * 1.9;
      continue;
    }
    g.font = `${fs}px ${settings.fontFamily}`;
    g.fillText(ln.text, settings.padX, y);
    y += lh;
  }

  // 页脚
  g.font = '11px -apple-system, "PingFang SC", sans-serif';
  g.fillStyle = th.fg + '80';
  g.textAlign = 'center';
  g.fillText(`${pageNo} / ${total}`, CW / 2, CH - 12);
  g.textAlign = 'left';
  if (curTitle) {
    g.fillStyle = th.fg + '55';
    g.font = '11px -apple-system, "PingFang SC", sans-serif';
    g.textAlign = 'right';
    g.fillText(curTitle.slice(0, 12), CW - settings.padX, CH - 12);
    g.textAlign = 'left';
  }
}

let lastRefreshPage = -1;

function refreshOffscreens() {
  const oa = makeOffscreen();
  const curPage = R.pages[R.pageIdx] || R.pages[0] || { lines: [] };
  renderPage(oa, curPage, R.pageIdx + 1, R.pages.length);
  offA = oa;

  const ob = makeOffscreen();
  const nextPage = R.pages[R.pageIdx + 1];
  if (nextPage) {
    renderPage(ob, nextPage, R.pageIdx + 2, R.pages.length);
  } else {
    const g = ob.g;
    const th = THEMES[settings.theme];
    g.fillStyle = th.bg; g.fillRect(0, 0, CW, CH);
    g.fillStyle = th.fg + '99';
    g.font = `15px ${settings.fontFamily}`;
    g.textAlign = 'center';
    g.fillText(R.chapterIdx >= R.chapters.length ? '— 全书完 —' : '— 未完待续 —',
      CW / 2, CH / 2);
    g.textAlign = 'left';
  }
  offB = ob;
  lastRefreshPage = R.pageIdx;
}

function drawStatic() {
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.clearRect(0, 0, CW, CH);
  if (offA) ctx.drawImage(offA.c, 0, 0, CW, CH);
}

/* ───────── 仿真翻页（page curl） ───────── */
let drag = null;

const sign = (q, M, n) => (q.x - M.x) * n.x + (q.y - M.y) * n.y;

function clipPoly(pts, M, n, keepSign) {
  const out = [];
  const f = (p) => keepSign * sign(p, M, n);
  const EPS = 1e-6;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i], b = pts[(i + 1) % pts.length];
    const fa = f(a), fb = f(b);
    if (fa >= -EPS) out.push(a);
    if ((fa >= -EPS) !== (fb >= -EPS)) {
      const t = fa / (fa - fb);
      out.push({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
    }
  }
  return out;
}

function pathPoly(g, pts) {
  if (!pts || pts.length < 3) return false;
  g.beginPath();
  g.moveTo(pts[0].x, pts[0].y);
  for (let i = 1; i < pts.length; i++) g.lineTo(pts[i].x, pts[i].y);
  g.closePath();
  return true;
}

function drawCurl(px, py, forward = true) {
  const W = CW, H = CH;
  const th = THEMES[settings.theme];
  const C = forward ? { x: W, y: H } : { x: 0, y: H };
  const P = { x: px, y: py };

  const dx = P.x - C.x, dy = P.y - C.y;
  const dist = Math.hypot(dx, dy);

  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.clearRect(0, 0, W, H);

  if (dist < 3) { drawStatic(); return; }

  const n = { x: dx / dist, y: dy / dist };       // 单位向量 C → P
  const M = { x: (P.x + C.x) / 2, y: (P.y + C.y) / 2 };
  const rect = [{ x: 0, y: 0 }, { x: W, y: 0 }, { x: W, y: H }, { x: 0, y: H }];

  // 折线 = PC 的中垂线。sign(Q) = (Q-M)·n
  //   包含页角 C 的半平面（sign<0）被翻起 → 它的镜像落在 sign>0 侧
  //   包含其余三个角的半平面（sign>0）留在原位
  const stayPoly = clipPoly(rect, M, n, +1);

  // 反射矩阵：关于过 M、方向 t=(-ny, nx) 的直线
  const tx = -n.y, ty = n.x;
  const r00 = tx * tx - ty * ty;
  const r01 = 2 * tx * ty;
  const r10 = 2 * tx * ty;
  const r11 = ty * ty - tx * tx;
  const e = M.x - r00 * M.x - r01 * M.y;
  const f = M.y - r10 * M.x - r11 * M.y;

  // 把 clip 区域设成「翻起部分的像」：在反射坐标系里就是原矩形
  const clipFlipped = () => {
    ctx.beginPath();
    ctx.rect(0, 0, W, H);
    ctx.clip();
  };

  // ── 1) 底层：下一页（翻起后 C 侧露出来的就是它）
  ctx.drawImage(offB.c, 0, 0, W, H);

  // ── 2) 留在原位的半边
  if (pathPoly(ctx, stayPoly)) {
    ctx.save();
    ctx.clip();
    ctx.drawImage(offA.c, 0, 0, W, H);
    ctx.restore();
  } else {
    ctx.drawImage(offA.c, 0, 0, W, H);
  }

  // ── 3) 翻起的那半边：反射绘制（背面透出镜像文字）+ 纸背蒙层
  ctx.save();
  ctx.setTransform(DPR * r00, DPR * r10, DPR * r01, DPR * r11, DPR * e, DPR * f);
  clipFlipped();
  ctx.globalAlpha = 0.50;
  ctx.drawImage(offA.c, 0, 0, W, H);
  ctx.globalAlpha = 1;
  ctx.restore();

  ctx.save();
  ctx.setTransform(DPR * r00, DPR * r10, DPR * r01, DPR * r11, DPR * e, DPR * f);
  clipFlipped();
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.fillStyle = th.bg;
  ctx.globalAlpha = 0.78;
  ctx.fillRect(-W, -H, W * 3, H * 3);
  ctx.globalAlpha = 1;
  ctx.restore();

  // ── 4) 卷曲处的阴影（沿 n 方向从折线往 P 侧渐隐）
  ctx.save();
  ctx.setTransform(DPR * r00, DPR * r10, DPR * r01, DPR * r11, DPR * e, DPR * f);
  clipFlipped();
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  const grd = ctx.createLinearGradient(M.x, M.y, M.x + n.x * 54, M.y + n.y * 54);
  grd.addColorStop(0, 'rgba(0,0,0,0.34)');
  grd.addColorStop(0.30, 'rgba(0,0,0,0.10)');
  grd.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = grd;
  ctx.fillRect(-W, -H, W * 3, H * 3);
  ctx.restore();

  // ── 5) 折边高光
  const L = Math.max(W, H) * 1.6;
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(M.x - tx * L, M.y - ty * L);
  ctx.lineTo(M.x + tx * L, M.y + ty * L);
  ctx.strokeStyle = 'rgba(0,0,0,0.14)';
  ctx.lineWidth = 1.2;
  ctx.stroke();
  ctx.restore();
}

function drawSlide(p) {
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.clearRect(0, 0, CW, CH);
  ctx.drawImage(offA.c, -CW * p, 0, CW, CH);
  ctx.drawImage(offB.c, CW * (1 - p), 0, CW, CH);
}

function drawFade(p) {
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
  ctx.clearRect(0, 0, CW, CH);
  ctx.globalAlpha = 1 - p;
  ctx.drawImage(offA.c, 0, 0, CW, CH);
  ctx.globalAlpha = p;
  ctx.drawImage(offB.c, 0, 0, CW, CH);
  ctx.globalAlpha = 1;
}

/* ───────── 缓动 ───────── */
function animate(ms, step, done) {
  const t0 = performance.now();
  const tick = (now) => {
    const k = Math.min(1, (now - t0) / ms);
    const e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
    step(e);
    if (k < 1) requestAnimationFrame(tick);
    else done && done();
  };
  requestAnimationFrame(tick);
}

/* ───────── 翻页提交 ───────── */
async function commitTurn(forward) {
  if (forward) {
    if (R.pageIdx < R.pages.length - 1) {
      R.pageIdx++;
      saveProgress();
    } else {
      const ok = await loadChapter(R.chapterIdx + 1, 0);
      if (!ok) { drawStatic(); return; }
      return;
    }
  } else {
    if (R.pageIdx > 0) {
      R.pageIdx--;
      saveProgress();
    } else {
      const ok = await loadChapter(R.chapterIdx - 1, 'last');
      if (!ok) { drawStatic(); return; }
      return;
    }
  }
  refreshOffscreens();
  drawStatic();
  updateHud();
  preload();
}

async function turnPage(forward) {
  refreshOffscreens();
  const mode = settings.turn;

  if (mode === 'curl') {
    const sx = forward ? CW : 0;
    const ex = forward ? -CW * 0.92 : CW * 1.92;
    animate(280, (k) => drawCurl(sx + (ex - sx) * k, CH, forward),
      () => commitTurn(forward));
  } else if (mode === 'slide') {
    animate(240, (k) => drawSlide(forward ? k : -k),
      () => commitTurn(forward));
  } else {
    animate(180, drawFade, () => commitTurn(forward));
  }
}

/* ───────── 手势 ───────── */
canvas.addEventListener('pointerdown', (e) => {
  if ($('#readerHud').classList.contains('show')) return;
  drag = { x0: e.clientX, y0: e.clientY, x: e.clientX, y: e.clientY, moved: false };
  try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
});

canvas.addEventListener('pointermove', (e) => {
  if (!drag) return;
  drag.x = e.clientX;
  drag.y = e.clientY;
  if (Math.hypot(drag.x - drag.x0, drag.y - drag.y0) > 8) drag.moved = true;
  if (!drag.moved) return;

  if (settings.turn === 'curl') {
    if (lastRefreshPage !== R.pageIdx) refreshOffscreens();
    drawCurl(drag.x, drag.y, drag.x >= drag.x0);
  } else if (settings.turn === 'slide') {
    const p = Math.max(0, Math.min(1, (drag.x0 - drag.x) / CW));
    drawSlide(p);
  }
});

canvas.addEventListener('pointerup', (e) => {
  if (!drag) return;
  const d = drag;
  drag = null;

  if (!d.moved) {
    const x = e.clientX;
    if (x < CW * 0.3) turnPage(false);
    else if (x > CW * 0.7) turnPage(true);
    else $('#readerHud').classList.add('show');
    return;
  }

  if (settings.turn === 'curl') {
    const forward = d.x >= d.x0;
    const moved = Math.abs(d.x - d.x0);
    const target = forward ? -CW * 0.92 : CW * 1.92;
    const sx0 = d.x, sy = d.y;
    if (moved > CW * 0.12) {
      animate(220, (k) => drawCurl(sx0 + (target - sx0) * k, sy, forward),
        () => commitTurn(forward));
    } else {
      const cornerX = forward ? CW : 0;
      animate(200, (k) => drawCurl(sx0 + (cornerX - sx0) * k, sy, forward),
        () => drawStatic());
    }
  } else if (settings.turn === 'slide') {
    const p = (d.x0 - d.x) / CW;
    if (p > 0.15) turnPage(true);
    else if (p < -0.15) turnPage(false);
    else { refreshOffscreens(); drawStatic(); }
  } else {
    drawStatic();
  }
});

/* ───────── 章节加载 ───────── */
async function loadChapter(idx, pageTarget = 0, exactOffset = -1) {
  if (idx < 1 || idx > R.chapters.length) return false;
  let data = R.cache.get(idx);
  if (!data) {
    try { data = await api(`/api/books/${R.bookId}/chapters/${idx}`); }
    catch (e) { console.warn(e); return false; }
    R.cache.set(idx, data);
  }
  R.chapter = data;
  R.chapterIdx = idx;
  curTitle = data.title;
  R.pages = paginate(data.content, data.title);

  if (exactOffset >= 0) R.pageIdx = pageForOffset(exactOffset);
  else if (pageTarget === 'last') R.pageIdx = R.pages.length - 1;
  else R.pageIdx = 0;

  refreshOffscreens();
  drawStatic();
  updateHud();
  saveProgress();
  preload();
  return true;
}

function pageForOffset(off) {
  if (!off || off <= 0) return 0;
  let best = 0;
  for (let i = 0; i < R.pages.length; i++) {
    const s = R.pages[i].start;
    if (s >= 0 && s <= off) best = i;
  }
  return best;
}

/* 预加载：下一章后台拉好 */
function preload() {
  const nxt = R.chapterIdx + 1;
  if (nxt <= R.chapters.length && !R.cache.has(nxt)) {
    api(`/api/books/${R.bookId}/chapters/${nxt}`)
      .then((d) => R.cache.set(nxt, d)).catch(() => {});
  }
  const prv = R.chapterIdx - 1;
  if (prv >= 1 && !R.cache.has(prv)) {
    api(`/api/books/${R.bookId}/chapters/${prv}`)
      .then((d) => R.cache.set(prv, d)).catch(() => {});
  }
}

/* ───────── 进度 ───────── */
let saveTimer = null;

function currentOffset() {
  const pg = R.pages[R.pageIdx];
  return pg && pg.start >= 0 ? pg.start : 0;
}

function saveProgress() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(uploadProgress, 2000);
  localStorage.setItem('md.progress.' + R.bookId, JSON.stringify({
    chapter_idx: R.chapterIdx, offset: currentOffset(),
  }));
}

async function uploadProgress() {
  if (!user || !R.chapter) return;
  const total = R.chapters.length || 1;
  const percent = ((R.chapterIdx - 1) + R.pageIdx / Math.max(1, R.pages.length))
    / total * 100;
  try {
    await api('/api/progress', {
      method: 'POST',
      body: JSON.stringify({
        book_id: R.bookId, chapter_id: R.chapter.id, chapter_idx: R.chapterIdx,
        offset: currentOffset(), percent: Math.min(100, percent),
      }),
    });
  } catch (e) { console.warn('progress sync failed', e); }
}

window.addEventListener('beforeunload', () => { uploadProgress(); });

/* ───────── 启动阅读 ───────── */
async function startReading(bookId, chapterIdx, offset) {
  go('view-reader');
  R.bookId = bookId;
  R.cache.clear();
  resizeCanvas();
  const toc = await api(`/api/books/${bookId}/chapters`);
  R.chapters = toc;
  await loadChapter(chapterIdx, 0, offset || -1);
}

function closeReader() {
  uploadProgress();
  $('#readerHud').classList.remove('show');
  go('view-store');
}

/* ───────── 工具栏 ───────── */
function updateHud() {
  if (!R.chapter) return;
  $('#hudTitle').textContent =
    `${R.chapter.title}   ${R.pageIdx + 1}/${R.pages.length}`;
  const total = R.chapters.length || 1;
  const p = ((R.chapterIdx - 1) + (R.pageIdx + 0.5) / R.pages.length) / total;
  $('#progressSlider').value = Math.round(p * 1000);
}

$('#progressSlider').addEventListener('change', async (e) => {
  const p = Number(e.target.value) / 1000;
  const idx = Math.max(1, Math.min(R.chapters.length,
    Math.round(p * (R.chapters.length - 1)) + 1 || 1));
  await loadChapter(idx, 0, -1);
});

function applyTheme() {
  const th = THEMES[settings.theme];
  document.documentElement.style.setProperty('--bg', th.bg);
  document.documentElement.style.setProperty('--fg', th.fg);
}

function cycleTheme() {
  settings.theme = (settings.theme + 1) % THEMES.length;
  saveSettings();
  applyTheme();
  repaginateAndRestore();
}

function cycleTurnMode() {
  const i = TURNS.indexOf(settings.turn);
  settings.turn = TURNS[(i + 1) % TURNS.length];
  saveSettings();
  toast('翻页效果：' + TURN_NAMES[settings.turn]);
}

function toast(msg) {
  const el = document.createElement('div');
  el.textContent = msg;
  el.style.cssText = 'position:fixed;left:50%;top:50%;transform:translate(-50%,-50%);'
    + 'background:rgba(0,0,0,.78);color:#fff;padding:10px 18px;border-radius:10px;'
    + 'font-size:14px;z-index:999;pointer-events:none';
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 1200);
}

/* ───────── 抽屉 ───────── */
function openSheet(title, html) {
  $('#sheetTitle').textContent = title;
  $('#sheetBody').innerHTML = html;
  $('#sheet').classList.add('show');
}
function closeSheet() { $('#sheet').classList.remove('show'); }
$('#sheet').addEventListener('click', (e) => {
  if (e.target.id === 'sheet') closeSheet();
});

function openToc() {
  openSheet('目录', R.chapters.map((c) => `
    <div class="toc-item ${c.idx === R.chapterIdx ? 'cur' : ''}"
         onclick="jumpTo(${c.idx})">${esc(c.title)}</div>`).join(''));
}

async function jumpTo(idx) {
  closeSheet();
  await loadChapter(idx, 0, -1);
}

function openSettings() {
  const fsList = [15, 17, 19, 21, 23, 25, 27];
  const lhList = [1.6, 1.75, 1.9, 2.05, 2.2];
  openSheet('阅读设置', `
    <div class="set-row"><div class="lbl">字号</div><div class="val">
      ${fsList.map((v) => `<span class="chip ${settings.fontSize === v ? 'on' : ''}"
        onclick="setOpt('fontSize',${v})">${v}</span>`).join('')}
    </div></div>
    <div class="set-row"><div class="lbl">行距</div><div class="val">
      ${lhList.map((v) => `<span class="chip ${settings.lineHeight === v ? 'on' : ''}"
        onclick="setOpt('lineHeight',${v})">${v}</span>`).join('')}
    </div></div>
    <div class="set-row"><div class="lbl">字体</div><div class="val">
      <span class="chip ${settings.fontFamily.includes('Songti') ? 'on' : ''}"
        onclick="setFont('serif')">宋体</span>
      <span class="chip ${settings.fontFamily.includes('PingFang') ? 'on' : ''}"
        onclick="setFont('sans')">黑体</span>
      <span class="chip ${settings.fontFamily.includes('KaiTi') ? 'on' : ''}"
        onclick="setFont('kai')">楷体</span>
    </div></div>
    <div class="set-row"><div class="lbl">背景</div><div class="val">
      ${THEMES.map((t, i) => `<span class="chip ${settings.theme === i ? 'on' : ''}"
        onclick="setOpt('theme',${i})">${t.name}</span>`).join('')}
    </div></div>
    <div class="set-row"><div class="lbl">翻页</div><div class="val">
      ${TURNS.map((t) => `<span class="chip ${settings.turn === t ? 'on' : ''}"
        onclick="setOpt('turn','${t}')">${TURN_NAMES[t]}</span>`).join('')}
    </div></div>`);
}

function setFont(kind) {
  const map = {
    serif: '"Songti SC","Noto Serif SC","SimSun",serif',
    sans: '-apple-system,"PingFang SC","Noto Sans SC",sans-serif',
    kai: '"KaiTi","STKaiti","Noto Serif SC",serif',
  };
  settings.fontFamily = map[kind];
  saveSettings();
  repaginateAndRestore();
  openSettings();
}

function setOpt(k, v) {
  settings[k] = v;
  saveSettings();
  if (k === 'theme') applyTheme();
  if (k === 'turn') { closeSheet(); return; }
  repaginateAndRestore();
  openSettings();
}

/* 改字号/字体后：重新分页并回到原位置 */
function repaginateAndRestore() {
  if (!R.chapter) { applyTheme(); return; }
  const off = currentOffset();
  R.pages = paginate(R.chapter.content, R.chapter.title);
  R.pageIdx = pageForOffset(off);
  refreshOffscreens();
  drawStatic();
  updateHud();
}

async function bookmark() {
  if (!R.chapter) return;
  const pg = R.pages[R.pageIdx];
  const text = (pg.lines || []).map((l) => l.text).join('');
  try {
    await api('/api/bookmarks', {
      method: 'POST',
      body: JSON.stringify({
        book_id: R.bookId, chapter_id: R.chapter.id,
        chapter_title: R.chapter.title, offset: currentOffset(),
        note: text.slice(0, 40),
      }),
    });
    toast('已加书签');
  } catch (e) { toast('书签失败'); }
}

/* ───────── 设置：服务器地址 + 卡密解锁 ───────── */
async function openServer() {
  const st = await refreshUnlock();
  const statusText = st.unlocked
    ? (st.expire_at ? `已解锁 · 有效期至 ${st.expire_at.slice(0, 10)}` : '已解锁 · 永久')
    : '未解锁';

  openSheet('设置', `
    <div class="set-row" style="align-items:center">
      <div class="lbl">成人区</div>
      <div class="val" style="align-items:center;justify-content:space-between;width:100%">
        <span class="${st.unlocked ? 'tag-ok' : 'tag-off'}">${statusText}</span>
      </div>
    </div>
    <div style="padding:14px 0;border-bottom:1px solid rgba(0,0,0,.08)">
      <div style="font-size:13px;color:#8a8175;margin-bottom:10px;line-height:1.7">
        成人区含色情、血腥、暴力、禁忌题材，仅限成年人。<br>输入卡密解锁：
      </div>
      <div style="display:flex;gap:10px">
        <input id="cardInput" placeholder="XXXX-XXXX-XXXX-XXXX"
          style="flex:1;padding:12px;border-radius:10px;border:1px solid rgba(0,0,0,.12);
                 background:#fff;outline:none;font-size:15px;letter-spacing:1px;
                 font-family:ui-monospace,monospace;text-transform:uppercase" />
        <div class="btn" style="flex:0 0 80px;text-align:center" onclick="redeem()">解锁</div>
      </div>
      <div id="cardMsg" style="font-size:13px;min-height:22px;margin-top:8px;color:#8a8175"></div>
    </div>
    <div style="padding:14px 0 4px;font-size:13px;color:#8a8175;line-height:1.7">
      服务器地址：装到手机上之后，App 需要知道后端在哪。<br>
      填局域网地址或公网地址，留空表示与网页同源。
    </div>
    <div class="set-row" style="flex-direction:column;align-items:stretch;gap:8px">
      <input id="serverInput" placeholder="http://192.168.1.10:8000"
        value="${esc(API)}"
        style="width:100%;padding:12px;border-radius:10px;border:1px solid rgba(0,0,0,.12);
               background:#fff;outline:none;font-size:14px" />
      <div style="display:flex;gap:10px">
        <div class="btn" style="flex:1" onclick="saveServer()">保存并重连</div>
        <div class="btn ghost" style="flex:0 0 90px" onclick="testServer()">测试</div>
      </div>
      <div id="serverMsg" style="font-size:13px;color:#8a8175;min-height:20px"></div>
    </div>`);
}

async function redeem() {
  const code = ($('#cardInput').value || '').trim().toUpperCase();
  const box = $('#cardMsg');
  if (!code) { box.textContent = '请输入卡密'; return; }
  box.style.color = '#8a8175';
  box.textContent = '验证中…';
  try {
    const r = await api('/api/unlock', {
      method: 'POST',
      body: JSON.stringify({ code }),
    });
    box.style.color = '#2e7d32';
    box.textContent = r.permanent
      ? '解锁成功 · 永久有效'
      : `解锁成功 · 有效期至 ${(r.expire_at || '').slice(0, 10)}`;
    await refreshUnlock();
    setTimeout(async () => { closeSheet(); await renderStore(); toast('成人区已解锁'); }, 1200);
  } catch (e) {
    box.style.color = '#b4472e';
    box.textContent = e.message.replace(/^\d+\s*/, '').replace(/^\{.*"detail":"?/, '').replace(/"?\}?$/, '');
  }
}

async function testServer() {
  const url = ($('#serverInput').value || '').trim().replace(/\/$/, '');
  const box = $('#serverMsg');
  box.textContent = '连接中…';
  try {
    const r = await fetch(url + '/api/health', { cache: 'no-store' });
    const j = await r.json();
    box.textContent = j.ok ? '连接成功 ✓' : '响应异常';
    box.style.color = j.ok ? '#2e7d32' : '#b4472e';
  } catch (e) {
    box.textContent = '连不上：' + e.message;
    box.style.color = '#b4472e';
  }
}

function saveServer() {
  const url = ($('#serverInput').value || '').trim().replace(/\/$/, '');
  localStorage.setItem('md.server', url);
  API = url;
  token = '';
  localStorage.removeItem('md.token');
  closeSheet();
  toast('已保存，重新加载…');
  setTimeout(() => location.reload(), 700);
}

/* ═══════════════════════════════════════════════════════════
   AI 共读
   ═══════════════════════════════════════════════════════════ */
function toggleAI() {
  $('#aiPanel').classList.toggle('show');
}

async function askAI() {
  const q = $('#aiInput').value.trim();
  if (!q) return;
  const out = $('#aiOut');
  out.textContent += (out.textContent ? '\n\n' : '') + '你：' + q + '\n\nAI：';
  $('#aiInput').value = '';
  $('#aiSend').disabled = true;

  try {
    const r = await fetch(API + '/api/ai/ask', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: 'Bearer ' + token,
      },
      body: JSON.stringify({
        book_id: R.bookId, chapter_idx: R.chapterIdx,
        persona: $('#aiPersona').value, question: q, stream: true,
      }),
    });
    if (!r.ok) throw new Error(await r.text());
    const reader = r.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split('\n\n');
      buf = parts.pop();
      for (const p of parts) {
        const line = p.trim();
        if (!line.startsWith('data:')) continue;
        const data = line.slice(5).trim();
        if (data === '[DONE]') continue;
        try {
          const obj = JSON.parse(data);
          const piece = obj.choices?.[0]?.delta?.content || '';
          if (piece) {
            out.textContent += piece;
            out.scrollTop = out.scrollHeight;
          }
        } catch (_) { /* 半包，跳过 */ }
      }
    }
  } catch (e) {
    out.textContent += '\n[出错] ' + e.message;
  } finally {
    $('#aiSend').disabled = false;
  }
}

/* ═══════════════════════════════════════════════════════════
   工具
   ═══════════════════════════════════════════════════════════ */
function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;',
      '"': '&quot;', "'": '&#39;' }[c]));
}

let resizeTimer = null;
window.addEventListener('resize', () => {
  if (!$('#view-reader').classList.contains('active') || !R.chapter) return;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    const off = currentOffset();
    resizeCanvas();
    R.pages = paginate(R.chapter.content, R.chapter.title);
    R.pageIdx = pageForOffset(off);
    refreshOffscreens();
    drawStatic();
    updateHud();
  }, 150);
});

/* ───────── 启动 ───────── */
(async function boot() {
  applyTheme();

  // PWA：注册 service worker（离线可读已看过的章节）
  if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});
  }

  // App 里没有同源后端时，探测可用的服务器入口
  if (!API) {
    const found = await probeApi();
    if (found) API = found;
  }

  await ensureLogin();
  await refreshUnlock();
  try {
    await renderStore();
  } catch (e) {
    // 手机连不上后端时给出提示，而不是白屏
    document.querySelector('.store-body').innerHTML = `
      <div style="padding:40px 20px;text-align:center;color:#8a8175;line-height:2">
        <div style="font-size:15px;color:#b4472e">连不上服务器</div>
        <div style="font-size:13px;margin-top:8px">${esc(API || location.origin)}</div>
        <div class="btn" style="margin-top:20px" onclick="openServer()">设置服务器地址</div>
      </div>`;
  }
})();

Object.assign(window, {
  go, openBook, addShelf, startReading, closeReader, pickCat,
  openToc, openSettings, closeSheet, jumpTo, cycleTheme,
  cycleTurnMode, bookmark, setOpt, setFont, toggleAI, askAI,
  openServer, testServer, saveServer, redeem, refreshUnlock,
});

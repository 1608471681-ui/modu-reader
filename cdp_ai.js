/** 线上 AI 面板测试：进阅读器 → 打开 AI → 提问 → 抓流式输出 → 截图 */
const fs = require('fs');
const PORT = process.argv[2] || '9333';
const BASE = process.argv[3] || 'https://modu.42.121.17.239.sslip.io/';
const BOOK = Number(process.argv[4] || 10);
const OUT = 'shots/';

let ws, id = 0; const pend = new Map();
const send = (m, p = {}) => { const i = ++id; ws.send(JSON.stringify({ id: i, method: m, params: p }));
  return new Promise((res, rej) => { pend.set(i, { res, rej }); setTimeout(() => { if (pend.has(i)) { pend.delete(i); rej(new Error('to ' + m)); } }, 60000); }); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find(t => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise(r => { ws.onopen = r; });
  ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { const { res, rej } = pend.get(m.id); pend.delete(m.id); m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); } };

  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 393, height: 852, deviceScaleFactor: 3, mobile: true });

  const ev = async (expr) => {
    const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 300));
    return r.result.value;
  };
  const shot = async (n) => {
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(OUT + n, Buffer.from(data, 'base64'));
    console.log('  saved', n);
  };

  await send('Page.navigate', { url: BASE });
  await sleep(4500);
  await ev(`startReading(${BOOK}, 1, 0)`);
  await sleep(2200);

  console.log('open AI panel...');
  await ev('toggleAI()');
  await sleep(600);

  // 选「剧情解读」，问一个需要结合正文回答的问题
  await ev(`document.querySelector('#aiPersona').value = 'critic'`);
  await ev(`document.querySelector('#aiInput').value = '陈默这个人物立住了吗？结合本章细节说，三句话。'`);
  await ev('askAI()');

  // 等流式输出
  let last = '', stable = 0;
  for (let i = 0; i < 90; i++) {
    await sleep(500);
    const t = await ev(`document.querySelector('#aiOut').textContent`);
    if (t.length === last.length) { stable++; if (stable > 4) break; } else { stable = 0; }
    last = t;
  }
  console.log('  output chars:', last.length);
  console.log('  ---');
  console.log(last.slice(0, 500));
  console.log('  ---');
  await shot('15-online-ai.png');

  // 再来一个「续写」
  await ev(`document.querySelector('#aiPersona').value = 'novel-writer'`);
  await ev(`document.querySelector('#aiInput').value = '接着第一章结尾往下写两百字，陈默在录音里听见第三个人的呼吸。'`);
  await ev('askAI()');
  last = ''; stable = 0;
  for (let i = 0; i < 90; i++) {
    await sleep(500);
    const t = await ev(`document.querySelector('#aiOut').textContent`);
    if (t.length === last.length) { stable++; if (stable > 4) break; } else { stable = 0; }
    last = t;
  }
  console.log('  continue chars:', last.length);
  await shot('16-online-ai-write.png');

  process.exit(0);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

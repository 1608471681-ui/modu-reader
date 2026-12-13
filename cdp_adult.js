/** 验证成人区开关：默认隐藏 → 开启 → 可见 → 可读 */
const fs = require('fs');
const PORT = process.argv[2] || '9333';
const BASE = process.argv[3] || 'https://modu.42.121.17.239.sslip.io/';
const OUT = 'shots/';

let ws, id = 0; const pend = new Map();
const send = (m, p = {}) => { const i = ++id; ws.send(JSON.stringify({ id: i, method: m, params: p }));
  return new Promise((res, rej) => { pend.set(i, { res, rej }); setTimeout(() => { if (pend.has(i)) { pend.delete(i); rej(new Error('to ' + m)); } }, 40000); }); };
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

(async () => {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find(t => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise(r => { ws.onopen = r; });

  let autoAccept = true;
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) {
      const { res, rej } = pend.get(m.id); pend.delete(m.id);
      m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result);
    }
    // 自动确认年龄弹窗
    if (m.method === 'Page.javascriptDialogOpening' && autoAccept) {
      send('Page.handleJavaScriptDialog', { accept: true });
    }
  };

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
  await sleep(5000);

  console.log('初始状态（应看不到《茧》）');
  const before = await ev(`JSON.stringify([...document.querySelectorAll('.rank-meta .t')].map(e=>e.textContent.trim()))`);
  console.log('  ranking:', before);
  await shot('20-adult-off.png');

  console.log('打开设置，开启成人区');
  await ev('openServer()');
  await sleep(500);
  await shot('21-settings.png');
  await ev('toggleAdult()');
  await sleep(2500);

  const after = await ev(`JSON.stringify([...document.querySelectorAll('.rank-meta .t')].map(e=>e.textContent.trim()))`);
  console.log('  ranking:', after);
  await shot('22-adult-on.png');

  console.log('打开《茧》阅读');
  await ev('openBook(12)');
  await sleep(1800);
  await ev('startReading(12, 2, 0)');
  await sleep(2500);
  const st = await ev(`JSON.stringify({ch:R.chapter.title,pages:R.pages.length})`);
  console.log('  reader:', st);
  await shot('23-adult-read.png');

  process.exit(0);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

/** 线上验证：iPhone 视口打开公网站点 → 进阅读器 → 翻页 → 截图 */
const fs = require('fs');
const PORT = process.argv[2] || '9333';
const BASE = process.argv[3] || 'http://modu.42.121.17.239.sslip.io/';
const BOOK_ID = Number(process.argv[4] || 1);
const OUT = 'shots/';

let ws, msgId = 0;
const pending = new Map();
const send = (method, params = {}) => {
  const id = ++msgId;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((res, rej) => {
    pending.set(id, { res, rej });
    setTimeout(() => { if (pending.has(id)) { pending.delete(id); rej(new Error('timeout ' + method)); } }, 40000);
  });
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find((t) => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => { ws.onopen = r; });
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const { res, rej } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result);
    }
  };

  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', {
    width: 393, height: 852, deviceScaleFactor: 3, mobile: true,
  });
  await send('Emulation.setUserAgentOverride', {
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
  });

  const shot = async (n) => {
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(OUT + n, Buffer.from(data, 'base64'));
    console.log('  saved', n);
  };
  const ev = async (expr) => {
    const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 260));
    return r.result.value;
  };

  console.log('open', BASE);
  await send('Page.navigate', { url: BASE });
  await sleep(5000);
  console.log('  title:', await ev('document.title'));
  console.log('  manifest:', await ev(`(document.querySelector('link[rel=manifest]')||{}).href`));
  await shot('10-online-store.png');

  const sw = await ev(`navigator.serviceWorker.getRegistrations().then(r=>r.length)`);
  console.log('  service workers:', sw);

  console.log('open book', BOOK_ID, '...');
  await ev(`openBook(${BOOK_ID})`);
  await sleep(1800);
  await shot('11-online-book.png');

  console.log('enter reader...');
  await ev(`startReading(${BOOK_ID}, 1, 0)`);
  await sleep(2500);
  console.log('  state:', await ev(`JSON.stringify({ch:R.chapter.title,pages:R.pages.length,w:CW,h:CH})`));
  await shot('12-online-reader.png');

  // 仿真翻页拖拽
  const box = JSON.parse(await ev(`(()=>{const b=document.querySelector('#readerCanvas').getBoundingClientRect();return JSON.stringify([b.x,b.y,b.width,b.height])})()`));
  const sx = box[0] + box[2] - 10, sy = box[1] + box[3] - 10;
  const ex = box[0] + box[2] * 0.35, ey = box[1] + box[3] * 0.45;
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: sx, y: sy, button: 'left', buttons: 1, clickCount: 1 });
  for (let i = 1; i <= 12; i++) {
    await send('Input.dispatchMouseEvent', {
      type: 'mouseMoved', button: 'left', buttons: 1,
      x: sx + (ex - sx) * i / 12, y: sy + (ey - sy) * i / 12,
    });
    await sleep(30);
  }
  await sleep(250);
  await shot('13-online-curl.png');

  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: ex, y: ey, button: 'left', buttons: 0 });
  await sleep(800);
  await shot('14-online-after.png');

  console.log('done');
  ws.close();
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });

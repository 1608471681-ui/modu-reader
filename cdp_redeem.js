/** 用户端：卡密兑换流程 */
const fs = require('fs');
const PORT = process.argv[2] || '9333';
const BASE = process.argv[3] || 'https://modu.42.121.17.239.sslip.io';
const CODE = process.argv[4] || '';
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
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { const { res, rej } = pend.get(m.id); pend.delete(m.id);
      m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); }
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

  await send('Page.navigate', { url: BASE + '/' });
  await sleep(5000);

  console.log('未解锁状态的书城：');
  console.log('  ', await ev(`JSON.stringify([...document.querySelectorAll('.rank-meta .t')].map(e=>e.textContent.trim()))`));
  await shot('40-locked-store.png');

  console.log('打开设置（卡密输入）');
  await ev('openServer()');
  await sleep(1200);
  await shot('41-card-input.png');

  if (CODE) {
    console.log('输入卡密:', CODE);
    await ev(`document.querySelector('#cardInput').value='${CODE}'; redeem()`);
    await sleep(2500);
    await shot('42-card-ok.png');
    await sleep(2000);
    console.log('解锁后的书城：');
    console.log('  ', await ev(`JSON.stringify([...document.querySelectorAll('.rank-meta .t')].map(e=>e.textContent.trim()))`));
    await shot('43-unlocked-store.png');
  }
  process.exit(0);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

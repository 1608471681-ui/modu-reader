/** 后台界面截图 */
const fs = require('fs');
const PORT = process.argv[2] || '9333';
const BASE = process.argv[3] || 'https://modu.42.121.17.239.sslip.io';
const USER = process.argv[4] || 'admin';
const PASS = process.argv[5] || '';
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
    if (m.method === 'Page.javascriptDialogOpening') send('Page.handleJavaScriptDialog', { accept: true });
  };
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1.5, mobile: false });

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

  await send('Page.navigate', { url: BASE + '/admin/' });
  await sleep(2500);
  await shot('30-admin-login.png');

  console.log('login...');
  await ev(`document.querySelector('#u').value='${USER}';document.querySelector('#p').value='${PASS}';doLogin({preventDefault(){}})`);
  await sleep(2500);
  await shot('31-admin-dash.png');

  console.log('cards page...');
  await ev(`document.querySelector('aside nav a[data-page="cards"]').click()`);
  await sleep(1500);
  await shot('32-admin-cards.png');

  console.log('gen modal...');
  await ev('openGen()');
  await sleep(500);
  await shot('33-admin-gen.png');

  console.log('users page...');
  await ev('closeModal();document.querySelector(\'aside nav a[data-page="users"]\').click()');
  await sleep(1500);
  await shot('34-admin-users.png');

  console.log('reads page...');
  await ev(`document.querySelector('aside nav a[data-page="reads"]').click()`);
  await sleep(1200);
  await shot('35-admin-reads.png');

  process.exit(0);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

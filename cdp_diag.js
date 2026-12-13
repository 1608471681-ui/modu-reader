const PORT = process.argv[2] || '9333';
const URL_ = process.argv[3];
let ws, id = 0; const pend = new Map();
const send = (m, p = {}) => { const i = ++id; ws.send(JSON.stringify({ id: i, method: m, params: p }));
  return new Promise((res, rej) => { pend.set(i, { res, rej }); setTimeout(() => { if (pend.has(i)) { pend.delete(i); rej(new Error('to ' + m)); } }, 25000); }); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find(t => t.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise(r => { ws.onopen = r; });
  ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { const { res, rej } = pend.get(m.id); pend.delete(m.id); m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); } };
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');

  const fails = [];
  ws.addEventListener('message', (e) => {
    const m = JSON.parse(e.data);
    if (m.method === 'Network.loadingFailed') fails.push(m.params);
    if (m.method === 'Network.requestWillBeSent') console.log('  ->', m.params.request.method, m.params.request.url.slice(0, 100));
  });

  await send('Page.navigate', { url: URL_ });
  await sleep(4000);
  const r = await send('Runtime.evaluate', { expression: `JSON.stringify({href:location.href,title:document.title,len:document.documentElement.outerHTML.length,head:document.documentElement.outerHTML.slice(0,300), err:(document.body||{}).innerText})`, returnByValue: true });
  console.log(r.result.value);
  console.log('failed count:', fails.length);
  fails.slice(0, 5).forEach(f => console.log('  FAIL', f.errorText, f.blockedReason || '', f.type));
  process.exit(0);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });

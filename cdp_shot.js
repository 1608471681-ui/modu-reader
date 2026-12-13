/**
 * 用 CDP 驱动 Edge 验证阅读器：进入阅读页 → 截图 → 模拟拖拽翻页 → 截图。
 * 用法：node cdp_shot.js <port>
 */
const PORT = process.argv[2] || '9333';
const BASE = 'http://127.0.0.1:8000/';
const OUT = 'shots/';

const fs = require('fs');

let ws, msgId = 0;
const pending = new Map();

function send(method, params = {}) {
  const id = ++msgId;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((res, rej) => {
    pending.set(id, { res, rej });
    setTimeout(() => {
      if (pending.has(id)) { pending.delete(id); rej(new Error('timeout ' + method)); }
    }, 30000);
  });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function shot(name) {
  const { data } = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(OUT + name, Buffer.from(data, 'base64'));
  console.log('  saved', name);
}

async function mouse(type, x, y, buttons = 1) {
  await send('Input.dispatchMouseEvent', {
    type, x, y, button: 'left', buttons,
    clickCount: type === 'mousePressed' ? 1 : 0,
    pointerType: 'mouse',
  });
}

(async () => {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find((t) => t.type === 'page');
  if (!page) throw new Error('no page target');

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

  // 强制手机视口，headless 的 --window-size 不作用于页面布局
  await send('Emulation.setDeviceMetricsOverride', {
    width: 420, height: 880, deviceScaleFactor: 2, mobile: true,
  });

  console.log('navigate...');
  await send('Page.navigate', { url: BASE });
  await sleep(3500);

  const evalJs = async (expr) => {
    const r = await send('Runtime.evaluate', {
      expression: expr, awaitPromise: true, returnByValue: true,
    });
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 300));
    return r.result.value;
  };

  console.log('enter reader...');
  await evalJs('startReading(1, 3, 0)');
  await sleep(2500);
  await evalJs('resizeCanvas(); repaginateAndRestore();');
  await sleep(300);

  const info = await evalJs(`JSON.stringify({
    pages: R.pages.length, idx: R.pageIdx, chapter: R.chapter.title,
    lines: R.pages[0].lines.length, cw: CW, ch: CH,
    canvasBox: (()=>{const b=document.querySelector('#readerCanvas').getBoundingClientRect();
      return [b.x,b.y,b.width,b.height];})()
  })`);
  console.log('  reader state:', info);
  const box = JSON.parse(info).canvasBox;

  await shot('02-reader.png');

  // 呼出菜单
  await evalJs(`document.querySelector('#readerHud').classList.add('show')`);
  await sleep(400);
  await shot('03-hud.png');
  await evalJs(`document.querySelector('#readerHud').classList.remove('show')`);

  // 拖拽翻页（仿真）：从右下角往左上拖
  console.log('drag to curl...');
  const sx = box[0] + box[2] - 12;
  const sy = box[1] + box[3] - 12;
  const steps = 14;
  const dx = (sx - (box[0] + box[2] * 0.30)) / steps;
  const dy = (sy - (box[1] + box[3] * 0.42)) / steps;

  await mouse('mousePressed', sx, sy);
  for (let i = 1; i <= steps; i++) {
    await mouse('mouseMoved', sx - dx * i, sy - dy * i);
    await sleep(30);
  }
  await sleep(250);
  await shot('04-curl.png');

  // 松手完成翻页
  await mouse('mouseReleased', sx - dx * steps, sy - dy * steps, 0);
  await sleep(900);
  await shot('05-after-turn.png');

  // 设置面板
  await evalJs(`openSettings()`);
  await sleep(500);
  await shot('06-settings.png');
  await evalJs(`closeSheet()`);

  // 目录
  await evalJs(`openToc()`);
  await sleep(500);
  await shot('07-toc.png');
  await evalJs(`closeSheet()`);

  // AI 面板
  await evalJs(`toggleAI()`);
  await evalJs(`document.querySelector('#aiInput').value='接着这一章的结尾写 300 字'; askAI()`);
  await sleep(4000);
  await shot('08-ai.png');

  console.log('done');
  ws.close();
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });

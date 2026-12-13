/* 墨读后台 */
const $ = (s) => document.querySelector(s);
let token = localStorage.getItem('md.admin') || '';

/* ───────── API ───────── */
async function api(path, opt = {}) {
  const headers = Object.assign({ 'Content-Type': 'application/json' }, opt.headers || {});
  if (token) headers.Authorization = 'Bearer ' + token;
  const r = await fetch(path, Object.assign({}, opt, { headers }));
  if (r.status === 401) { logout(); throw new Error('登录已失效'); }
  if (!r.ok) {
    const t = await r.text();
    try { throw new Error(JSON.parse(t).detail || t); } catch (_) { throw new Error(t); }
  }
  return r.json();
}

/* ───────── 登录 ───────── */
async function doLogin(e) {
  e.preventDefault();
  $('#loginErr').textContent = '';
  try {
    const r = await api('/api/admin/login', {
      method: 'POST',
      body: JSON.stringify({ username: $('#u').value.trim(), password: $('#p').value }),
    });
    token = r.token;
    localStorage.setItem('md.admin', token);
    enter(r.username);
  } catch (err) {
    $('#loginErr').textContent = err.message;
  }
}

function enter(username) {
  $('#login').style.display = 'none';
  $('#app').classList.add('on');
  $('#who').textContent = username || 'admin';
  loadDash();
}

function logout() {
  token = '';
  localStorage.removeItem('md.admin');
  $('#app').classList.remove('on');
  $('#login').style.display = 'flex';
}

/* ───────── 导航 ───────── */
document.querySelectorAll('aside nav a').forEach((a) => {
  a.onclick = (e) => {
    e.preventDefault();
    document.querySelectorAll('aside nav a').forEach((x) => x.classList.remove('on'));
    a.classList.add('on');
    document.querySelectorAll('.page').forEach((p) => p.classList.remove('on'));
    $('#page-' + a.dataset.page).classList.add('on');
    const map = { cards: loadCards, users: loadUsers, reads: loadReads, ai: loadAi };
    (map[a.dataset.page] || loadDash)();
  };
});

/* ───────── 概览 ───────── */
async function loadDash() {
  const s = await api('/api/admin/stats');
  $('#ts').textContent = new Date().toLocaleTimeString();

  const cards = [
    ['总用户', s.users.total, `今日 +${s.users.new_today} · 活跃 ${s.users.active_today}`],
    ['已解锁成人区', s.unlocked_users, '持有有效卡密', 'green'],
    ['书籍', s.books.total, `成人区 ${s.books.adult} 本`],
    ['章节', s.books.chapters, `${(s.books.words / 10000).toFixed(1)} 万字`],
    ['书架收藏', s.shelf, '条'],
    ['AI 调用', s.ai.total, `今日 ${s.ai.today} 次`, 'accent'],
    ['卡密总数', s.cards.total, `未用 ${s.cards.unused} · 已用 ${s.cards.used}`],
  ];
  $('#statCards').innerHTML = cards.map(([k, v, d, cls]) => `
    <div class="card">
      <div class="k">${k}</div>
      <div class="v ${cls || ''}">${v}</div>
      <div class="d">${d || ''}</div>
    </div>`).join('');

  const max = Math.max(1, ...s.trend.map((t) => Math.max(t.reads, t.users)));
  $('#chart').innerHTML = s.trend.map((t) => `
    <div class="bar-wrap">
      <div class="bar" style="height:${Math.max(2, (t.reads / max) * 90)}px"
           title="${t.date} 阅读 ${t.reads} / 新增 ${t.users}"></div>
      <div class="lbl">${t.date}</div>
    </div>`).join('');
}

/* ───────── 卡密 ───────── */
async function loadCards() {
  const q = $('#cardQ').value.trim();
  const st = $('#cardStatus').value;
  const r = await api(`/api/admin/cards?q=${encodeURIComponent(q)}&status=${st}&size=100`);
  $('#cardTotal').textContent = `共 ${r.total} 条`;

  const kindName = { trial: '试用', week: '周卡', month: '月卡',
                     quarter: '季卡', year: '年卡', forever: '永久' };
  const stTag = { active: '<span class="tag ok">未使用</span>',
                  used: '<span class="tag off">已用完</span>',
                  disabled: '<span class="tag off">已作废</span>' };

  $('#cardBody').innerHTML = r.items.length ? r.items.map((c) => `
    <tr>
      <td class="code">${c.code}</td>
      <td>${kindName[c.kind] || c.kind}</td>
      <td>${c.days === 0 ? '永久' : c.days + ' 天'}</td>
      <td>${c.used_count}/${c.max_uses}</td>
      <td>${stTag[c.status] || c.status}</td>
      <td class="muted">${c.batch || '-'}</td>
      <td class="muted">${esc(c.note) || '-'}</td>
      <td class="muted">${c.created_at.slice(0, 16).replace('T', ' ')}</td>
      <td>
        <button class="btn ghost sm" onclick="copyCode('${c.code}')">复制</button>
        ${c.status === 'active'
          ? `<button class="btn ghost sm" onclick="setCard(${c.id},'disabled')">作废</button>`
          : `<button class="btn ghost sm" onclick="setCard(${c.id},'active')">恢复</button>`}
      </td>
    </tr>`).join('') : '<tr><td colspan="9" class="empty">还没有卡密，点「批量生成」</td></tr>';
}

function openGen() { $('#modal').classList.add('on'); $('#genResult').innerHTML = ''; }
function closeModal() { $('#modal').classList.remove('on'); }

async function doGen() {
  const body = {
    count: Number($('#genCount').value) || 10,
    kind: $('#genKind').value,
    max_uses: Number($('#genUses').value) || 1,
    prefix: $('#genPrefix').value.trim(),
    note: $('#genNote').value.trim(),
  };
  $('#genResult').innerHTML = '<div class="muted" style="margin-top:12px">生成中…</div>';
  try {
    const r = await api('/api/admin/cards', { method: 'POST', body: JSON.stringify(body) });
    $('#genResult').innerHTML = `
      <div class="muted" style="margin-top:14px">已生成 ${r.count} 个（批次 ${r.batch}，${r.days === 0 ? '永久' : r.days + ' 天'}）</div>
      <div class="code-list" id="genList">${r.codes.join('\n')}</div>
      <div class="modal-actions">
        <button class="btn ghost" onclick="copyGen()">全部复制</button>
        <button class="btn" onclick="closeModal();loadCards()">完成</button>
      </div>`;
  } catch (e) {
    $('#genResult').innerHTML = `<div class="login-err">${e.message}</div>`;
  }
}

function copyGen() {
  const t = $('#genList').textContent;
  navigator.clipboard.writeText(t).then(() => alert('已复制 ' + t.split('\n').length + ' 个卡密'));
}

function copyCode(c) {
  navigator.clipboard.writeText(c).then(() => {
    const t = document.createElement('div');
    t.textContent = '已复制 ' + c;
    t.style.cssText = 'position:fixed;left:50%;top:20px;transform:translateX(-50%);' +
      'background:#4c9a6a;color:#fff;padding:8px 16px;border-radius:8px;z-index:99';
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 1200);
  });
}

async function setCard(id, status) {
  await api(`/api/admin/cards/${id}/status?status=${status}`, { method: 'POST' });
  loadCards();
}

function exportCards() {
  const a = document.createElement('a');
  a.href = '/api/admin/cards/export';
  a.onclick = async (e) => {
    e.preventDefault();
    const r = await fetch(a.href, { headers: { Authorization: 'Bearer ' + token } });
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'cards.csv';
    link.click();
    URL.revokeObjectURL(url);
  };
  a.click();
}

/* ───────── 用户 ───────── */
async function loadUsers() {
  const q = $('#userQ').value.trim();
  const r = await api(`/api/admin/users?q=${encodeURIComponent(q)}&size=100`);
  $('#userTotal').textContent = `共 ${r.total} 人`;
  $('#userBody').innerHTML = r.items.length ? r.items.map((u) => `
    <tr>
      <td class="muted">${u.id}</td>
      <td>${esc(u.email)}</td>
      <td>${esc(u.nickname)}</td>
      <td>${u.unlocked ? '<span class="tag r18">已解锁</span>' : '<span class="tag off">未解锁</span>'}</td>
      <td class="muted">${u.permanent ? '永久' : (u.expire_at ? u.expire_at.slice(0, 10) : '-')}</td>
      <td>${u.books_read}</td>
      <td>${u.ai_calls}</td>
      <td class="muted">${u.created_at.slice(0, 10)}</td>
      <td>
        <button class="btn ghost sm" onclick="unlockUser(${u.id},30)">+30天</button>
        ${u.unlocked ? `<button class="btn ghost sm" onclick="lockUser(${u.id})">取消</button>` : ''}
      </td>
    </tr>`).join('') : '<tr><td colspan="9" class="empty">没有用户</td></tr>';
}

async function unlockUser(uid, days) {
  await api(`/api/admin/users/${uid}/unlock`, {
    method: 'POST', body: JSON.stringify({ days }),
  });
  loadUsers();
}

async function lockUser(uid) {
  await api(`/api/admin/users/${uid}`, { method: 'DELETE' });
  loadUsers();
}

/* ───────── 阅读 / AI ───────── */
async function loadReads() {
  const r = await api('/api/admin/reads?limit=100');
  $('#readBody').innerHTML = r.length ? r.map((x) => `
    <tr>
      <td>${esc(x.user)}</td><td>${esc(x.book)}</td>
      <td>第 ${x.chapter_idx} 章</td><td>${x.percent}%</td>
      <td class="muted">${x.updated_at.slice(0, 16).replace('T', ' ')}</td>
    </tr>`).join('') : '<tr><td colspan="5" class="empty">暂无记录</td></tr>';
}

async function loadAi() {
  const r = await api('/api/admin/ai-logs?limit=100');
  $('#aiBody').innerHTML = r.length ? r.map((x) => `
    <tr>
      <td>${esc(x.user)}</td><td>${x.persona}</td>
      <td>${x.q_chars}</td><td>${x.a_chars}</td>
      <td>${x.ms} ms</td>
      <td class="muted">${x.created_at.slice(0, 16).replace('T', ' ')}</td>
    </tr>`).join('') : '<tr><td colspan="6" class="empty">暂无记录</td></tr>';
}

/* ───────── 工具 ───────── */
function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* ───────── 启动 ───────── */
(async function boot() {
  if (!token) return;
  try {
    const me = await api('/api/admin/me');
    enter(me.username);
  } catch (_) { logout(); }
})();

window.doLogin = doLogin;
window.logout = logout;
window.openGen = openGen;
window.closeModal = closeModal;
window.doGen = doGen;
window.copyGen = copyGen;
window.copyCode = copyCode;
window.setCard = setCard;
window.exportCards = exportCards;
window.unlockUser = unlockUser;
window.lockUser = lockUser;

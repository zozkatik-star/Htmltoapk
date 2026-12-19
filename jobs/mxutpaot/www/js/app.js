// ============================================================================
// CodeLine AI — الواجهة: الشات، التسجيل الصوتي، الصور/الفيديو، السجل، لوحة الأدمن المخفية
// ============================================================================
import * as Cloud from './firebase-config.js';
import { askAI, getLocalKeys, setLocalKeys, friendlyError } from './ai-router.js';

// الكلمة السرية التي تفتح لوحة الأدمن عند إرسالها في الشات (لا تُرسل للذكاء الاصطناعي ولا تُحفظ)
const ADMIN_WORD = 'code_line.2011mxa3607';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);

const S = {
  cloud: false,
  user: null,           // {uid,email,name,avatar} للمسجّلين فقط
  chats: [],
  currentId: null,
  pending: [],          // مرفقات قبل الإرسال
  sending: false,
  pickedAvatar: null,
  adminOk: false
};

// ============================================================ أيقونات من مجلد images/
function hydrateIcon(img) {
  const n = img.dataset.icon, fb = img.dataset.fallback;
  const list = [`${n}.png`, `${n}.svg`, ...(fb ? [`${fb}.png`, `${fb}.svg`] : [])];
  let i = 0;
  img.onerror = () => {
    i++;
    if (i < list.length) img.src = 'images/' + list[i];
    else { img.onerror = null; img.style.visibility = 'hidden'; }
  };
  img.src = 'images/' + list[0];
}
const hydrate = root => $$('img[data-icon]', root).forEach(hydrateIcon);
const iconImg = (name, cls = '', fallback = '') =>
  `<img data-icon="${name}" ${fallback ? `data-fallback="${fallback}"` : ''} class="${cls}" alt="">`;

// ============================================================ أدوات الواجهة
let toastT;
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 2600);
}

function dialog({ title, message = '', input = null, ok = 'موافق', cancel = 'إلغاء', danger = false }) {
  return new Promise(resolve => {
    const d = $('#dialog');
    d.innerHTML = `<div class="modal-card"><h3>${esc(title)}</h3>${message ? `<p>${esc(message)}</p>` : ''}
      ${input !== null ? `<label class="field"><input id="dlg-in" value="${esc(input)}"></label>` : ''}
      <div class="modal-actions"><button class="btn-primary ${danger ? 'danger' : ''}" id="dlg-ok">${esc(ok)}</button>
      <button class="btn-ghost" id="dlg-cancel">${esc(cancel)}</button></div></div>`;
    d.classList.remove('hidden');
    const inp = $('#dlg-in', d);
    if (inp) { inp.focus(); inp.select(); }
    const done = v => { d.classList.add('hidden'); d.innerHTML = ''; resolve(v); };
    $('#dlg-ok', d).onclick = () => done(inp ? inp.value.trim() : true);
    $('#dlg-cancel', d).onclick = () => done(null);
    d.onclick = e => { if (e.target === d) done(null); };
    if (inp) inp.onkeydown = e => { if (e.key === 'Enter') done(inp.value.trim()); };
  });
}

function copyText(text) {
  if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text);
  const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta);
  ta.select(); document.execCommand('copy'); ta.remove(); return Promise.resolve();
}

const fileToDataURL = f => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsDataURL(f); });
const dataURLtoB64 = u => u.slice(u.indexOf(',') + 1);

function resizeImage(file, max, quality = 0.85) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      resolve(c.toDataURL('image/jpeg', quality));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('bad image')); };
    img.src = url;
  });
}

// ============================================================ أفاتارات جاهزة
const PRESETS = [['#7c5cff', '#22d3ee', '⚡'], ['#ff5d7a', '#ffb86b', '🔥'], ['#34d399', '#22d3ee', '🌿'], ['#f59e0b', '#ef4444', '🦊'],
  ['#6366f1', '#ec4899', '🚀'], ['#0ea5e9', '#6366f1', '🐬'], ['#10b981', '#84cc16', '🐸'], ['#a855f7', '#3b82f6', '🦄']];
function presetAvatar([a, b, g]) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="100" height="100" fill="url(#g)"/><text x="50" y="66" font-size="48" text-anchor="middle">${g}</text></svg>`;
  return 'data:image/svg+xml;utf8,' + encodeURIComponent(svg);
}
function avatarEl(a, cls = '') {
  const i = document.createElement('img'); i.alt = ''; if (cls) i.className = cls;
  const s = safeAvatar(a);
  if (s) i.src = s; else { i.dataset.icon = 'default-avatar'; hydrateIcon(i); }
  return i;
}
const safeAvatar = a => (typeof a === 'string' && a.startsWith('data:image/')) ? a : null;

// ============================================================ Markdown
function renderMD(text) {
  const box = document.createElement('div');
  box.className = 'md'; box.dir = 'auto';
  if (window.marked && window.DOMPurify) {
    box.innerHTML = DOMPurify.sanitize(marked.parse(text || '', { gfm: true, breaks: true }));
  } else {
    box.innerHTML = esc(text).replace(/\n/g, '<br>');
  }
  $$('a', box).forEach(a => { a.target = '_blank'; a.rel = 'noopener noreferrer'; });
  $$('pre', box).forEach(pre => {
    const code = pre.querySelector('code') || pre;
    const lang = (code.className.match(/language-([\w+#-]+)/) || [])[1] || 'code';
    if (window.hljs) { try { hljs.highlightElement(code); } catch { /* ignore */ } }
    const wrap = document.createElement('div'); wrap.className = 'code-block'; wrap.dir = 'ltr';
    const head = document.createElement('div'); head.className = 'code-head';
    head.innerHTML = `<span>${esc(lang)}</span><button type="button">نسخ</button>`;
    head.querySelector('button').onclick = async e => {
      await copyText(code.innerText); e.target.textContent = 'تم النسخ ✓';
      setTimeout(() => (e.target.textContent = 'نسخ'), 1500);
    };
    pre.replaceWith(wrap); wrap.append(head, pre);
  });
  return box;
}

// ============================================================ التخزين
const isReg = () => !!S.user?.uid;
const cacheKey = () => isReg() ? 'cl_cache_' + S.user.uid : 'cl_chats_guest';
const saveTimers = {};

function slim(chat) {
  return { id: chat.id, title: chat.title, createdAt: chat.createdAt, updatedAt: chat.updatedAt,
    messages: chat.messages.slice(-200).map(m => ({ role: m.role, content: m.content, ts: m.ts, ...(m.media ? { media: m.media.map(x => ({ type: x.type, name: x.name })) } : {}) })) };
}
function persistLocal() {
  try { localStorage.setItem(cacheKey(), JSON.stringify(S.chats.map(slim))); } catch { /* quota */ }
}
function persist(chat) {
  persistLocal();
  if (!isReg()) return;
  clearTimeout(saveTimers[chat.id]);
  saveTimers[chat.id] = setTimeout(() => Cloud.saveChat(S.user.uid, chat).catch(e => console.warn('save failed', e)), 500);
}
async function loadChats() {
  let local = [];
  try { local = JSON.parse(localStorage.getItem(cacheKey()) || '[]'); } catch { /* ignore */ }
  if (isReg()) {
    try { S.chats = await Cloud.loadChats(S.user.uid); persistLocal(); }
    catch (e) { console.warn(e); S.chats = local; }
  } else S.chats = local;
  S.chats.sort((a, b) => b.updatedAt - a.updatedAt);
}
const curChat = () => S.chats.find(c => c.id === S.currentId) || null;

// ============================================================ الشاشات
function showScreen(name) {
  $('#login-screen').classList.toggle('hidden', name !== 'login');
  $('#chat-screen').classList.toggle('hidden', name !== 'chat');
}

async function enterChat() {
  showScreen('chat');
  await loadChats();
  S.currentId = null;
  renderSidebarUser(); renderChatList(); renderMessages();
  if (isReg()) {
    if (!sessionStorage.getItem('cl_sess')) {
      sessionStorage.setItem('cl_sess', '1');
      Cloud.startSession(S.user.uid).catch(() => {});
    }
  }
}

function renderSidebarUser() {
  const box = $('#sb-user');
  if (isReg()) {
    box.innerHTML = `<div class="who"><b>${esc(S.user.name)}</b><small dir="ltr">${esc(S.user.email)}</small></div>
      <button class="icon-btn" id="logout" title="تسجيل الخروج">⎋</button>`;
    box.prepend(avatarEl(S.user.avatar, 'av'));
    $('#logout').onclick = logout;
  } else {
    box.innerHTML = `<div class="who"><b>وضع الضيف</b><small>المحادثات محفوظة على هذا الجهاز فقط</small></div>
      <button class="btn-ghost" id="to-login">دخول</button>`;
    $('#to-login').onclick = () => { showScreen('login'); };
  }
}

async function logout() {
  const ok = await dialog({ title: 'تسجيل الخروج', message: 'هل تريد تسجيل الخروج؟ محادثاتك ستبقى محفوظة في حسابك.', ok: 'خروج' });
  if (!ok) return;
  try { await Cloud.signOut(); } catch { /* ignore */ }
  sessionStorage.removeItem('cl_sess'); localStorage.removeItem('cl_guest');
  S.user = null; S.chats = []; S.currentId = null; S.adminOk = false;
  closeSidebar(); showScreen('login');
}

// ============================================================ قائمة المحادثات
function renderChatList() {
  const q = $('#chat-search').value.trim().toLowerCase();
  const list = $('#chat-list'); list.innerHTML = '';
  const items = S.chats.filter(c => !q || c.title.toLowerCase().includes(q) || c.messages.some(m => (m.content || '').toLowerCase().includes(q)));
  if (!items.length) { list.innerHTML = `<div class="empty-list">${q ? 'لا نتائج مطابقة' : 'لا توجد محادثات بعد'}</div>`; return; }
  for (const c of items) {
    const d = document.createElement('div');
    d.className = 'chat-item' + (c.id === S.currentId ? ' active' : '');
    d.innerHTML = `<span class="t">${esc(c.title)}</span><span class="acts"><button data-a="ren" title="إعادة تسمية">✎</button><button data-a="del" title="حذف">🗑</button></span>`;
    d.onclick = e => {
      const a = e.target.closest('button')?.dataset.a;
      if (a === 'ren') return renameChat(c);
      if (a === 'del') return deleteChat(c);
      openChat(c.id);
    };
    list.appendChild(d);
  }
}
async function renameChat(c) {
  const v = await dialog({ title: 'إعادة تسمية المحادثة', input: c.title, ok: 'حفظ' });
  if (!v) return;
  c.title = v.slice(0, 80); c.updatedAt = Date.now(); persist(c); renderChatList(); if (c.id === S.currentId) $('#chat-title').textContent = c.title;
}
async function deleteChat(c) {
  const ok = await dialog({ title: 'حذف المحادثة', message: `سيتم حذف "${c.title}" نهائياً.`, ok: 'حذف', danger: true });
  if (!ok) return;
  S.chats = S.chats.filter(x => x.id !== c.id); persistLocal();
  if (isReg()) Cloud.deleteChat(S.user.uid, c.id).catch(() => {});
  if (S.currentId === c.id) S.currentId = null;
  renderChatList(); renderMessages();
}
function openChat(id) { S.currentId = id; renderChatList(); renderMessages(); closeSidebar(); }
function newChat() { S.currentId = null; renderChatList(); renderMessages(); closeSidebar(); $('#input').focus(); }
const openSidebar = () => { $('#sidebar').classList.add('open'); $('#sb-backdrop').classList.add('show'); };
const closeSidebar = () => { $('#sidebar').classList.remove('open'); $('#sb-backdrop').classList.remove('show'); };

// ============================================================ عرض الرسائل
function welcomeEl() {
  const w = document.createElement('div'); w.className = 'welcome';
  w.innerHTML = `${iconImg('logo')}<h2>CodeLine AI</h2><p>ذكاء اصطناعي مجاني بلا حدود</p>
    <div class="sugg">
      <button>اكتب لي دالة JavaScript لترتيب مصفوفة كائنات حسب خاصية معيّنة</button>
      <button>اشرح لي الفرق بين let و const و var بمثال بسيط</button>
      <button>ساعدني في إيجاد الخطأ في كود Python الخاص بي</button>
      <button>صمّم لي صفحة تسجيل دخول بـ HTML و CSS</button>
    </div>`;
  $$('.sugg button', w).forEach(b => b.onclick = () => { $('#input').value = b.textContent; autosize(); send(); });
  hydrate(w); return w;
}

// ============================================================ معاينة الروابط
const previewCache = new Map();
function fetchPreview(url) {
  if (!previewCache.has(url)) {
    previewCache.set(url, (async () => {
      try {
        const r = await fetch('https://api.microlink.io/?url=' + encodeURIComponent(url));
        if (!r.ok) return null;
        const j = await r.json();
        if (j.status !== 'success') return null;
        const d = j.data || {};
        return { title: d.title, desc: d.description, img: d.image?.url, pub: d.publisher };
      } catch { return null; }
    })());
  }
  return previewCache.get(url);
}
function linkPreviews(bubble) {
  const urls = [...new Set($$('.md a[href]', bubble).map(a => a.href).filter(h => /^https?:\/\//i.test(h)))].slice(0, 3);
  if (!urls.length) return null;
  const wrap = document.createElement('div'); wrap.className = 'link-previews';
  for (const url of urls) {
    let u; try { u = new URL(url); } catch { continue; }
    const a = document.createElement('a'); a.className = 'link-card'; a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer';
    const thumb = document.createElement('img'); thumb.className = 'lc-thumb'; thumb.alt = ''; thumb.referrerPolicy = 'no-referrer';
    thumb.src = `https://www.google.com/s2/favicons?domain=${u.hostname}&sz=64`; thumb.onerror = () => thumb.remove();
    const body = document.createElement('div'); body.className = 'lc-body';
    const t = document.createElement('b'); t.textContent = u.hostname.replace(/^www\./, '');
    const d = document.createElement('small'); d.textContent = (u.pathname + u.search).slice(0, 70) || '/';
    body.append(t, d); a.append(thumb, body); wrap.appendChild(a);
    fetchPreview(url).then(p => {
      if (!p) return;
      if (p.title) t.textContent = p.title;
      d.textContent = p.desc || p.pub || u.hostname;
      if (p.img && /^https:/i.test(p.img)) { thumb.className = 'lc-thumb big'; thumb.src = p.img; if (!thumb.isConnected) a.prepend(thumb); }
    });
  }
  return wrap.children.length ? wrap : null;
}

function msgEl(m) {
  const d = document.createElement('div');
  const isUser = m.role === 'user';
  d.className = 'msg ' + (isUser ? 'user' : 'bot') + (m.error ? ' err' : '');
  const av = document.createElement('div'); av.className = 'avatar';
  if (isUser) av.appendChild(avatarEl(S.user?.avatar));
  else av.innerHTML = iconImg('bot-avatar', '', 'logo');
  const b = document.createElement('div'); b.className = 'bubble';

  if (m.media?.length) {
    const row = document.createElement('div'); row.className = 'media-row';
    for (const x of m.media) {
      if (x.url && x.type === 'image') row.innerHTML += `<img src="${x.url}" alt="">`;
      else if (x.url && x.type === 'video') row.innerHTML += `<video src="${x.url}" controls muted playsinline></video>`;
      else if (x.url && x.type === 'audio') row.innerHTML += `<audio src="${x.url}" controls></audio>`;
      else row.innerHTML += `<span class="chip">${x.type === 'image' ? '🖼 صورة' : x.type === 'video' ? '🎬 فيديو' : '🎤 تسجيل صوتي'}</span>`;
    }
    b.appendChild(row);
  }
  if (m.content) {
    if (isUser) { const t = document.createElement('div'); t.dir = 'auto'; t.style.whiteSpace = 'pre-wrap'; t.textContent = m.content; b.appendChild(t); }
    else b.appendChild(renderMD(m.content));
  }
  if (!isUser && !m.error) { const lp = linkPreviews(b); if (lp) b.appendChild(lp); }
  if (!isUser && !m.error) {
    const tools = document.createElement('div'); tools.className = 'tools';
    tools.innerHTML = '<button type="button">نسخ الرد</button>';
    tools.firstChild.onclick = async e => { await copyText(m.content); e.target.textContent = 'تم ✓'; setTimeout(() => (e.target.textContent = 'نسخ الرد'), 1400); };
    b.appendChild(tools);
  }
  if (m.error && m.retry) {
    const tools = document.createElement('div'); tools.className = 'tools';
    tools.innerHTML = '<button type="button">إعادة المحاولة ↻</button>';
    tools.firstChild.onclick = m.retry; b.appendChild(tools);
  }
  d.append(av, b); hydrate(d); return d;
}

function renderMessages() {
  const box = $('#messages'); box.innerHTML = '';
  const c = curChat();
  $('#chat-title').textContent = c ? c.title : 'محادثة جديدة';
  if (!c || !c.messages.length) { box.appendChild(welcomeEl()); return; }
  c.messages.forEach(m => box.appendChild(msgEl(m)));
  scrollDown(true);
}
function scrollDown(instant) { const b = $('#messages'); b.scrollTo({ top: b.scrollHeight, behavior: instant ? 'auto' : 'smooth' }); }
function typingEl() {
  const d = document.createElement('div'); d.className = 'msg bot'; d.id = 'typing';
  d.innerHTML = `<div class="avatar">${iconImg('bot-avatar', '', 'logo')}</div><div class="bubble"><div class="typing"><i></i><i></i><i></i></div></div>`;
  hydrate(d); return d;
}

// ============================================================ الإرسال
function autosize() {
  const t = $('#input'); t.style.height = 'auto'; t.style.height = Math.min(t.scrollHeight, 180) + 'px'; syncButtons();
}
function syncButtons() {
  const has = $('#input').value.trim() || S.pending.length;
  $('#send-btn').classList.toggle('hidden', !has);
  $('#mic-btn').classList.toggle('hidden', !!has);
}

async function send() {
  if (S.sending) return;
  const input = $('#input');
  const text = input.value.trim();
  const atts = [...S.pending];
  if (!text && !atts.length) return;

  // الكلمة السرية → لوحة الأدمن، ولا تُرسل لأي مزود ولا تُحفظ كرسالة
  if (text === ADMIN_WORD && !atts.length) { input.value = ''; autosize(); openAdmin(); return; }

  let chat = curChat();
  if (!chat) {
    chat = { id: uid(), title: 'محادثة جديدة', createdAt: Date.now(), updatedAt: Date.now(), messages: [] };
    S.chats.unshift(chat); S.currentId = chat.id;
  }
  const first = chat.messages.length === 0;
  const userMsg = {
    role: 'user', content: text, ts: Date.now(),
    media: atts.map(a => ({ type: a.type, name: a.name, url: a.url })),
    _atts: atts.map(a => ({ type: a.type, mime: a.mime, data: a.data }))
  };
  chat.messages.push(userMsg);
  if (first) chat.title = (text || (atts[0]?.type === 'audio' ? 'رسالة صوتية' : 'ملف مرفق')).replace(/\s+/g, ' ').slice(0, 40);
  chat.updatedAt = Date.now();

  input.value = ''; S.pending = []; renderAttachBar(); autosize();
  renderChatList(); renderMessages();
  persist(chat);
  if (isReg()) Cloud.countMessage(S.user.uid).catch(() => {});
  await generateReply(chat);
}

function buildApiMessages(chat) {
  return chat.messages.filter(m => !m.error).map((m, i, arr) => {
    const last = i === arr.length - 1;
    let content = m.content || '';
    const hasMedia = m.media?.length;
    if (m.role === 'user' && hasMedia && !content) {
      const t = m.media[0].type;
      content = t === 'audio' ? 'استمع إلى التسجيل الصوتي المرفق وأجب عنه.' : 'حلّل الملف المرفق وأخبرني بما تراه.';
    }
    if (!last && m.role === 'user' && hasMedia) content += `\n[ملاحظة: أرفق المستخدم ${m.media.length} ملف وسائط في هذه الرسالة سابقاً]`;
    return { role: m.role, content, ...(last && m._atts?.length ? { attachments: m._atts } : {}) };
  });
}

async function generateReply(chat) {
  S.sending = true;
  const box = $('#messages'); const tp = typingEl(); box.appendChild(tp); scrollDown();
  try {
    const r = await askAI(buildApiMessages(chat));
    console.info('[CodeLine] answered by:', r.provider);
    chat.messages.push({ role: 'assistant', content: r.text, ts: Date.now() });
  } catch (e) {
    console.warn(e);
    let msg = friendlyError(e);
    const isAdm = Cloud.isAdmin(Cloud.currentUser()) || getLocalKeys().enabled;
    if (isAdm && Array.isArray(e?.details) && e.details.length) msg += '\n\n```\n' + e.details.map(x => String(x).slice(0, 220)).join('\n') + '\n```';
    chat.messages.push({ role: 'assistant', content: msg, ts: Date.now(), error: true, retry: () => retry(chat) });
  }
  chat.updatedAt = Date.now();
  S.sending = false;
  persist(chat);
  if (S.currentId === chat.id) { renderMessages(); } renderChatList();
}
function retry(chat) {
  if (S.sending) return;
  const last = chat.messages[chat.messages.length - 1];
  if (last?.error) chat.messages.pop();
  renderMessages(); generateReply(chat);
}

// ============================================================ المرفقات (صور/فيديو)
const MAX_VIDEO = 10 * 1024 * 1024, MAX_ATT = 4;

async function addFiles(files) {
  for (const f of files) {
    if (S.pending.length >= MAX_ATT) { toast(`الحد الأقصى ${MAX_ATT} مرفقات`); break; }
    try {
      if (f.type.startsWith('image/')) {
        const du = await resizeImage(f, 1600, 0.85);
        S.pending.push({ type: 'image', mime: 'image/jpeg', data: dataURLtoB64(du), url: du, name: f.name });
      } else if (f.type.startsWith('video/')) {
        if (f.size > MAX_VIDEO) { toast('الفيديو أكبر من 10 ميغابايت'); continue; }
        const du = await fileToDataURL(f);
        S.pending.push({ type: 'video', mime: f.type, data: dataURLtoB64(du), url: URL.createObjectURL(f), name: f.name });
      } else toast('نوع الملف غير مدعوم');
    } catch { toast('تعذّر قراءة الملف'); }
  }
  renderAttachBar(); syncButtons();
}
function renderAttachBar() {
  const bar = $('#attach-bar'); bar.innerHTML = '';
  bar.classList.toggle('hidden', !S.pending.length);
  S.pending.forEach((a, i) => {
    const d = document.createElement('div'); d.className = 'att';
    if (a.type === 'image') d.innerHTML = `<img src="${a.url}" alt="">`;
    else if (a.type === 'video') d.innerHTML = `<video src="${a.url}" muted playsinline></video>`;
    else d.textContent = '🎤';
    const x = document.createElement('button'); x.textContent = '✕'; x.title = 'إزالة';
    x.onclick = () => { S.pending.splice(i, 1); renderAttachBar(); syncButtons(); };
    d.appendChild(x); bar.appendChild(d);
  });
  syncButtons();
}

// ============================================================ التسجيل الصوتي
const Rec = { mr: null, chunks: [], stream: null, ctx: null, an: null, raf: 0, t0: 0, tick: 0, blob: null, cancelled: false };
const MAX_REC = 120;

function setMode(m) { $('#composer').dataset.mode = m; }
const fmt = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

async function recStart() {
  if (!navigator.mediaDevices?.getUserMedia) return toast('المتصفح لا يدعم التسجيل الصوتي');
  try { Rec.stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch { return toast('لم يتم السماح باستخدام الميكروفون'); }
  Rec.chunks = []; Rec.cancelled = false;
  const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'].find(t => window.MediaRecorder?.isTypeSupported?.(t));
  Rec.mr = new MediaRecorder(Rec.stream, mime ? { mimeType: mime } : undefined);
  Rec.mr.ondataavailable = e => e.data.size && Rec.chunks.push(e.data);
  Rec.mr.onstop = onRecStop;
  Rec.mr.start(250);
  // مؤشر الموجات
  Rec.ctx = new (window.AudioContext || window.webkitAudioContext)();
  Rec.an = Rec.ctx.createAnalyser(); Rec.an.fftSize = 128;
  Rec.ctx.createMediaStreamSource(Rec.stream).connect(Rec.an);
  Rec.t0 = Date.now(); $('#rec-time').textContent = '0:00';
  Rec.tick = setInterval(() => {
    const s = (Date.now() - Rec.t0) / 1000; $('#rec-time').textContent = fmt(s);
    if (s >= MAX_REC) recStop();
  }, 250);
  drawWave(); setMode('rec');
}
function drawWave() {
  const cv = $('#wave'), g = cv.getContext('2d'), data = new Uint8Array(Rec.an.frequencyBinCount);
  const loop = () => {
    Rec.raf = requestAnimationFrame(loop);
    Rec.an.getByteFrequencyData(data);
    g.clearRect(0, 0, cv.width, cv.height);
    const bars = 48, w = cv.width / bars, grad = g.createLinearGradient(0, 0, cv.width, 0);
    grad.addColorStop(0, '#7c5cff'); grad.addColorStop(1, '#22d3ee'); g.fillStyle = grad;
    for (let i = 0; i < bars; i++) {
      const v = data[Math.floor(i * data.length / bars)] / 255;
      const h = Math.max(4, v * cv.height * 0.95);
      g.beginPath(); g.roundRect ? g.roundRect(i * w + 2, (cv.height - h) / 2, w - 4, h, 3) : g.rect(i * w + 2, (cv.height - h) / 2, w - 4, h); g.fill();
    }
  };
  loop();
}
function recCleanup() {
  clearInterval(Rec.tick); cancelAnimationFrame(Rec.raf);
  Rec.stream?.getTracks().forEach(t => t.stop()); Rec.ctx?.close().catch(() => {});
  Rec.stream = Rec.ctx = Rec.an = null;
}
function recStop() { if (Rec.mr && Rec.mr.state !== 'inactive') Rec.mr.stop(); }
function recCancel() { Rec.cancelled = true; recStop(); if (Rec.mr?.state === 'inactive') { recCleanup(); setMode('text'); } }
function onRecStop() {
  const dur = (Date.now() - Rec.t0) / 1000;
  recCleanup();
  if (Rec.cancelled) { setMode('text'); return; }
  if (dur < 0.6) { toast('التسجيل قصير جداً'); setMode('text'); return; }
  Rec.blob = new Blob(Rec.chunks, { type: Rec.mr.mimeType || 'audio/webm' });
  Rec.dur = dur;
  $('#prev-audio').src = URL.createObjectURL(Rec.blob);
  setMode('prev');
}
function prevCancel() { $('#prev-audio').removeAttribute('src'); Rec.blob = null; setMode('text'); }

// تحويل التسجيل إلى WAV (16kHz أحادي) لضمان قبوله عند كل المزودات
async function blobToWav(blob) {
  const ab = await blob.arrayBuffer();
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const buf = await ctx.decodeAudioData(ab); ctx.close();
  const off = new OfflineAudioContext(1, Math.ceil(buf.duration * 16000), 16000);
  const src = off.createBufferSource(); src.buffer = buf; src.connect(off.destination); src.start();
  const pcm = (await off.startRendering()).getChannelData(0);
  const out = new DataView(new ArrayBuffer(44 + pcm.length * 2));
  const w = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
  w(0, 'RIFF'); out.setUint32(4, 36 + pcm.length * 2, true); w(8, 'WAVEfmt ');
  out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
  out.setUint32(24, 16000, true); out.setUint32(28, 32000, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true);
  w(36, 'data'); out.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, pcm[i])) * 0x7fff, true);
  return new Blob([out], { type: 'audio/wav' });
}
function blobToB64(b) { return fileToDataURL(b).then(dataURLtoB64); }

async function prevSend() {
  if (!Rec.blob) return;
  const btn = $('#prev-send'); btn.disabled = true;
  try {
    let blob = Rec.blob, mime = Rec.blob.type.split(';')[0];
    try { blob = await blobToWav(Rec.blob); mime = 'audio/wav'; } catch { /* نرسل الملف الأصلي */ }
    S.pending.push({ type: 'audio', mime, data: await blobToB64(blob), url: $('#prev-audio').src, name: 'تسجيل صوتي' });
    Rec.blob = null; setMode('text'); renderAttachBar();
    await send();
  } finally { btn.disabled = false; }
}

// ============================================================ تسجيل الدخول
function mapAuthError(e) {
  const c = e?.code || '';
  if (c === 'auth/invalid-email') return 'البريد الإلكتروني غير صحيح.';
  if (c === 'auth/weak-password') return 'كلمة المرور ضعيفة: اختر 6 أحرف على الأقل.';
  if (c === 'auth/wrong-password' || c === 'auth/invalid-credential') return 'هذا البريد مسجّل مسبقاً بكلمة مرور مختلفة. اكتب كلمة المرور الأصلية، أو اضغط «نسيت كلمة المرور؟» لتعيينها من جديد.';
  if (c === 'auth/network-request-failed') return 'تعذّر الاتصال بالإنترنت.';
  if (c === 'auth/too-many-requests') return 'محاولات كثيرة، انتظر قليلاً ثم أعد المحاولة.';
  if (c === 'auth/operation-not-allowed') return 'فعّل تسجيل Email/Password من Firebase Console → Authentication.';
  if (c.startsWith('permission-denied') || /permission/i.test(e?.message || '')) return 'قواعد Firestore تمنع العملية. انشر ملف firestore.rules.';
  return 'تعذّر تسجيل الدخول: ' + (e?.code || e?.message || 'خطأ غير معروف');
}
function loginError(msg) { const b = $('#login-error'); b.textContent = msg; b.classList.toggle('hidden', !msg); }

async function onLogin() {
  const email = $('#login-email').value.trim(), pass = $('#login-pass').value;
  loginError('');
  if (!/^\S+@\S+\.\S+$/.test(email)) return loginError('أدخل بريداً إلكترونياً صحيحاً.');
  if (pass.length < 6) return loginError('كلمة المرور يجب ألا تقل عن 6 أحرف.');
  if (!S.cloud) return loginError('لم يتم ربط Firebase بعد، لذلك لا يمكن حفظ الحسابات الآن. يمكنك المتابعة بدون حساب.');
  const btn = $('#login-btn'); btn.disabled = true; btn.textContent = 'جارٍ الحفظ…';
  try {
    S.user = await Cloud.signUpOrIn(email, pass, S.pickedAvatar);
    $('#saved-banner').classList.remove('hidden');
    await sleep(1300);
    $('#saved-banner').classList.add('hidden');
    localStorage.removeItem('cl_guest');
    await enterChat();
  } catch (e) { console.warn(e); loginError(mapAuthError(e)); }
  finally { btn.disabled = false; btn.textContent = 'تسجيل الدخول / حفظ الحساب'; }
}

async function onForgot() {
  const email = $('#login-email').value.trim();
  if (!/^\S+@\S+\.\S+$/.test(email)) return loginError('اكتب بريدك أولاً ثم اضغط «نسيت كلمة المرور؟».');
  if (!S.cloud) return loginError('لم يتم ربط Firebase بعد.');
  try { await Cloud.resetPassword(email); loginError(''); toast('أرسلنا رابط تعيين كلمة المرور إلى بريدك (راجع Spam أيضاً)'); }
  catch (e) { loginError(mapAuthError(e)); }
}

async function onSkip() {
  localStorage.setItem('cl_guest', '1');
  if (S.cloud) { try { await Cloud.signInGuest(); } catch (e) { console.warn('anon sign-in failed', e); } }
  S.user = null; await enterChat();
}

function setupLoginUI() {
  const prev = $('#avatar-preview'), presets = $('#avatar-presets');
  const setPrev = du => {
    prev.onerror = null;
    if (du) { prev.removeAttribute('data-icon'); prev.src = du; } else { prev.dataset.icon = 'default-avatar'; hydrateIcon(prev); }
  };
  const setAv = (du, el) => { S.pickedAvatar = du; setPrev(du); $$('img', presets).forEach(i => i.classList.toggle('sel', i === el)); };
  setPrev(null);
  $('#forgot-btn').onclick = onForgot;
  PRESETS.forEach(p => { const du = presetAvatar(p); const i = document.createElement('img'); i.src = du; i.alt = ''; i.onclick = () => setAv(du, i); presets.appendChild(i); });
  $('#avatar-upload').onclick = () => $('#avatar-file').click();
  $('#avatar-file').onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    try { setAv(await resizeImage(f, 160, 0.82), null); } catch { toast('تعذّر قراءة الصورة'); }
    e.target.value = '';
  };
  $('#pw-toggle').onclick = () => { const p = $('#login-pass'); p.type = p.type === 'password' ? 'text' : 'password'; };
  $('#login-btn').onclick = onLogin;
  $('#skip-btn').onclick = onSkip;
  $('#login-pass').onkeydown = e => { if (e.key === 'Enter') onLogin(); };
}

// ============================================================ لوحة الأدمن المخفية
async function openAdmin() {
  $('#admin-modal').classList.remove('hidden');
  switchTab('settings');
  await refreshAdminStatus();
}
function closeAdmin() { $('#admin-modal').classList.add('hidden'); localStorage.setItem('cl_setup_seen', '1'); }
function switchTab(t) {
  $$('.tab').forEach(b => b.classList.toggle('active', b.dataset.tab === t));
  $('#tab-settings').classList.toggle('hidden', t !== 'settings');
  $('#tab-stats').classList.toggle('hidden', t !== 'stats');
  if (t === 'stats') loadStats();
}
function adminMsg(text, ok = false) { const m = $('#admin-msg'); m.textContent = text; m.classList.toggle('hidden', !text); m.classList.toggle('ok', ok); }

async function refreshAdminStatus() {
  const st = $('#admin-status'); adminMsg('');
  const lk = getLocalKeys(); $('#ad-local').checked = !!lk.enabled || !S.cloud;
  const cfgOk = !!Cloud.getFirebaseConfig();
  $('#fb-state').textContent = cfgOk ? '✓ إعدادات Firebase مضبوطة. الصق إعدادات جديدة فقط إن أردت تغييرها.' : 'لم تُضبط إعدادات Firebase بعد.';
  for (const [id, k] of [['fl-gemini', 'gemini'], ['fl-groq', 'groq'], ['fl-or', 'openrouter']]) $('#' + id).textContent = lk[k] ? '(محفوظ محلياً ✓)' : '';
  S.adminOk = false;

  if (!S.cloud) {
    st.innerHTML = cfgOk
      ? '<b>تعذّر تهيئة Firebase.</b> تحقق من الإعدادات والاتصال.'
      : '<b>التشغيل الأول:</b> الصق إعدادات Firebase في الخانة الرابعة واحفظ، ثم أعد فتح التطبيق وسجّل حسابك أنت أولاً (سيصبح حساب الأدمن).';
    return;
  }
  const u = Cloud.currentUser();
  if (!u || u.isAnonymous) {
    st.innerHTML = '<b>سجّل الدخول بحسابك أولاً</b> (أول حساب يفتح اللوحة يصبح الأدمن)، ثم أعد كتابة الكلمة السرية.' +
      ' <button class="btn-ghost" id="ad-go-login">الذهاب لتسجيل الدخول</button>';
    $('#ad-go-login').onclick = async () => { closeAdmin(); try { await Cloud.signOut(); } catch { /* */ } S.user = null; showScreen('login'); };
    return;
  }
  try {
    S.adminOk = Cloud.isAdmin(u);
    if (!S.adminOk) { st.innerHTML = '<b>هذا الحساب ليس هو الأدمن.</b> الإعدادات السحابية والإحصائيات متاحة لحساب الأدمن فقط.'; return; }
    const fl = await Cloud.getPublicFlags();
    for (const [id, k] of [['fl-gemini', 'gemini'], ['fl-groq', 'groq'], ['fl-or', 'openrouter']]) {
      if (fl[k]) $('#' + id).textContent = '(محفوظ على الخادم ✓)';
    }
    st.innerHTML = `<b>الأدمن:</b> <span dir="ltr">${esc(u.email)}</span> — المفاتيح تُحفظ في Firestore ولا يقرؤها إلا الخادم وأنت.`;
  } catch (e) {
    console.warn(e);
    st.innerHTML = '<b>تعذّر الوصول إلى Firestore.</b> تأكد من تفعيل Firestore ونشر ملف <code>firestore.rules</code>.';
  }
}

async function saveAdmin() {
  adminMsg('');
  const v = id => $('#' + id).value.trim();
  const keys = {};
  if (v('ad-gemini')) keys.gemini = v('ad-gemini');
  if (v('ad-groq')) keys.groq = v('ad-groq');
  if (v('ad-or')) keys.openrouter = v('ad-or');
  const models = {};
  for (const k of ['gemini', 'groq', 'groqVision', 'openrouter', 'openrouterVision']) if (v('ad-m-' + k)) models[k] = v('ad-m-' + k);
  const wantLocal = $('#ad-local').checked || !S.cloud;
  const notes = [];
  let reload = false;

  if (v('ad-fb')) {
    const cfg = Cloud.parseFirebaseConfig(v('ad-fb'));
    if (!cfg) return adminMsg('إعدادات Firebase غير صالحة. الصق الكائن كما يظهر في Firebase Console.');
    Cloud.saveLocalFirebaseConfig(cfg); reload = true;
    notes.push('حُفظت إعدادات Firebase على هذا الجهاز. للنشر للمستخدمين الصقها أيضاً في js/firebase-config.js.');
  }

  const lk = getLocalKeys();
  if (wantLocal) {
    setLocalKeys({ ...lk, ...keys, models: { ...(lk.models || {}), ...models }, enabled: true });
    if (Object.keys(keys).length || Object.keys(models).length) notes.push('حُفظت المفاتيح محلياً في هذا المتصفح (وضع الاختبار).');
  } else if (lk.enabled) { setLocalKeys(null); }

  if (S.cloud && S.adminOk && (Object.keys(keys).length || Object.keys(models).length)) {
    try {
      await Cloud.saveSecrets({ ...keys, ...(Object.keys(models).length ? { models } : {}) });
      notes.push('حُفظت المفاتيح في Firebase (للخادم فقط).');
    } catch (e) { console.warn(e); return adminMsg('فشل الحفظ في Firebase: تأكد أنك الأدمن وأن القواعد منشورة.'); }
  } else if (Object.keys(keys).length && !wantLocal) {
    return adminMsg('لا يمكن حفظ المفاتيح في Firebase قبل ربطه وتسجيل دخولك كأدمن.');
  }

  ['ad-gemini', 'ad-groq', 'ad-or', 'ad-fb'].forEach(id => ($('#' + id).value = ''));
  adminMsg(notes.join(' ') || 'لا توجد تغييرات للحفظ.', true);
  if (reload) { toast('سيُعاد تحميل التطبيق…'); await sleep(1800); location.reload(); }
  else refreshAdminStatus();
}

async function loadStats() {
  const list = $('#st-list');
  if (!S.cloud || !S.adminOk) { list.innerHTML = '<div class="empty-list">الإحصائيات تتطلب ربط Firebase وتسجيل الدخول بحساب الأدمن.</div>'; return; }
  list.innerHTML = '<div class="empty-list">جارٍ التحميل…</div>';
  try {
    const rows = await Cloud.adminStats();
    const now = Date.now(), active = rows.filter(r => now - r.lastActive < 3 * 60 * 1000).length;
    $('#st-total').textContent = rows.length; $('#st-active').textContent = active;
    $('#st-msgs').textContent = rows.reduce((a, r) => a + r.messageCount, 0);
    list.innerHTML = '';
    rows.forEach((r, i) => {
      const el = document.createElement('div'); el.className = 'st-row';
      const on = now - r.lastActive < 3 * 60 * 1000;
      el.innerHTML = `<span class="rank">${i + 1}</span><div class="info">${on ? '<i class="dot-on"></i>' : ''}${esc(r.name || '')}<small>${esc(r.email || '')}</small></div>
        <div class="num">${r.messageCount}<small>رسالة</small></div><div class="num">${r.sessionCount}<small>جلسة</small></div>`;
      $('.rank', el).after(avatarEl(r.avatar));
      list.appendChild(el);
    });
    if (!rows.length) list.innerHTML = '<div class="empty-list">لا يوجد مستخدمون مسجّلون بعد.</div>';
  } catch (e) { console.warn(e); list.innerHTML = '<div class="empty-list">تعذّر تحميل الإحصائيات (تحقق من القواعد والفهارس).</div>'; }
}

// ============================================================ الإقلاع
function bindUI() {
  $('#new-chat').onclick = newChat;
  $('#sb-open').onclick = openSidebar; $('#sb-close').onclick = closeSidebar; $('#sb-backdrop').onclick = closeSidebar;
  $('#chat-search').oninput = renderChatList;
  $('#send-btn').onclick = send;
  $('#mic-btn').onclick = recStart;
  $('#rec-stop').onclick = recStop; $('#rec-cancel').onclick = recCancel;
  $('#prev-cancel').onclick = prevCancel; $('#prev-send').onclick = prevSend;
  $('#attach-btn').onclick = () => $('#file-input').click();
  $('#file-input').onchange = e => { addFiles([...e.target.files]); e.target.value = ''; };
  const input = $('#input');
  input.oninput = autosize;
  input.onkeydown = e => {
    if (e.key === 'Enter' && !e.shiftKey && !matchMedia('(pointer:coarse)').matches) { e.preventDefault(); send(); }
  };
  input.onpaste = e => {
    const files = [...(e.clipboardData?.files || [])].filter(f => /^(image|video)\//.test(f.type));
    if (files.length) { e.preventDefault(); addFiles(files); }
  };
  $('#admin-close').onclick = closeAdmin;
  $('#admin-save').onclick = saveAdmin;
  $('#st-refresh').onclick = loadStats;
  $$('.tab').forEach(b => b.onclick = () => switchTab(b.dataset.tab));
  setupLoginUI();
}

async function boot() {
  hydrate(document);
  bindUI();
  try { S.cloud = await Cloud.initCloud(); } catch (e) { console.warn('Firebase init failed', e); S.cloud = false; }

  // التشغيل الأول: لا توجد إعدادات Firebase بعد → افتح لوحة الإعداد للأدمن
  const firstRun = !Cloud.getFirebaseConfig() && !localStorage.getItem('cl_setup_seen');

  if (S.cloud) {
    const u = await Cloud.waitForAuth();
    if (u && !u.isAnonymous) {
      try { S.user = await Cloud.getProfile(u); await enterChat(); } catch (e) { console.warn(e); showScreen('login'); }
    } else if (u && u.isAnonymous) { S.user = null; await enterChat(); }
    else showScreen('login');
    setInterval(() => { if (isReg() && !document.hidden) Cloud.heartbeat(S.user.uid).catch(() => {}); }, 60000);
  } else if (localStorage.getItem('cl_guest')) { await enterChat(); }
  else showScreen('login');

  if (firstRun) openAdmin();
}
boot();

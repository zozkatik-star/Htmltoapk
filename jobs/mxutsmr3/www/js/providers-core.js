// ============================================================================
// CodeLine AI — منطق المزودات والتبديل التلقائي (Gemini → Groq → OpenRouter)
// هذا الملف يعمل في المتصفح (وضع الاختبار المحلي) وفي Cloud Function (الوضع الآمن).
// ملاحظة: نسخة منه موجودة في functions/providers-core.js (سكربت التجميع ينسخها تلقائياً).
// ============================================================================

export const SYSTEM_PROMPT = [
  'أنت CodeLine AI، مساعد ذكاء اصطناعي ودود ومحترف، متخصص في البرمجة ومفيد في كل المجالات.',
  'أجب بنفس لغة المستخدم (العربية افتراضياً).',
  'استخدم Markdown، وضع الأكواد دائماً داخل كتل ``` مع تحديد اسم اللغة.',
  'كن دقيقاً وواضحاً ومختصراً قدر الإمكان، واشرح خطوات الحل عند الحاجة.'
].join('\n');

export const DEFAULT_MODELS = {
  gemini: 'gemini-2.5-flash',
  groq: 'llama-3.3-70b-versatile',
  groqVision: 'meta-llama/llama-4-scout-17b-16e-instruct',
  groqAudio: 'whisper-large-v3-turbo',
  openrouter: 'meta-llama/llama-3.3-70b-instruct:free',
  openrouterVision: 'google/gemma-3-27b-it:free'
};

// الترتيب الإلزامي للتبديل
export const PROVIDER_ORDER = ['gemini', 'groq', 'openrouter'];

// ------------------------------------------------------------------ أدوات مساعدة
function b64ToBlob(b64, mime) {
  const bin = atob(b64);
  const u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new Blob([u8], { type: mime });
}

async function check(res, name) {
  if (res.ok) return;
  let body = '';
  try { body = (await res.text()).slice(0, 300); } catch { /* ignore */ }
  const err = new Error(`${name} HTTP ${res.status} ${body}`);
  err.status = res.status; // 429 / 5xx ... كلها تؤدي للانتقال للمزود التالي
  throw err;
}

function normalize(messages) {
  let m = (messages || [])
    .filter(x => x && (x.role === 'user' || x.role === 'assistant'))
    .slice(-40)
    .map(x => ({
      role: x.role,
      content: String(x.content || '').slice(0, 30000),
      attachments: Array.isArray(x.attachments) ? x.attachments : []
    }));
  while (m.length && m[0].role !== 'user') m.shift();
  return m;
}

const hasType = (msgs, type) => msgs.some(m => m.attachments.some(a => a.type === type));

// ------------------------------------------------------------------ Gemini
// يجرّب قائمة نماذج: إن كان النموذج غير موجود (404/400) ينتقل للتالي
async function tryModels(list, fn) {
  let last;
  for (const m of [...new Set(list.filter(Boolean))]) {
    try { return await fn(m); }
    catch (e) { last = e; if (e.status !== 404 && e.status !== 400) throw e; }
  }
  throw last;
}

async function callGemini(key, M, msgs) {
  const contents = msgs.map(m => ({
    role: m.role === 'assistant' ? 'model' : 'user',
    parts: [
      { text: m.content || ' ' },
      ...m.attachments.map(a => ({ inline_data: { mime_type: a.mime, data: a.data } }))
    ]
  }));
  return tryModels([M.gemini, 'gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-flash-latest'], async model => {
    const res = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
        body: JSON.stringify({
          systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
          contents
        })
      }
    );
    await check(res, 'Gemini');
    const j = await res.json();
    const text = (j.candidates?.[0]?.content?.parts || []).map(p => p.text || '').join('').trim();
    if (!text) throw new Error('Gemini empty: ' + JSON.stringify(j.promptFeedback || j.candidates?.[0]?.finishReason || j).slice(0, 160));
    return text;
  });
}

// ------------------------------------------------------------------ تحويل الصوت لنص عبر Groq Whisper
async function transcribe(groqKey, att, model) {
  const fd = new FormData();
  fd.append('file', b64ToBlob(att.data, att.mime || 'audio/wav'), 'audio.wav');
  fd.append('model', model);
  const res = await fetch('https://api.groq.com/openai/v1/audio/transcriptions', {
    method: 'POST',
    headers: { Authorization: `Bearer ${groqKey}` },
    body: fd
  });
  await check(res, 'Groq-Whisper');
  const j = await res.json();
  return (j.text || '').trim();
}

// ------------------------------------------------------------------ تحويل الرسائل لصيغة OpenAI-compatible
async function toCompat(msgs, { images, groqKey, M }) {
  const out = [{ role: 'system', content: SYSTEM_PROMPT }];
  for (const m of msgs) {
    if (!m.attachments.length) {
      out.push({ role: m.role, content: m.content || ' ' });
      continue;
    }
    let text = m.content || '';
    const imgParts = [];
    for (const a of m.attachments) {
      if (a.type === 'image' && images) {
        imgParts.push({ type: 'image_url', image_url: { url: `data:${a.mime};base64,${a.data}` } });
      } else if (a.type === 'audio') {
        let t = '';
        if (groqKey) { try { t = await transcribe(groqKey, a, M.groqAudio); } catch { /* ignore */ } }
        text += t
          ? `\n\n[نص التسجيل الصوتي المرفق]: ${t}`
          : '\n\n[أُرفق تسجيل صوتي لكن تعذّر تحويله إلى نص]';
      } else {
        text += `\n\n[أُرفق ${a.type === 'video' ? 'فيديو' : 'ملف'} لا يستطيع هذا النموذج تحليله]`;
      }
    }
    out.push({
      role: m.role,
      content: imgParts.length
        ? [{ type: 'text', text: text || 'حلّل الصورة المرفقة.' }, ...imgParts]
        : (text || ' ')
    });
  }
  return out;
}

async function callCompat(url, key, models, messages, extraHeaders, name) {
  return tryModels(models, async model => {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${key}`, ...extraHeaders },
      body: JSON.stringify({ model, messages })
    });
    await check(res, name);
    const j = await res.json();
    const text = (j.choices?.[0]?.message?.content || '').trim();
    if (!text) throw new Error(`${name} empty: ` + JSON.stringify(j.error || j).slice(0, 160));
    return text;
  });
}

// ------------------------------------------------------------------ Groq
async function callGroq(key, M, msgs) {
  const vision = hasType(msgs, 'image');
  const messages = await toCompat(msgs, { images: vision, groqKey: key, M });
  return callCompat(
    'https://api.groq.com/openai/v1/chat/completions',
    key, vision ? [M.groqVision] : [M.groq, 'llama-3.1-8b-instant'], messages, {}, 'Groq'
  );
}

// ------------------------------------------------------------------ OpenRouter
async function callOpenRouter(key, M, msgs, keys) {
  const vision = hasType(msgs, 'image');
  const messages = await toCompat(msgs, { images: vision, groqKey: keys?.groq, M });
  return callCompat(
    'https://openrouter.ai/api/v1/chat/completions',
    key, vision ? [M.openrouterVision] : [M.openrouter, 'google/gemma-3-27b-it:free'], messages,
    { 'HTTP-Referer': 'https://codeline.ai', 'X-Title': 'CodeLine AI' }, 'OpenRouter'
  );
}

const CALLERS = { gemini: callGemini, groq: callGroq, openrouter: callOpenRouter };

// ------------------------------------------------------------------ نقطة الدخول: التبديل التلقائي
// messages: [{role:'user'|'assistant', content:string, attachments?:[{type,mime,data(base64)}]}]
// يُرسل سجل المحادثة كاملاً لكل مزود، فيكمل المزود التالي من نفس السياق.
export async function runFallback({ keys, models, messages, log = () => {} }) {
  const M = { ...DEFAULT_MODELS };
  for (const [k, v] of Object.entries(models || {})) if (v) M[k] = v;

  const msgs = normalize(messages);
  if (!msgs.length) throw new Error('NO_MESSAGES');

  const errors = [];
  for (const p of PROVIDER_ORDER) {
    const key = (keys?.[p] || '').trim();
    if (!key) { errors.push(`${p}: no key`); continue; }
    try {
      const text = await CALLERS[p](key, M, msgs, keys);
      return { text, provider: p };
    } catch (e) {
      log(p, e);
      errors.push(`${p}: ${e.message}`);
    }
  }
  const err = new Error('ALL_PROVIDERS_FAILED');
  err.details = errors;
  throw err;
}

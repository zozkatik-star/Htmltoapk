// ============================================================================
// CodeLine AI — موجّه الذكاء الاصطناعي
// الوضع الافتراضي (الآمن): الطلب يذهب إلى Firebase Cloud Function التي تقرأ المفاتيح
//   من Firestore على الخادم وتنفّذ التبديل Gemini → Groq → OpenRouter.
// وضع الاختبار المحلي (للأدمن فقط): المفاتيح محفوظة في متصفحه ويتصل مباشرة بالمزودات.
// ============================================================================
import { runFallback } from './providers-core.js';
import * as Cloud from './firebase-config.js';

const LS_LOCAL = 'cl_local_keys';

export function getLocalKeys() {
  try { return JSON.parse(localStorage.getItem(LS_LOCAL) || '{}') || {}; } catch { return {}; }
}
export function setLocalKeys(obj) {
  if (!obj) localStorage.removeItem(LS_LOCAL);
  else localStorage.setItem(LS_LOCAL, JSON.stringify(obj));
}

export async function askAI(messages) {
  const lk = getLocalKeys();
  if (lk.enabled && (lk.gemini || lk.groq || lk.openrouter)) {
    return runFallback({
      keys: lk, models: lk.models, messages,
      log: (p, e) => console.warn('[CodeLine] provider failed:', p, e.message)
    });
  }
  if (Cloud.isCloudReady() && Cloud.currentUser()) {
    try {
      return await Cloud.callChat(messages); // { text, provider } — الوضع الآمن
    } catch (e) {
      // الدالة غير منشورة → الوضع المبسّط: المفاتيح من Firestore مباشرة
      const c = e?.code || '';
      if (!(c.endsWith('not-found') || c.endsWith('internal') || /network|fetch/i.test(e?.message || ''))) throw e;
      let sec = null;
      try { sec = await Cloud.getSecretsForClient(); } catch { throw e; }
      if (!sec) throw e;
      return runFallback({
        keys: { gemini: sec.gemini, groq: sec.groq, openrouter: sec.openrouter }, models: sec.models, messages,
        log: (p, er) => console.warn('[CodeLine] provider failed:', p, er.message)
      });
    }
  }
  const err = new Error('NOT_CONFIGURED');
  throw err;
}

export function friendlyError(e) {
  const code = e?.code || '';
  const msg = e?.message || '';
  if (msg === 'NOT_CONFIGURED') return 'لم يتم إعداد الذكاء الاصطناعي بعد. (على الأدمن إضافة المفاتيح من لوحة الإدارة).';
  if (code.endsWith('failed-precondition')) return 'خدمة الذكاء الاصطناعي لم تُفعَّل بعد (لم تُضَف المفاتيح).';
  if (code.endsWith('resource-exhausted')) return 'طلبات كثيرة خلال وقت قصير، انتظر قليلاً ثم حاول مجدداً.';
  if (code.endsWith('unauthenticated')) return 'انتهت الجلسة، أعد فتح التطبيق وحاول مجدداً.';
  if (code.endsWith('not-found') || code.endsWith('internal')) return 'الخادم غير جاهز (تأكد من نشر Cloud Function).';
  if (msg === 'ALL_PROVIDERS_FAILED' || code.endsWith('unavailable')) return 'جميع مزودات الذكاء الاصطناعي مشغولة أو وصلت للحد المسموح حالياً. حاول بعد قليل.';
  if (/network|Failed to fetch/i.test(msg)) return 'تعذّر الاتصال بالإنترنت.';
  return 'حدث خطأ غير متوقع، حاول مرة أخرى.';
}

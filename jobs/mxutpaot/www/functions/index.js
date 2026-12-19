// CodeLine AI — Cloud Function (الوضع الآمن): المفاتيح تُقرأ من Firestore على الخادم ولا تصل للمتصفح أبداً.
import { onCall, HttpsError } from 'firebase-functions/v2/https';
import { initializeApp } from 'firebase-admin/app';
import { getFirestore } from 'firebase-admin/firestore';
import { runFallback } from './providers-core.js';

initializeApp();
const db = getFirestore();

let cache = { t: 0, v: null };
async function getSecrets() {
  if (cache.v && Date.now() - cache.t < 60_000) return cache.v;
  const snap = await db.doc('config/secrets').get();
  cache = { t: Date.now(), v: snap.exists ? snap.data() : {} };
  return cache.v;
}

// تحديد معدل بسيط لكل مستخدم (في الذاكرة): 30 طلب/دقيقة
const hits = new Map();
function rateLimit(uid) {
  const now = Date.now();
  const arr = (hits.get(uid) || []).filter(t => now - t < 60_000);
  if (arr.length >= 30) throw new HttpsError('resource-exhausted', 'RATE_LIMIT');
  arr.push(now); hits.set(uid, arr);
}

export const chat = onCall(
  { cors: true, timeoutSeconds: 120, memory: '512MiB', maxInstances: 20 },
  async (req) => {
    if (!req.auth) throw new HttpsError('unauthenticated', 'LOGIN_REQUIRED');
    rateLimit(req.auth.uid);

    const messages = req.data?.messages;
    if (!Array.isArray(messages) || !messages.length || messages.length > 60) {
      throw new HttpsError('invalid-argument', 'BAD_MESSAGES');
    }

    const s = await getSecrets();
    const keys = { gemini: s.gemini, groq: s.groq, openrouter: s.openrouter };
    if (!keys.gemini && !keys.groq && !keys.openrouter) {
      throw new HttpsError('failed-precondition', 'NO_KEYS');
    }
    try {
      return await runFallback({
        keys, models: s.models || {}, messages,
        log: (p, e) => console.warn(`provider ${p} failed: ${e.message}`)
      });
    } catch (e) {
      console.error('all providers failed', e.details || e.message);
      throw new HttpsError('unavailable', 'ALL_PROVIDERS_FAILED', e.details || []);
    }
  }
);

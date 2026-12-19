// ============================================================================
// CodeLine AI — Firebase: تسجيل الدخول، حفظ الحسابات والمحادثات، الإحصائيات، إعدادات الأدمن
// ============================================================================
const V = '10.14.1';
const CDN = `https://www.gstatic.com/firebasejs/${V}/`;

// ▼▼▼ ضع هنا إعدادات مشروعك من Firebase Console → Project settings → Your apps (Web) ▼▼▼
// (إعدادات الويب ليست سرية بطبيعتها؛ الحماية الحقيقية تأتي من Firebase Security Rules)
export const FIREBASE_CONFIG = {
  apiKey: 'AIzaSyDXZO_Oc1Vm4qD6G5Pm7Bx57flVaXXl4Os',
  authDomain: 'akhbar-sarawa.firebaseapp.com',
  projectId: 'akhbar-sarawa',
  storageBucket: 'akhbar-sarawa.firebasestorage.app',
  messagingSenderId: '132488686373',
  appId: '1:132488686373:web:79f462761b972e453d48cc',
  measurementId: 'G-XEKP71SCP8'
};

// حساب الأدمن الوحيد: أول دخول بهذا البريد يحفظ كلمة المرور التي تختارها ويصبح هو الأدمن تلقائياً
export const ADMIN_EMAIL = 'zozkatik@gmail.com';
// ▲▲▲ ----------------------------------------------------------------------------

const LS_CFG = 'cl_fb_config';
let fb = null;

const valid = c => !!(c && c.apiKey && c.projectId && !/PASTE|YOUR_/i.test(c.apiKey + c.projectId));

export function getFirebaseConfig() {
  try {
    const c = JSON.parse(localStorage.getItem(LS_CFG) || 'null');
    if (valid(c)) return c;
  } catch { /* ignore */ }
  return valid(FIREBASE_CONFIG) ? FIREBASE_CONFIG : null;
}
export function saveLocalFirebaseConfig(cfg) { localStorage.setItem(LS_CFG, JSON.stringify(cfg)); }

// يقبل JSON أو الصيغة المنسوخة من Firebase: const firebaseConfig = { apiKey: "..", ... };
export function parseFirebaseConfig(text) {
  try {
    const a = text.indexOf('{'), b = text.lastIndexOf('}');
    if (a < 0 || b < a) return null;
    let s = text.slice(a, b + 1)
      .replace(/\/\/.*$/gm, '')
      .replace(/([{,]\s*)([A-Za-z_]\w*)\s*:/g, '$1"$2":')
      .replace(/'/g, '"')
      .replace(/,\s*}/g, '}');
    const c = JSON.parse(s);
    return valid(c) ? c : null;
  } catch { return null; }
}

export async function initCloud() {
  const cfg = getFirebaseConfig();
  if (!cfg) return false;
  const [appM, authM, fsM, fnM] = await Promise.all([
    import(CDN + 'firebase-app.js'),
    import(CDN + 'firebase-auth.js'),
    import(CDN + 'firebase-firestore.js'),
    import(CDN + 'firebase-functions.js')
  ]);
  const app = appM.initializeApp(cfg);
  fb = { app, auth: authM.getAuth(app), db: fsM.getFirestore(app), fns: fnM.getFunctions(app), A: authM, F: fsM, N: fnM };
  return true;
}
export const isCloudReady = () => !!fb;
export const currentUser = () => fb?.auth.currentUser || null;

// ------------------------------------------------------------------ المصادقة
export function waitForAuth() {
  return new Promise(res => {
    const un = fb.A.onAuthStateChanged(fb.auth, u => { un(); res(u); });
  });
}

export async function signInGuest() {
  if (!fb) return null;
  if (fb.auth.currentUser) return fb.auth.currentUser;
  const c = await fb.A.signInAnonymously(fb.auth);
  return c.user;
}

export async function signUpOrIn(email, password, avatar) {
  const { A, F } = fb;
  let cred;
  try {
    cred = await A.createUserWithEmailAndPassword(fb.auth, email, password);
  } catch (e) {
    if (e.code === 'auth/email-already-in-use') {
      cred = await A.signInWithEmailAndPassword(fb.auth, email, password);
    } else throw e;
  }
  const u = cred.user;
  const ref = F.doc(fb.db, 'users', u.uid);
  const snap = await F.getDoc(ref);
  let profile;
  if (!snap.exists()) {
    profile = {
      email: u.email, name: (u.email || '').split('@')[0], avatar: avatar || null,
      messageCount: 0, sessionCount: 0,
      createdAt: F.serverTimestamp(), lastActive: F.serverTimestamp()
    };
    await F.setDoc(ref, profile);
  } else {
    if (avatar) await F.updateDoc(ref, { avatar });
    profile = snap.data();
    if (avatar) profile.avatar = avatar;
  }
  return { uid: u.uid, email: u.email, name: profile.name, avatar: profile.avatar || null };
}

export async function getProfile(user) {
  const snap = await fb.F.getDoc(fb.F.doc(fb.db, 'users', user.uid));
  const d = snap.exists() ? snap.data() : {};
  return { uid: user.uid, email: user.email, name: d.name || (user.email || '').split('@')[0], avatar: d.avatar || null };
}

export const signOut = () => fb.A.signOut(fb.auth);

// ------------------------------------------------------------------ النشاط والإحصائيات
export async function startSession(uid) {
  const { F } = fb;
  await F.updateDoc(F.doc(fb.db, 'users', uid), { sessionCount: F.increment(1), lastActive: F.serverTimestamp() });
}
export async function heartbeat(uid) {
  const { F } = fb;
  await F.updateDoc(F.doc(fb.db, 'users', uid), { lastActive: F.serverTimestamp() });
}
export async function countMessage(uid) {
  const { F } = fb;
  await F.updateDoc(F.doc(fb.db, 'users', uid), { messageCount: F.increment(1), lastActive: F.serverTimestamp() });
}

// ------------------------------------------------------------------ المحادثات
const chatsCol = uid => fb.F.collection(fb.db, 'users', uid, 'chats');

export async function loadChats(uid) {
  const { F } = fb;
  const q = F.query(chatsCol(uid), F.orderBy('updatedAt', 'desc'), F.limit(150));
  const snap = await F.getDocs(q);
  return snap.docs.map(d => ({ id: d.id, ...d.data() }));
}
export async function saveChat(uid, chat) {
  const msgs = (chat.messages || []).slice(-200).map(m => ({
    role: m.role, content: String(m.content || '').slice(0, 20000), ts: m.ts || Date.now(),
    ...(m.media?.length ? { media: m.media.map(x => ({ type: x.type, name: x.name || '' })) } : {})
  }));
  await fb.F.setDoc(fb.F.doc(chatsCol(uid), chat.id), {
    title: chat.title, createdAt: chat.createdAt, updatedAt: chat.updatedAt, messages: msgs
  });
}
export async function deleteChat(uid, id) { await fb.F.deleteDoc(fb.F.doc(chatsCol(uid), id)); }

// ------------------------------------------------------------------ استدعاء الخادم (Cloud Function)
export async function callChat(messages) {
  const fn = fb.N.httpsCallable(fb.fns, 'chat', { timeout: 120000 });
  const r = await fn({ messages });
  return r.data; // { text, provider }
}

// ------------------------------------------------------------------ الأدمن
export async function adminDocExists() {
  const s = await fb.F.getDoc(fb.F.doc(fb.db, 'config', 'admin'));
  return s.exists() ? s.data() : null;
}
export async function claimAdmin(user) {
  const { F } = fb;
  await F.setDoc(F.doc(fb.db, 'config', 'admin'), { uid: user.uid, email: user.email, createdAt: Date.now() });
}
export async function isAdmin(user) {
  const d = await adminDocExists();
  return !!(d && user && d.uid === user.uid);
}
export async function getPublicFlags() {
  try {
    const s = await fb.F.getDoc(fb.F.doc(fb.db, 'config', 'public'));
    return s.exists() ? s.data() : {};
  } catch { return {}; }
}
// keys: { gemini?, groq?, openrouter?, models? } — تُكتب في وثيقة لا يقرؤها إلا الأدمن والخادم
export async function saveSecrets(keys) {
  const { F } = fb;
  await F.setDoc(F.doc(fb.db, 'config', 'secrets'), keys, { merge: true });
  const flags = {};
  for (const k of ['gemini', 'groq', 'openrouter']) if (keys[k]) flags[k] = true;
  if (Object.keys(flags).length) await F.setDoc(F.doc(fb.db, 'config', 'public'), flags, { merge: true });
}
export async function adminStats() {
  const { F } = fb;
  const q = F.query(F.collection(fb.db, 'users'), F.orderBy('messageCount', 'desc'), F.limit(500));
  const snap = await F.getDocs(q);
  return snap.docs.map(d => {
    const x = d.data();
    return {
      uid: d.id, email: x.email, name: x.name, avatar: x.avatar,
      messageCount: x.messageCount || 0, sessionCount: x.sessionCount || 0,
      lastActive: x.lastActive?.toMillis ? x.lastActive.toMillis() : 0
    };
  });
}

// الوضع المبسّط: قراءة المفاتيح من Firestore في المتصفح (تعمل فقط إذا سمحت القواعد firestore.rules.simple)
export async function getSecretsForClient() {
  const s = await fb.F.getDoc(fb.F.doc(fb.db, 'config', 'secrets'));
  return s.exists() ? s.data() : null;
}

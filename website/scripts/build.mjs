import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const siteRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(siteRoot, '..');
const srcDir = path.join(siteRoot, 'src');
const distDir = path.join(siteRoot, 'dist');
const barSrc = path.join(repoRoot, 'dist', 'octobbtools.bar');
const catalogPath = path.join(repoRoot, 'app', 'native', 'assets', 'catalog.json');

if (!fs.existsSync(barSrc)) {
  throw new Error(`Missing BAR artifact: ${barSrc}. Run python app/build_app.py first.`);
}
if (!fs.existsSync(catalogPath)) {
  throw new Error(`Missing catalog.json: ${catalogPath}.`);
}

fs.rmSync(distDir, { recursive: true, force: true });
fs.cpSync(srcDir, distDir, { recursive: true });

// Sync verified Alipay / WeChat sponsor QR images from the BB10 app assets (single source of truth)
const supportSrc = path.join(repoRoot, 'app', 'native', 'assets', 'support');
const supportDst = path.join(distDir, 'site-assets', 'support');
if (fs.existsSync(supportSrc)) {
  fs.mkdirSync(supportDst, { recursive: true });
  for (const name of fs.readdirSync(supportSrc)) {
    if (name.endsWith('.png')) {
      fs.copyFileSync(path.join(supportSrc, name), path.join(supportDst, name));
    }
  }
}

// Sync 16:9 desktop website walkthrough video, poster & VTT subtitles when available
const demoDir = path.join(repoRoot, 'docs', 'recordings', 'octobbtools-showcase-web');
const mediaDst = path.join(distDir, 'site-assets', 'media');
if (fs.existsSync(demoDir)) {
  fs.mkdirSync(mediaDst, { recursive: true });
  const mp4Files = fs.readdirSync(demoDir).filter((n) => n.endsWith('.mp4') && !n.startsWith('body-'));
  if (mp4Files.length > 0) {
    fs.copyFileSync(path.join(demoDir, mp4Files[0]), path.join(mediaDst, 'octobbtools-demo.mp4'));
  }
  const posterSrc = path.join(demoDir, 'cover.png');
  if (fs.existsSync(posterSrc)) {
    fs.copyFileSync(posterSrc, path.join(mediaDst, 'octobbtools-demo-poster.png'));
  }
  const vttSrc = path.join(demoDir, 'subtitles.vtt');
  if (fs.existsSync(vttSrc)) {
    fs.copyFileSync(vttSrc, path.join(mediaDst, 'octobbtools-demo.vtt'));
  }
}

const barBytes = fs.readFileSync(barSrc);
const barSha = crypto.createHash('sha256').update(barBytes).digest('hex');
const barMb = `${(barBytes.length / (1024 * 1024)).toFixed(2)} MB`;
const catalog = JSON.parse(fs.readFileSync(catalogPath, 'utf-8'));
const byId = Object.fromEntries(catalog.items.map((item) => [item.id, item]));

const barDesc = fs.readFileSync(path.join(repoRoot, 'app', 'native', 'bar-descriptor.xml'), 'utf-8');
const verNum = (barDesc.match(/<versionNumber>([^<]+)<\/versionNumber>/) || [])[1] || '1.0.0';
const buildId = (barDesc.match(/<buildId>([^<]+)<\/buildId>/) || [])[1] || '16';
const appVersion = `${verNum}.${buildId}`;

const authPkg = path.join(repoRoot, 'dist', 'packages', 'auth');
const authLocal = 'C:\\LifeSpace\\bb10-authenticator\\dist\\bb10-authenticator.bar';
const authSize = byId.auth?.size || 109207;
const authSha = byId.auth?.sha256 || '';
const authKb = `${Math.round(authSize / 1024)} KB`;

const browserSize = byId.browser?.size || 63340534;
const browserSha = byId.browser?.sha256 || '';
const browserMb = `${(browserSize / (1024 * 1024)).toFixed(1)} MB`;
const browserVersion = byId.browser.version;
const parts = /^(\d+\.\d+\.\d+)\.(\d+)$/.exec(browserVersion);
if (!parts) throw new Error('Invalid browser version in catalog');
const browserUrl = `https://github.com/Octo-o-o-o/BB-Chromium/releases/download/v${parts[1]}-build${parts[2]}/bb10-browser.bar`;

const sachesiLocal = 'C:\\LifeSpace\\bbq10\\tools\\Sachesi2.0.4-Windows.zip';
let sachesiSize = 26403562;
let sachesiSha = '5d067cce2c6796fcec6fb0cc7f45bea77c0de32dc6cac52618ca99806aa724c1';
if (fs.existsSync(sachesiLocal)) {
  const sBytes = fs.readFileSync(sachesiLocal);
  sachesiSize = sBytes.length;
  sachesiSha = crypto.createHash('sha256').update(sBytes).digest('hex');
}
const sachesiMb = `${(sachesiSize / (1024 * 1024)).toFixed(1)} MB`;
const sachesiUrl = 'https://bb10-downloads.octoooo.com/bbtools/tools/Sachesi2.0.4-Windows.zip';

const downloadsDir = path.join(distDir, 'downloads');
fs.mkdirSync(downloadsDir, { recursive: true });
fs.copyFileSync(barSrc, path.join(downloadsDir, 'octobbtools.bar'));
const authSrc = fs.existsSync(authPkg) ? authPkg : authLocal;
if (!fs.existsSync(authSrc)) {
  throw new Error(`Missing bb10-authenticator.bar artifact: checked ${authPkg} and ${authLocal}`);
}
const authBytes = fs.readFileSync(authSrc);
const actualAuthSha = crypto.createHash('sha256').update(authBytes).digest('hex');
if (authSha && actualAuthSha !== authSha) {
  throw new Error(`bb10-authenticator.bar SHA-256 mismatch: ${actualAuthSha} != ${authSha}`);
}
fs.writeFileSync(path.join(downloadsDir, 'bb10-authenticator.bar'), authBytes);

const checksums = [
  `${barSha}  octobbtools.bar`,
  authSha ? `${authSha}  bb10-authenticator.bar` : null,
  browserSha ? `${browserSha}  bb10-browser.bar` : null,
  `${sachesiSha}  Sachesi2.0.4-Windows.zip`,
].filter(Boolean).join('\n') + '\n';
fs.writeFileSync(path.join(downloadsDir, 'SHA256SUMS.txt'), checksums, 'utf-8');

const releaseMeta = {
  package_id: 'com.octoooo.octobbtools',
  name: 'OctoBBTools',
  version: appVersion,
  license: 'PolyForm-Noncommercial-1.0.0',
  repository: 'https://github.com/Octo-o-o-o/OctoBBTools',
  file: 'octobbtools.bar',
  size: barBytes.length,
  sha256: barSha,
  bundled: catalog.items.filter((i) => i.bundled).map((i) => i.id),
  mirrors: {
    authenticator: {
      name: 'BB10 验证器 (BB10 Authenticator)',
      package_id: byId.auth?.package_name || 'com.octoooo.bb10auth',
      version: byId.auth?.version || '1.0.0.3',
      license: 'PolyForm-Noncommercial-1.0.0',
      repository: 'https://github.com/Octo-o-o-o/bb10-authenticator',
      file: 'bb10-authenticator.bar',
      url: 'https://bbtools.octoooo.com/downloads/bb10-authenticator.bar',
      size: authSize,
      sha256: authSha,
    },
    browser: {
      name: 'BB-Chromium',
      package_id: byId.browser?.package_name || 'com.octoooo.bb10browser',
      version: browserVersion,
      license: 'PolyForm-Noncommercial-1.0.0',
      repository: 'https://github.com/Octo-o-o-o/BB-Chromium',
      file: 'bb10-browser.bar',
      url: browserUrl,
      size: browserSize,
      sha256: browserSha,
    },
    sachesi_windows: {
      name: 'Sachesi 2.0.4 (Windows)',
      file: 'Sachesi2.0.4-Windows.zip',
      url: sachesiUrl,
      upstream: 'https://github.com/xsacha/Sachesi/releases/tag/2.0.4',
      size: sachesiSize,
      sha256: sachesiSha,
    },
  },
  catalog: catalog.items.map(({ id, title, section, kind, bundled, package_name, version, size, sha256 }) => ({
    id,
    title,
    section,
    kind,
    bundled,
    package_id: package_name || '',
    version: version || 'builtin',
    size,
    sha256,
  })),
};
fs.writeFileSync(path.join(downloadsDir, 'release.json'), JSON.stringify(releaseMeta, null, 2) + '\n', 'utf-8');

const indexPath = path.join(distDir, 'index.html');
let html = fs.readFileSync(indexPath, 'utf-8');
const cssHash = crypto.createHash('sha256').update(fs.readFileSync(path.join(distDir, 'styles.css'))).digest('hex').slice(0, 8);
const jsHash = crypto.createHash('sha256').update(fs.readFileSync(path.join(distDir, 'app.js'))).digest('hex').slice(0, 8);
const replacements = {
  '__VERSION__': appVersion,
  '__CSS_HASH__': cssHash,
  '__JS_HASH__': jsHash,
  '__BAR_MB__': barMb,
  '__BAR_SHA256__': barSha,
  '__RECORDER_VER__': byId.recorder?.version || '0.1.0.3',
  '__VOLTE_VER__': byId.volte?.version || '0.2.10.0',
  '__AUTH_VER__': byId.auth?.version || '1.0.0.3',
  '__AUTH_KB__': authKb,
  '__AUTH_SHA256__': authSha || actualAuthSha,
  '__BROWSER_VER__': browserVersion,
  '__BROWSER_MB__': browserMb,
  '__BROWSER_URL__': browserUrl,
  '__SACHESI_MB__': sachesiMb,
};
for (const [key, val] of Object.entries(replacements)) {
  html = html.split(key).join(val);
}
const leaked = html.match(/__[A-Z0-9_]+__/g);
if (leaked) {
  throw new Error(`Unreplaced placeholder(s) in index.html: ${[...new Set(leaked)].join(', ')}`);
}
fs.writeFileSync(indexPath, html, 'utf-8');

// Build static English page (/en/index.html) from the same source so Google/Bing index both languages without JS.
const enJsonLd = JSON.stringify({
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'Organization',
      '@id': 'https://octoooo.com/#organization',
      name: 'OctoLab',
      alternateName: 'OctoLab Studio',
      url: 'https://octoooo.com',
      email: 'mailto:octoooo@octoooo.com',
      sameAs: ['https://github.com/Octo-o-o-o'],
    },
    {
      '@type': 'WebSite',
      '@id': 'https://bbtools.octoooo.com/en/#website',
      name: 'OctoBBTools',
      alternateName: 'All-in-One BlackBerry 10 Toolkit',
      url: 'https://bbtools.octoooo.com/en/',
      inLanguage: 'en',
      publisher: { '@id': 'https://octoooo.com/#organization' },
    },
    {
      '@type': 'SoftwareApplication',
      '@id': 'https://bbtools.octoooo.com/en/#software',
      name: 'OctoBBTools',
      alternateName: 'All-in-One BlackBerry 10 Toolkit',
      url: 'https://bbtools.octoooo.com/en/',
      downloadUrl: 'https://bbtools.octoooo.com/downloads/octobbtools.bar',
      softwareVersion: appVersion,
      applicationCategory: 'UtilitiesApplication',
      operatingSystem: 'BlackBerry 10 (OS 10.3.3.3216)',
      softwareRequirements: 'BlackBerry 10 OS 10.3.3.3216, AutoRoot V4',
      license: 'https://github.com/Octo-o-o-o/OctoBBTools/blob/main/LICENSE',
      isAccessibleForFree: true,
      inLanguage: ['en', 'zh-CN'],
      description: 'All-in-one toolkit for BlackBerry 10 (Q10, Q20 / Classic, Passport): built-in stock Weather, Maps, Voice Input, Hub Email, custom TrueType CJK system fonts, and BAR installer, plus offline Call Recorder, BB10 VoLTE, 2FA Authenticator, and optional BB-Chromium 120.',
      featureList: [
        'Stock Weather live forecast & lock-screen card restoration',
        'Stock Maps location, search autocomplete, and GPS-aligned routing',
        'Hold key 0 or Voice key dictation (free Edge built in, plus DeepSeek/Azure/custom APIs)',
        'On-device BlackBerry Hub IMAP/SMTP email wizard',
        'Custom TrueType (.ttf) CJK system font installer with one-tap stock restore',
        'On-device user BAR package sideloader with system-app protection',
        'Bundled offline companion apps: Call Recorder, BB10 VoLTE, zero-network BB10 Authenticator (2FA)',
        'Optional SHA-256 verified BB-Chromium 120 modern browser',
      ],
      screenshot: 'https://bbtools.octoooo.com/site-assets/og-card-en.png',
      author: { '@id': 'https://octoooo.com/#organization' },
      offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' },
    },
    {
      '@type': 'HowTo',
      '@id': 'https://bbtools.octoooo.com/en/#install-guide',
      name: 'Install OctoBBTools on BlackBerry 10 in Three Steps',
      description: 'Install and enable OctoBBTools on a BlackBerry 10.3.3.3216 (Q10, Q20, Passport) phone with AutoRoot V4.',
      inLanguage: 'en',
      step: [
        {
          '@type': 'HowToStep',
          position: 1,
          name: 'Download OctoBBTools.bar',
          text: 'Download the latest octobbtools.bar containing Weather, Maps, Voice Input, Hub Email, System Font, Call Recorder, BB10 VoLTE, and BB10 Authenticator, and verify its SHA-256 checksum.',
          url: 'https://bbtools.octoooo.com/en/#install',
        },
        {
          '@type': 'HowToStep',
          position: 2,
          name: 'Install onto Your Phone',
          text: 'Install on-device using BARinstaller or drag octobbtools.bar into Sachesi over USB.',
          url: 'https://bbtools.octoooo.com/en/#install',
        },
        {
          '@type': 'HowToStep',
          position: 3,
          name: 'Open and Tap Install All',
          text: 'Wait for the Root Ready notice after reboot, allow the initial permission prompt, and tap Install All to enable built-in tools and companion apps.',
          url: 'https://bbtools.octoooo.com/en/#install',
        },
      ],
    },
    {
      '@type': 'VideoObject',
      '@id': 'https://bbtools.octoooo.com/en/#walkthrough-video',
      name: 'OctoBBTools Full Video Walkthrough',
      description: '1 minute 58 second walkthrough covering stock Weather, Maps, Voice Input, Hub Email, companion apps, and installation on BlackBerry 10.',
      thumbnailUrl: 'https://bbtools.octoooo.com/site-assets/media/octobbtools-demo-poster.png',
      contentUrl: 'https://bb10-downloads.octoooo.com/bbtools/media/octobbtools-demo.mp4',
      uploadDate: '2026-12-01T00:00:00+08:00',
      duration: 'PT1M58S',
      inLanguage: 'zh-CN',
      hasPart: [
        { '@type': 'Clip', name: 'Overview', startOffset: 0, endOffset: 20, url: 'https://bbtools.octoooo.com/en/#top' },
        { '@type': 'Clip', name: 'Weather & Maps', startOffset: 20, endOffset: 38, url: 'https://bbtools.octoooo.com/en/#system' },
        { '@type': 'Clip', name: 'Voice Input', startOffset: 38, endOffset: 56, url: 'https://bbtools.octoooo.com/en/#system' },
        { '@type': 'Clip', name: 'Hub Email', startOffset: 56, endOffset: 74, url: 'https://bbtools.octoooo.com/en/#system' },
        { '@type': 'Clip', name: 'Apps', startOffset: 74, endOffset: 95, url: 'https://bbtools.octoooo.com/en/#apps' },
        { '@type': 'Clip', name: 'Install', startOffset: 95, endOffset: 118, url: 'https://bbtools.octoooo.com/en/#install' },
      ],
    },
  ],
}, null, 2);

let enHtml = html
  .replace('<html lang="zh-CN" data-lang="zh" data-theme="light">', '<html lang="en" data-lang="en" data-theme="light">')
  .replace(/<title>[\s\S]*?<\/title>/, '<title>OctoBBTools — All-in-One BlackBerry 10 Toolkit (Q10 / Q20 / Passport) · OctoLab</title>')
  .replace(/<meta name="description" content="[^"]*">/, '<meta name="description" content="All-in-one BlackBerry 10 (10.3.3) toolkit for Q10, Q20 &amp; Passport: stock Weather, Maps, Voice Input, Hub Email, CJK Fonts, BAR installer, Call Recorder, VoLTE &amp; 2FA.">')
  .replace(/<meta name="keywords" content="[^"]*">/, '<meta name="keywords" content="OctoBBTools,BlackBerry 10,BB10 toolkit,BlackBerry Q10,BlackBerry Q20,BlackBerry Classic,BlackBerry Passport,AutoRoot V4,BB10 weather fix,BB10 maps fix,BB10 voice input,BlackBerry Hub email,BB10 system font,BB10 call recorder,BB10 VoLTE,BB10 authenticator,BB-Chromium,OctoLab">')
  .replace(/<meta name="author" content="[^"]*">/, '<meta name="author" content="OctoLab">')
  .replace('<link rel="canonical" href="https://bbtools.octoooo.com/">', '<link rel="canonical" href="https://bbtools.octoooo.com/en/">')
  .replace('<meta property="og:site_name" content="OctoBBTools · 千手实验室">', '<meta property="og:site_name" content="OctoBBTools · OctoLab">')
  .replace(/<meta property="og:title" content="[^"]*">/, '<meta property="og:title" content="OctoBBTools — All-in-One BlackBerry 10 Toolkit (Q10 / Q20 / Passport)">')
  .replace(/<meta property="og:description" content="[^"]*">/, '<meta property="og:description" content="Built-in stock Weather, Maps, Voice Input, Hub Email, CJK Fonts &amp; BAR installer, plus offline Call Recorder, BB10 VoLTE, 2FA &amp; optional BB-Chromium. Free noncommercial OSS.">')
  .replace('<meta property="og:url" content="https://bbtools.octoooo.com/">', '<meta property="og:url" content="https://bbtools.octoooo.com/en/">')
  .replace('<meta property="og:locale" content="zh_CN">', '<meta property="og:locale" content="en_US">')
  .replace('<meta property="og:locale:alternate" content="en_US">', '<meta property="og:locale:alternate" content="zh_CN">')
  .replace('<meta property="og:image" content="https://bbtools.octoooo.com/site-assets/og-card.png">', '<meta property="og:image" content="https://bbtools.octoooo.com/site-assets/og-card-en.png">')
  .replace(/<meta property="og:image:alt" content="[^"]*">/, '<meta property="og:image:alt" content="OctoBBTools all-in-one BlackBerry 10 toolkit overview and device UI preview">')
  .replace(/<meta name="twitter:title" content="[^"]*">/, '<meta name="twitter:title" content="OctoBBTools — All-in-One BlackBerry 10 Toolkit">')
  .replace(/<meta name="twitter:description" content="[^"]*">/, '<meta name="twitter:description" content="Stock Weather, Maps, Voice Input, Hub Email, CJK Fonts &amp; BAR installer built in, plus offline Call Recorder, BB10 VoLTE, 2FA &amp; BB-Chromium.">')
  .replace('<meta name="twitter:image" content="https://bbtools.octoooo.com/site-assets/og-card.png">', '<meta name="twitter:image" content="https://bbtools.octoooo.com/site-assets/og-card-en.png">')
  .replace(/<meta name="twitter:image:alt" content="[^"]*">/, '<meta name="twitter:image:alt" content="OctoBBTools all-in-one BlackBerry 10 toolkit overview and device UI preview">')
  .replace(/<!-- seo:jsonld:start -->[\s\S]*?<!-- seo:jsonld:end -->/, `<!-- seo:jsonld:start -->\n  <script type="application/ld+json">\n${enJsonLd}\n  </script>\n  <!-- seo:jsonld:end -->`)
  .replace(
    '<a id="langToggle" class="tool-btn" href="/en/" hreflang="en" lang="en" aria-label="Switch to English">EN</a>',
    '<a id="langToggle" class="tool-btn" href="/" hreflang="zh-CN" lang="zh-CN" aria-label="切换为中文">中文</a>'
  )
  .replace('aria-label="GitHub 源码仓库"', 'aria-label="GitHub Repository"')
  .replace('aria-label="切换深浅色主题" title="切换深浅色主题"', 'aria-label="Toggle color theme" title="Toggle color theme"')
  .replace('title="查看视频说明 (01:58)"', 'title="Watch video walkthrough (01:58)"')
  .replace('// 单包执行通道', '// Single-BAR Execution Bridge')
  .replace('alt="给作者买些Token收款二维码"', 'alt="Sponsor QR code for Alipay and WeChat Pay"')
  .replace('<span class="sponsor-qr-badge" data-sponsor-label>支付宝 · 自选金额</span>', '<span class="sponsor-qr-badge" data-sponsor-label>Alipay · Custom</span>')
  .replace('<p class="sponsor-qr-hint" data-sponsor-hint>请用支付宝扫码，自行填写金额，并在支付应用中核对收款人。</p>', '<p class="sponsor-qr-hint" data-sponsor-hint>Scan with Alipay and enter any amount. Please verify recipient in your payment app.</p>')
  .replaceAll('href="https://bb10-volte.octoooo.com"', 'href="https://bb10-volte.octoooo.com/en/"')
  .replaceAll('href="https://bb10-volte.octoooo.com/"', 'href="https://bb10-volte.octoooo.com/en/"')
  .replaceAll('href="https://bb10-volte.octoooo.com/guide.html#prepare"', 'href="https://bb10-volte.octoooo.com/en/guide.html#prepare"')
  .replaceAll('href="https://qcom-volte.octoooo.com/"', 'href="https://qcom-volte.octoooo.com/en/"')
  .replace(
    /<([a-z0-9]+)\b([^>]*\bdata-zh="([^"]*)"[^>]*\bdata-en="([^"]*)"[^>]*)>([^<]*)<\/\1>/gi,
    (_m, tag, attrs, _zh, en) => `<${tag}${attrs}>${en}</${tag}>`
  );

const enDir = path.join(distDir, 'en');
fs.mkdirSync(enDir, { recursive: true });
fs.writeFileSync(path.join(enDir, 'index.html'), enHtml, 'utf-8');

// Auto-generate community language pages (/<code >/index.html) from website/i18n/*.json
const i18nDir = path.join(siteRoot, 'i18n');
const escapeHtmlText = (s) => String(s)
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;');
const escapeAttr = (s) => escapeHtmlText(s).replace(/"/g, '&quot;');
const unescapeHtmlText = (s) => String(s)
  .replace(/&amp;/g, '&')
  .replace(/&lt;/g, '<')
  .replace(/&gt;/g, '>')
  .replace(/&quot;/g, '"')
  .replace(/&#39;/g, "'");

const extraLangs = [];
let enPack = { meta: {}, ui: {}, strings: {} };
if (fs.existsSync(i18nDir)) {
  const enPackPath = path.join(i18nDir, 'en.json');
  if (fs.existsSync(enPackPath)) {
    enPack = JSON.parse(fs.readFileSync(enPackPath, 'utf-8'));
  }
  const files = fs.readdirSync(i18nDir).filter((n) => n.endsWith('.json')).sort();
  for (const name of files) {
    const code = name.slice(0, -5);
    if (code === 'en' || code === 'zh') continue;
    const pack = JSON.parse(fs.readFileSync(path.join(i18nDir, name), 'utf-8'));
    const metaInfo = pack._meta || {};
    const htmlLang = metaInfo.html_lang || code;
    const dir = metaInfo.direction || 'ltr';
    const ogLocale = metaInfo.og_locale || code;
    const m = { ...(enPack.meta || {}), ...(pack.meta || {}) };
    const uiStrings = { ...(enPack.ui || {}), ...(pack.ui || {}) };
    const strings = { ...(enPack.strings || {}), ...(pack.strings || {}) };

    const commJsonLd = enJsonLd
      .replaceAll('https://bbtools.octoooo.com/en/', `https://bbtools.octoooo.com/${code}/`)
      .replaceAll('"inLanguage": "en"', `"inLanguage": ${JSON.stringify(htmlLang)}`);

    let pageHtml = enHtml
      .replace('<html lang="en" data-lang="en" data-theme="light">', `<html lang="${escapeAttr(htmlLang)}" data-lang="${escapeAttr(code)}" dir="${escapeAttr(dir)}" data-theme="light">`)
      .replace(/<title>[\s\S]*?<\/title>/, `<title>${escapeHtmlText(m.title)}</title>`)
      .replace(/<meta name="description" content="[^"]*">/, `<meta name="description" content="${escapeAttr(m.description)}">`)
      .replace(/<meta name="keywords" content="[^"]*">/, `<meta name="keywords" content="${escapeAttr(m.keywords)}">`)
      .replace('<link rel="canonical" href="https://bbtools.octoooo.com/en/">', `<link rel="canonical" href="https://bbtools.octoooo.com/${escapeAttr(code)}/">`)
      .replace(/<meta property="og:site_name" content="[^"]*">/, `<meta property="og:site_name" content="${escapeAttr(m.og_site_name)}">`)
      .replace(/<meta property="og:title" content="[^"]*">/, `<meta property="og:title" content="${escapeAttr(m.og_title)}">`)
      .replace(/<meta property="og:description" content="[^"]*">/, `<meta property="og:description" content="${escapeAttr(m.og_description)}">`)
      .replace('<meta property="og:url" content="https://bbtools.octoooo.com/en/">', `<meta property="og:url" content="https://bbtools.octoooo.com/${escapeAttr(code)}/">`)
      .replace('<meta property="og:locale" content="en_US">', `<meta property="og:locale" content="${escapeAttr(ogLocale)}">`)
      .replace(/<meta property="og:image:alt" content="[^"]*">/, `<meta property="og:image:alt" content="${escapeAttr(m.og_image_alt)}">`)
      .replace(/<meta name="twitter:title" content="[^"]*">/, `<meta name="twitter:title" content="${escapeAttr(m.twitter_title)}">`)
      .replace(/<meta name="twitter:description" content="[^"]*">/, `<meta name="twitter:description" content="${escapeAttr(m.twitter_description)}">`)
      .replace(/<meta name="twitter:image:alt" content="[^"]*">/, `<meta name="twitter:image:alt" content="${escapeAttr(m.og_image_alt)}">`)
      .replace(/<!-- seo:jsonld:start -->[\s\S]*?<!-- seo:jsonld:end -->/, `<!-- seo:jsonld:start -->\n  <script type="application/ld+json">\n${commJsonLd}\n  </script>\n  <!-- seo:jsonld:end -->`)
      .replace('aria-label="GitHub Repository"', `aria-label="${escapeAttr(m.aria_github)}"`)
      .replace('aria-label="Toggle color theme" title="Toggle color theme"', `aria-label="${escapeAttr(m.aria_theme)}" title="${escapeAttr(m.aria_theme)}"`)
      .replace('title="Watch video walkthrough (01:58)"', `title="${escapeAttr(m.video_title)}"`)
      .replace('// Single-BAR Execution Bridge', m.code_comment_bridge)
      .replace('alt="Sponsor QR code for Alipay and WeChat Pay"', `alt="${escapeAttr(m.sponsor_qr_alt)}"`)
      .replace('<span class="sponsor-qr-badge" data-sponsor-label>Alipay · Custom</span>', `<span class="sponsor-qr-badge" data-sponsor-label>${escapeHtmlText(m.sponsor_label_default)}</span>`)
      .replace('<p class="sponsor-qr-hint" data-sponsor-hint>Scan with Alipay and enter any amount. Please verify recipient in your payment app.</p>', `<p class="sponsor-qr-hint" data-sponsor-hint>${escapeHtmlText(m.sponsor_hint_default)}</p>`)
      .replace(
        /<([a-z0-9]+)\b([^>]*\bdata-zh="([^"]*)"[^>]*\bdata-en="([^"]*)"[^>]*)>([^<]*)<\/\1>/gi,
        (_m, tag, attrs, _zh, enAttr) => {
          const decodedKey = unescapeHtmlText(enAttr);
          const translated = Object.prototype.hasOwnProperty.call(strings, decodedKey) ? strings[decodedKey] : decodedKey;
          return `<${tag}${attrs}>${escapeHtmlText(translated)}</${tag}>`;
        }
      )
      .replace('</body>', `<script id="site-i18n" type="application/json">${JSON.stringify(uiStrings).replace(/</g, '\\u003c')}</script>\n</body>`);

    extraLangs.push({ code, htmlLang, pageHtml });
  }
}

if (extraLangs.length > 0) {
  const extraHreflangs = extraLangs
    .map((l) => `  <link rel="alternate" hreflang="${escapeAttr(l.htmlLang)}" href="https://bbtools.octoooo.com/${escapeAttr(l.code)}/">`)
    .join('\n') + '\n';
  const injectHreflangs = (doc) => doc.replace(
    '  <link rel="alternate" hreflang="x-default"',
    `${extraHreflangs}  <link rel="alternate" hreflang="x-default"`
  );

  fs.writeFileSync(indexPath, injectHreflangs(html), 'utf-8');
  fs.writeFileSync(path.join(enDir, 'index.html'), injectHreflangs(enHtml), 'utf-8');
  for (const lang of extraLangs) {
    const langDir = path.join(distDir, lang.code);
    fs.mkdirSync(langDir, { recursive: true });
    fs.writeFileSync(path.join(langDir, 'index.html'), injectHreflangs(lang.pageHtml), 'utf-8');
  }

  const today = new Date().toISOString().slice(0, 10);
  const altLines = [
    '    <xhtml:link rel="alternate" hreflang="zh-CN" href="https://bbtools.octoooo.com/"/>',
    '    <xhtml:link rel="alternate" hreflang="en" href="https://bbtools.octoooo.com/en/"/>',
    ...extraLangs.map((l) => `    <xhtml:link rel="alternate" hreflang="${escapeAttr(l.htmlLang)}" href="https://bbtools.octoooo.com/${escapeAttr(l.code)}/"/>`),
    '    <xhtml:link rel="alternate" hreflang="x-default" href="https://bbtools.octoooo.com/"/>',
  ].join('\n');
  const locs = [
    'https://bbtools.octoooo.com/',
    'https://bbtools.octoooo.com/en/',
    ...extraLangs.map((l) => `https://bbtools.octoooo.com/${l.code}/`),
  ];
  const sitemapXml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n` +
    locs.map((loc) => `  <url>\n    <loc>${loc}</loc>\n    <lastmod>${today}</lastmod>\n${altLines}\n  </url>`).join('\n') +
    '\n</urlset>\n';
  fs.writeFileSync(path.join(distDir, 'sitemap.xml'), sitemapXml, 'utf-8');
}

const langSummary = ['zh', 'en', ...extraLangs.map((l) => l.code)].join(' + ');
console.log(`Built website v${appVersion} -> ${distDir} (${langSummary}, octobbtools.bar ${barBytes.length} bytes, sha256=${barSha.slice(0, 12)}...)`);

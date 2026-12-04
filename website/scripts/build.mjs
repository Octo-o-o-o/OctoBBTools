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
  '__VOLTE_VER__': byId.volte?.version || '0.2.8.0',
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
console.log(`Built website v${appVersion} -> ${distDir} (octobbtools.bar ${barBytes.length} bytes, sha256=${barSha.slice(0, 12)}...)`);

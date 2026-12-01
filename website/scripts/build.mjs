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

const barBytes = fs.readFileSync(barSrc);
const barSha = crypto.createHash('sha256').update(barBytes).digest('hex');
const barMb = `${(barBytes.length / (1024 * 1024)).toFixed(2)} MB`;
const catalog = JSON.parse(fs.readFileSync(catalogPath, 'utf-8'));
const byId = Object.fromEntries(catalog.items.map((item) => [item.id, item]));

const downloadsDir = path.join(distDir, 'downloads');
fs.mkdirSync(downloadsDir, { recursive: true });
fs.copyFileSync(barSrc, path.join(downloadsDir, 'octobbtools.bar'));

const checksums = `${barSha}  octobbtools.bar\n`;
fs.writeFileSync(path.join(downloadsDir, 'SHA256SUMS.txt'), checksums, 'utf-8');

const releaseMeta = {
  package_id: 'com.octoooo.octobbtools',
  name: 'OctoBBTools',
  version: '1.0.0.4',
  file: 'octobbtools.bar',
  size: barBytes.length,
  sha256: barSha,
  bundled: catalog.items.filter((i) => i.bundled).map((i) => i.id),
  catalog: catalog.items.map(({ id, title, section, kind, bundled, version, size, sha256 }) => ({
    id,
    title,
    section,
    kind,
    bundled,
    version: version || 'builtin',
    size,
    sha256,
  })),
};
fs.writeFileSync(path.join(downloadsDir, 'release.json'), JSON.stringify(releaseMeta, null, 2) + '\n', 'utf-8');

const indexPath = path.join(distDir, 'index.html');
let html = fs.readFileSync(indexPath, 'utf-8');
const replacements = {
  '__VERSION__': '1.0.0.4',
  '__BAR_MB__': barMb,
  '__BAR_SHA256__': barSha,
  '__RECORDER_VER__': byId.recorder?.version || '0.1.0.2',
  '__VOLTE_VER__': byId.volte?.version || '0.2.7.0',
  '__BROWSER_VER__': byId.browser?.version || '2.0.0.4',
};
for (const [key, val] of Object.entries(replacements)) {
  html = html.split(key).join(val);
}
fs.writeFileSync(indexPath, html, 'utf-8');
console.log(`Built website -> ${distDir} (octobbtools.bar ${barBytes.length} bytes, sha256=${barSha.slice(0, 12)}...)`);

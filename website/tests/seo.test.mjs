import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const dist = path.join(root, 'dist');

function parseJsonLd(html, label) {
  const match = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/);
  assert.ok(match, `${label}: missing JSON-LD block`);
  return JSON.parse(match[1]);
}

test('dist contains bilingual index pages, OG images, sitemap, robots, llms.txt and IndexNow key', () => {
  const required = [
    'index.html',
    'en/index.html',
    '404.html',
    'robots.txt',
    'sitemap.xml',
    'llms.txt',
    '_headers',
    '2dc8c28fdadaa3294ffd88137635f3d3.txt',
    'site-assets/og-card.png',
    'site-assets/og-card-en.png',
  ];
  for (const rel of required) {
    const full = path.join(dist, rel);
    assert.ok(fs.existsSync(full), `missing ${rel}`);
    assert.ok(fs.statSync(full).size > 0, `empty ${rel}`);
  }
  const key = fs.readFileSync(path.join(dist, '2dc8c28fdadaa3294ffd88137635f3d3.txt'), 'utf8').trim();
  assert.equal(key, '2dc8c28fdadaa3294ffd88137635f3d3');
});

test('Chinese and English pages have valid canonical, hreflang, OG, Twitter and JSON-LD metadata', () => {
  const zh = fs.readFileSync(path.join(dist, 'index.html'), 'utf8');
  const en = fs.readFileSync(path.join(dist, 'en/index.html'), 'utf8');

  assert.match(zh, /<html lang="zh-CN" data-lang="zh"/);
  assert.match(en, /<html lang="en" data-lang="en"/);
  assert.ok(zh.includes('<link rel="canonical" href="https://bbtools.octoooo.com/">'));
  assert.ok(en.includes('<link rel="canonical" href="https://bbtools.octoooo.com/en/">'));

  for (const [label, html] of [['zh', zh], ['en', en]]) {
    for (const lang of ['zh-CN', 'en', 'x-default']) {
      assert.ok(html.includes(`hreflang="${lang}"`), `${label}: missing hreflang=${lang}`);
    }
    assert.match(html, /meta name="robots" content="index, follow/);
    assert.match(html, /meta property="og:image" content="https:\/\/bbtools\.octoooo\.com\/site-assets\/og-card(?:-en)?\.png"/);
    assert.match(html, /meta name="twitter:card" content="summary_large_image"/);
    assert.ok(!/__[A-Z0-9_]+__/.test(html), `${label}: leaked template placeholder`);
    assert.ok(html.includes('https://bb10-volte.octoooo.com/'), `${label}: missing bb10-volte cross-link`);
    assert.ok(html.includes('https://qcom-volte.octoooo.com/'), `${label}: missing qcom-volte cross-link`);

    const ld = parseJsonLd(html, label);
    assert.equal(ld['@context'], 'https://schema.org');
    const types = ld['@graph'].map((n) => n['@type']);
    for (const requiredType of ['Organization', 'WebSite', 'SoftwareApplication', 'HowTo', 'VideoObject']) {
      assert.ok(types.includes(requiredType), `${label}: JSON-LD missing ${requiredType}`);
    }
  }

  // English page should statically pre-render English hero copy (zero JS needed for indexing)
  assert.ok(en.includes('One BlackBerry 10 Toolkit,'));
  assert.ok(en.includes('Essentials built in, apps on demand.'));
  assert.ok(en.includes('<a id="langToggle" class="tool-btn" href="/" hreflang="zh-CN"'));
  assert.ok(zh.includes('<a id="langToggle" class="tool-btn" href="/en/" hreflang="en"'));
});

test('404 page is noindex and sitemap/robots/wrangler follow SEO hygiene', () => {
  const notFound = fs.readFileSync(path.join(dist, '404.html'), 'utf8');
  assert.match(notFound, /<meta name="robots" content="noindex/);

  const robots = fs.readFileSync(path.join(dist, 'robots.txt'), 'utf8');
  assert.ok(robots.includes('Sitemap: https://bbtools.octoooo.com/sitemap.xml'));

  const sitemap = fs.readFileSync(path.join(dist, 'sitemap.xml'), 'utf8');
  assert.ok(sitemap.includes('<loc>https://bbtools.octoooo.com/</loc>'));
  assert.ok(sitemap.includes('<loc>https://bbtools.octoooo.com/en/</loc>'));
  assert.ok(sitemap.includes('hreflang="zh-CN"'));
  assert.ok(sitemap.includes('hreflang="en"'));
  assert.ok(sitemap.includes('<lastmod>'));

  const wrangler = JSON.parse(fs.readFileSync(path.join(root, 'wrangler.jsonc'), 'utf8'));
  assert.equal(wrangler.workers_dev, false);
});

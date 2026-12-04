/**
 * Audio-First beat-synced Playwright recorder for OctoBBTools 9:16 (1080x1920) Q20 Showcase.
 * - Reads docs/recordings/octobbtools-showcase/build/<segId>-beats.json (produced by synth_tts.mjs).
 * - Measures exact Playwright launch/paint warmup so trimmed raw/<segId>.mp4 frame 0.000s aligns tightly
 *   with t0 = Date.now(), locking every visual beat, scene switch, and highlight to Xiaoxiao's spoken words.
 * - Eliminates long static freeze tails completely (target video duration matches audioDurationMs!).
 */
import http from 'node:http';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..', '..', '..');
const OUT_DIR = path.join(REPO_ROOT, 'docs', 'recordings', 'octobbtools-showcase');
const RAW_DIR = path.join(OUT_DIR, 'raw');
const BUILD_DIR = path.join(OUT_DIR, 'build');
const EVIDENCE_DIR = path.join(OUT_DIR, 'capture-evidence');
const REAL_SHOTS_DIR = path.join(OUT_DIR, 'real-shots');
const SKILL_DIR = process.env.RECORDER_SKILL || path.join(os.homedir(), '.codex', 'skills', 'repo-demo-recorder');

const require = createRequire(import.meta.url);
const { chromium } = require(path.join(SKILL_DIR, 'node_modules', 'playwright'));

const STORY = JSON.parse(fs.readFileSync(path.join(__dirname, 'story.json'), 'utf8'));

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
  '.json': 'application/json; charset=utf-8',
};

function startStaticServer() {
  const server = http.createServer((req, res) => {
    const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
    let filePath;
    if (urlPath.startsWith('/real-shots/')) {
      filePath = path.join(REAL_SHOTS_DIR, urlPath.slice('/real-shots/'.length));
    } else {
      filePath = path.join(__dirname, urlPath === '/' ? 'stage.html' : urlPath.slice(1));
    }
    if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
      res.writeHead(404);
      res.end('Not Found');
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
    fs.createReadStream(filePath).pipe(res);
  });
  return new Promise((resolve) => {
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function hasRealShot(name) {
  const p = path.join(REAL_SHOTS_DIR, name);
  return fs.existsSync(p) && fs.statSync(p).size > 5000;
}

function runFfmpeg(args, label) {
  const res = spawnSync('ffmpeg', args, { encoding: 'utf8' });
  if (res.status !== 0) {
    throw new Error(`ffmpeg failed (${label}):\n${res.stderr}`);
  }
}

function probeDurationMs(filePath) {
  const res = spawnSync('ffprobe', [
    '-v', 'error', '-show_entries', 'format=duration',
    '-of', 'default=nw=1:nk=1', filePath,
  ], { encoding: 'utf8' });
  if (res.status !== 0) throw new Error(`ffprobe failed: ${res.stderr}`);
  return Math.round(parseFloat(res.stdout.trim()) * 1000);
}

async function briefTap(page, x, y, holdMs = 260) {
  await page.evaluate(([tx, ty]) => window.STAGE.setTap(tx, ty, true), [x, y]);
  await page.waitForTimeout(holdMs);
  await page.evaluate(() => window.STAGE.setTap(0, 0, false));
  await page.waitForTimeout(70);
}

async function waitUntil(page, t0, targetMs) {
  const remaining = Math.round(targetMs - (Date.now() - t0));
  if (remaining > 15) {
    await page.waitForTimeout(remaining);
  }
}

async function prepareInitialFrame(page, seg) {
  await page.evaluate((payload) => {
    window.STAGE.setHeader(payload);
    window.STAGE.setHookPill('');
    window.STAGE.setMapFocus('none');
    window.STAGE.highlightAboutCard('none', -1);
    window.STAGE.setBrowserScroll(0);
  }, {
    chapter: seg.chapter,
    title: seg.title,
    takeaway: seg.takeaway,
    pills: seg.pills,
    stepIndex: seg.stepIndex,
    topPill: `Q20 1:1 · v${STORY.version}`,
  });

  if (seg.id === '01-overview') {
    await page.evaluate(() => {
      window.STAGE.showScene('weather');
      window.STAGE.setHookPill('☀ 自带天气 · 恢复实时联网', { top: 'auto', bottom: '86px' });
    });
  } else if (seg.id === '02-weather-map') {
    await page.evaluate(() => {
      const pending = [
        { id: 'weather', section: 'system', title: '系统天气', ready: false, badge: '未启用', detail: '修复自带天气应用，点此一键启用', pill: '启用' },
        { id: 'map', section: 'system', title: '系统地图', ready: false, badge: '未启用', detail: '修复自带地图应用，点此一键启用', pill: '启用' },
        { id: 'voice', section: 'system', title: '语音输入', ready: false, badge: '未启用', detail: '恢复键盘长按 0 键语音输入，点此启用', pill: '启用' },
        { id: 'email', section: 'system', title: '系统邮箱', ready: true, badge: '可用', detail: '一键把 QQ / 163 邮箱添加到系统 Hub', pill: '添加' },
        { id: 'recorder', section: 'app', title: '通话录音', ready: true, badge: '已安装', detail: '已安装 v0.1.0.3，点此打开', pill: '打开' },
        { id: 'volte', section: 'app', title: 'BB10 VoLTE', ready: true, badge: '已安装', detail: '已安装 v0.2.8.0，点此打开', pill: '打开' },
        { id: 'browser', section: 'app', title: 'BB-Chromium', ready: true, badge: '已安装', detail: '已安装 v2.0.0.5，点此打开', pill: '打开' },
      ];
      window.STAGE.showScene('home');
      window.STAGE.setHomeState({ items: pending, statusText: '还有 3 项待启用，点击底部「一键安装」即可处理', scrollY: 0 });
    });
  } else if (seg.id === '03-voice-input') {
    await page.evaluate(() => {
      window.STAGE.showScene('voice');
      window.STAGE.setVoiceState({ provider: 'edge', toast: '' });
    });
  } else if (seg.id === '04-hub-email') {
    await page.evaluate(() => {
      window.STAGE.showScene('email');
      window.STAGE.setEmailState({ addr: '', pass: '', added: false, activeField: '', highlightProviders: false, highlightPrivacy: false, toast: '' });
    });
  } else if (seg.id === '05-companion-apps') {
    await page.evaluate(() => {
      window.STAGE.showScene('apps-trio');
      window.STAGE.highlightAppCard('');
    });
  } else if (seg.id === '06-install-about') {
    await page.evaluate(() => {
      window.STAGE.showScene('about');
      window.STAGE.highlightAboutCard('none', -1);
    });
  }
}

async function runBeatSyncedChoreography(page, seg, timing, t0, evidencePath, squarePath) {
  const B = timing.beatMap;
  const endTargetMs = timing.targetVideoMs;
  const setMeta = async (extra) => {
    await page.evaluate((payload) => window.STAGE.setHeader(payload), extra);
  };

  if (seg.id === '01-overview') {
    // Beat 1 (hook): 4-beat rapid result flash inside Q20 1:1 right from 0.0s!
    const hookSpan = Math.max(2000, B.brand.startMs - 120);
    const step = Math.round(hookSpan / 4);
    await waitUntil(page, t0, step);
    await page.evaluate(() => {
      window.STAGE.showScene('map');
      window.STAGE.setHookPill('🗺 自带地图 · 国内高德导航', { top: '108px', bottom: 'auto' });
    });
    await waitUntil(page, t0, step * 2);
    await page.evaluate(() => {
      window.STAGE.showScene('voice-dictate');
      window.STAGE.setDictationState({ text: '今天下午三点在国贸见！', listening: true, waves: [32, 52, 26, 48, 34] });
      window.STAGE.setHookPill('🎙 长按 0 键 · 说话直接转文字', { top: 'auto', bottom: '250px' });
    });
    await waitUntil(page, t0, step * 3);
    await page.evaluate(() => {
      window.STAGE.showScene('browser');
      window.STAGE.setHookPill('🌐 BB-Chromium · 现代网页浏览', { top: 'auto', bottom: '108px' });
    });

    // Beat 2 (brand): Cut to Q20 desktop -> focus & tap OctoBBTools icon
    await waitUntil(page, t0, B.brand.startMs);
    await page.evaluate(() => {
      window.STAGE.setHookPill('');
      window.STAGE.showScene('desktop');
      window.STAGE.setDesktopFocus(true);
    });
    await waitUntil(page, t0, Math.max(B.brand.startMs + 650, B.what.startMs - 450));
    await briefTap(page, 175, 295, 280);

    // Beat 3 (what): Open OctoBBTools Brand01 Light Home (exact 5-card unclipped viewport!)
    await page.evaluate(() => {
      window.STAGE.setDesktopFocus(false);
      window.STAGE.showScene('home');
      window.STAGE.setHomeState({
        statusText: '全部功能已就绪，点击任意项打开或设置',
        scrollY: 0,
      });
    });
    await waitUntil(page, t0, B.what.startMs + 350);
    // Capture unclipped cover & evidence screenshot right here!
    await page.screenshot({ path: evidencePath });
    await page.locator('.q20-screen').screenshot({ path: squarePath });

    // Beat 6 (builtin): Spotlight built-in cards cleanly
    await waitUntil(page, t0, B.builtin.startMs);
    for (const id of ['weather', 'map', 'voice', 'email']) {
      await page.evaluate((sel) => window.STAGE.setHomeState({ selectedId: sel, scrollY: 0 }), id);
      await page.waitForTimeout(360);
    }

    // Beat 7 (expand): Smoothly scroll down to reveal all 3 standalone apps right when Xiaoxiao says "大的扩展应用按需安装"!
    await waitUntil(page, t0, B.expand.startMs - 120);
    await page.evaluate(() => window.STAGE.setHomeState({ scrollY: 235, selectedId: 'browser' }));
    if (hasRealShot('q20_home.png')) {
      await waitUntil(page, t0, Math.max(B.expand.startMs + 900, endTargetMs - 1200));
      await page.evaluate(() => window.STAGE.showRealShot('/real-shots/q20_home.png'));
    }
    await waitUntil(page, t0, endTargetMs);

  } else if (seg.id === '02-weather-map') {
    const steps = [
      { id: 'weather', section: 'system', title: '系统天气', ready: false, badge: '未启用', detail: '修复自带天气应用，点此一键启用', pill: '启用' },
      { id: 'map', section: 'system', title: '系统地图', ready: false, badge: '未启用', detail: '修复自带地图应用，点此一键启用', pill: '启用' },
      { id: 'voice', section: 'system', title: '语音输入', ready: false, badge: '未启用', detail: '恢复键盘长按 0 键语音输入，点此启用', pill: '启用' },
      { id: 'email', section: 'system', title: '系统邮箱', ready: true, badge: '可用', detail: '一键把 QQ / 163 邮箱添加到系统 Hub', pill: '添加' },
      { id: 'recorder', section: 'app', title: '通话录音', ready: true, badge: '已安装', detail: '已安装 v0.1.0.3，点此打开', pill: '打开' },
      { id: 'volte', section: 'app', title: 'BB10 VoLTE', ready: true, badge: '已安装', detail: '已安装 v0.2.8.0，点此打开', pill: '打开' },
      { id: 'browser', section: 'app', title: 'BB-Chromium', ready: true, badge: '已安装', detail: '已安装 v2.0.0.5，点此打开', pill: '打开' },
    ];
    // Beat 1 (tap): Tap bottom「一键安装」
    await waitUntil(page, t0, B.tap.startMs + 260);
    await briefTap(page, 110, 855, 280);
    await page.evaluate((items) => window.STAGE.setHomeState({ items, statusText: '正在一键安装与校验本机能力…' }), steps);

    // Beat 2 (fix): Sequentially flip Weather, Map, Voice to green
    const fixStart = B.fix.startMs;
    const fixStep = Math.max(420, Math.round((B.weather.startMs - fixStart - 350) / 3));
    await waitUntil(page, t0, fixStart);
    steps[0] = { id: 'weather', section: 'system', title: '系统天气', ready: true, badge: '已启用', detail: '已修复自带天气，点此直接打开', pill: '打开' };
    await page.evaluate((items) => window.STAGE.setHomeState({ items, statusText: '系统天气已修复，正在部署系统地图…', selectedId: 'weather' }), steps);

    await waitUntil(page, t0, fixStart + fixStep);
    steps[1] = { id: 'map', section: 'system', title: '系统地图', ready: true, badge: '已启用', detail: '已修复自带地图，点此直接打开', pill: '打开' };
    await page.evaluate((items) => window.STAGE.setHomeState({ items, statusText: '系统地图已修复，正在启用语音输入…', selectedId: 'map' }), steps);

    await waitUntil(page, t0, fixStart + fixStep * 2);
    steps[2] = { id: 'voice', section: 'system', title: '语音输入', ready: true, badge: '已启用', detail: '长按 0 键说话输入，点此切换引擎', pill: '设置' };
    await page.evaluate((items) => window.STAGE.setHomeState({ items, statusText: '安装完成，全部功能已就绪', toast: '已完成安装并更新状态' }), steps);

    // Beat 3 (weather): Switch to Stock Weather RIGHT when Xiaoxiao starts saying "自带天气立刻恢复实时联网"!
    await waitUntil(page, t0, B.weather.startMs - 80);
    await setMeta({
      takeaway: '自带天气 · 恢复实时联网与锁屏卡片',
      pills: ['实时联网更新', '开机自动生效', '零后台助手'],
    });
    if (hasRealShot('q20_weather.png')) {
      await page.evaluate(() => window.STAGE.showRealShot('/real-shots/q20_weather.png'));
    } else {
      await page.evaluate(() => window.STAGE.showScene('weather'));
    }

    // Beat 4 (map_cn): Switch to Stock Maps RIGHT when Xiaoxiao says "自带地图国内自动切高德"!
    await waitUntil(page, t0, B.map_cn.startMs - 80);
    await setMeta({
      takeaway: '自带地图 · 国内高德 / 海外 Bing',
      pills: ['国内自动高德', '海外切换 Bing', '保留原版备份'],
    });
    if (hasRealShot('q20_map.png')) {
      await page.evaluate(() => window.STAGE.showRealShot('/real-shots/q20_map.png'));
    } else {
      await page.evaluate(() => {
        window.STAGE.showScene('map');
        window.STAGE.setMapFocus('none');
      });
    }
    await page.waitForTimeout(260);
    await page.screenshot({ path: evidencePath });
    await page.locator('.q20-screen').screenshot({ path: squarePath });

    // Beat 5 (map_en): Spotlight provider pill
    await waitUntil(page, t0, B.map_en.startMs);
    await page.evaluate(() => window.STAGE.setMapFocus('provider'));

    // Beat 6 (route): Spotlight search bar -> then route card
    await waitUntil(page, t0, B.route.startMs);
    await page.evaluate(() => window.STAGE.setMapFocus('search'));
    await waitUntil(page, t0, Math.round((B.route.startMs + B.route.endMs) / 2));
    await page.evaluate(() => window.STAGE.setMapFocus('route'));

    // Beat 7 (backup): Reveal green original-backup pill
    await waitUntil(page, t0, B.backup.startMs);
    await page.evaluate(() => window.STAGE.setMapFocus('backup'));

    await waitUntil(page, t0, endTargetMs);

  } else if (seg.id === '03-voice-input') {
    // Beats 1-3 (open / edge / nokey): Strictly show free Edge zero-config! (NO premature DeepSeek!)
    await waitUntil(page, t0, B.nokey.startMs);
    await page.evaluate(() => window.STAGE.setVoiceState({ provider: 'edge', toast: '默认免费 Edge · 免填密钥' }));

    // Beat 4 (hold0): Switch to live Key-0 dictation RIGHT on "在任意输入框长按实体键盘的零键说话"
    await waitUntil(page, t0, B.hold0.startMs - 80);
    await setMeta({
      takeaway: '任意输入框长按 0 键说话，松开出字',
      pills: ['物理键盘 0 键', 'Edge 免费引擎', '自动写入光标'],
    });
    await page.evaluate(() => {
      window.STAGE.showScene('voice-dictate');
      window.STAGE.setDictationState({ text: '', listening: true, waves: [18, 42, 26, 48, 22] });
    });

    const dictStart = B.hold0.startMs + 300;
    const dictStep = Math.max(420, Math.round((B.result.startMs - dictStart) / 3));
    const phrases = [
      ['今天下午三点', [36, 52, 24, 46, 32]],
      ['今天下午三点在国贸见，', [24, 48, 54, 34, 28]],
      ['今天下午三点在国贸见，路上注意安全。', [44, 30, 50, 26, 38]],
    ];
    for (let i = 0; i < phrases.length; i++) {
      await waitUntil(page, t0, dictStart + dictStep * i);
      await page.evaluate(([t, w]) => window.STAGE.setDictationState({ text: t, listening: true, waves: w }), phrases[i]);
    }

    // Beat 5 (result): Release Key-0 -> transcription complete!
    await waitUntil(page, t0, B.result.startMs);
    await page.evaluate(() => window.STAGE.setDictationState({
      text: '今天下午三点在国贸见，路上注意安全。',
      listening: false,
      waves: [12, 16, 14, 16, 12],
    }));
    await page.waitForTimeout(220);
    await page.screenshot({ path: evidencePath });
    await page.locator('.q20-screen').screenshot({ path: squarePath });

    // Beat 6-7 (adv / deepseek): Switch BACK to VoicePage and toggle DeepSeek + API Key RIGHT on "需要更高精度时，也能随时切到 DeepSeek"!
    await waitUntil(page, t0, B.adv.startMs - 60);
    await setMeta({
      takeaway: '按需切换 DeepSeek 或自定义接口',
      pills: ['默认免费 Edge', '高精度 DeepSeek', '密钥仅存本机'],
    });
    await page.evaluate(() => {
      window.STAGE.showScene('voice');
      window.STAGE.setVoiceState({ provider: 'edge', toast: '' });
    });
    await waitUntil(page, t0, B.deepseek.startMs - 260);
    await briefTap(page, 500, 330, 240);
    await page.evaluate(() => window.STAGE.setVoiceState({ provider: 'deepseek', toast: '' }));

    await waitUntil(page, t0, endTargetMs);

  } else if (seg.id === '04-hub-email') {
    // Beat 2 (fill): Fill neutral demo account & auth code (ZERO @ / .com!)
    await waitUntil(page, t0, B.fill.startMs);
    await briefTap(page, 490, 445, 220);
    await page.evaluate(() => window.STAGE.setEmailState({ addr: 'octo_demo（QQ 邮箱示例）', activeField: 'emailAddrField' }));
    await waitUntil(page, t0, Math.round((B.fill.startMs + B.fill.endMs) / 2));
    await briefTap(page, 490, 515, 220);
    await page.evaluate(() => window.STAGE.setEmailState({ addr: 'octo_demo（QQ 邮箱示例）', pass: '••••••••••••', activeField: 'emailPassField' }));

    // Beat 3 (submit): Tap submit -> added to Hub!
    await waitUntil(page, t0, B.submit.startMs - 140);
    await briefTap(page, 450, 588, 240);
    await page.evaluate(() => window.STAGE.setEmailState({
      addr: 'octo_demo（QQ 邮箱示例）',
      pass: '',
      added: true,
      activeField: '',
      toast: '邮箱已添加到系统 Hub',
    }));
    await page.waitForTimeout(240);
    await page.screenshot({ path: evidencePath });
    await page.locator('.q20-screen').screenshot({ path: squarePath });

    // Beat 4 (providers): Highlight mainstream email provider chips!
    await waitUntil(page, t0, B.providers.startMs);
    await page.evaluate(() => window.STAGE.setEmailState({
      addr: 'octo_demo（QQ 邮箱示例）',
      added: true,
      highlightProviders: true,
      highlightPrivacy: false,
      toast: '',
    }));

    // Beats 5-6 (private / clean): Highlight bottom privacy & security card!
    await waitUntil(page, t0, B.private.startMs);
    await page.evaluate(() => window.STAGE.setEmailState({
      addr: 'octo_demo（QQ 邮箱示例）',
      added: true,
      highlightProviders: false,
      highlightPrivacy: true,
      toast: '',
    }));

    await waitUntil(page, t0, endTargetMs);

  } else if (seg.id === '05-companion-apps') {
    // Beat 1 (strategy): Overview of 3 companion apps
    await waitUntil(page, t0, B.rec_volte.startMs - 80);
    // Beat 2 (rec_volte): Highlight Recorder first, then VoLTE
    await page.evaluate(() => window.STAGE.highlightAppCard('recorder'));
    await waitUntil(page, t0, Math.round((B.rec_volte.startMs + B.rec_volte.endMs) / 2));
    await page.evaluate(() => window.STAGE.highlightAppCard('volte'));

    // Beats 3-4 (offline / baseband): Stay on apps-trio with VoLTE spotlighted (NO premature browser cut!)
    await waitUntil(page, t0, B.browser.startMs - 340);
    await page.evaluate(() => window.STAGE.highlightAppCard('browser'));
    await briefTap(page, 450, 520, 240);

    // Beat 5 (browser): Cut into BB-Chromium RIGHT when Xiaoxiao says "六十兆的 BB Chromium"!
    await waitUntil(page, t0, B.browser.startMs - 60);
    await setMeta({
      takeaway: 'BB-Chromium · 现代 Chromium 120 浏览器',
      pills: ['Chromium 120 内核', '实体键盘 + 触控板', 'SHA-256 校验装'],
    });
    if (hasRealShot('q20_browser.png')) {
      await page.evaluate(() => window.STAGE.showRealShot('/real-shots/q20_browser.png'));
    } else {
      await page.evaluate(() => {
        window.STAGE.showScene('browser');
        window.STAGE.setBrowserScroll(0);
      });
    }
    await page.waitForTimeout(260);
    await page.screenshot({ path: evidencePath });
    await page.locator('.q20-screen').screenshot({ path: squarePath });

    // Beats 6-8 (kernel / dir / verify): Smooth scroll down modern page to show Q20 hardware & SHA-256 card!
    await waitUntil(page, t0, B.dir.startMs - 100);
    await page.evaluate(() => window.STAGE.setBrowserScroll(155));
    await waitUntil(page, t0, B.verify.startMs);
    await page.evaluate(() => window.STAGE.setBrowserScroll(225));

    await waitUntil(page, t0, endTargetMs);

  } else if (seg.id === '06-install-about') {
    // Beat 2-3 (old_user / old_one): Highlight green old-user card
    await waitUntil(page, t0, B.old_user.startMs);
    await page.evaluate(() => window.STAGE.highlightAboutCard('old', -1));
    await page.waitForTimeout(240);
    await page.screenshot({ path: evidencePath });
    await page.locator('.q20-screen').screenshot({ path: squarePath });

    // Beat 4 (new_user): Highlight copper new-user card + pulse 3 package pills
    await waitUntil(page, t0, B.new_user.startMs);
    const pillStep = Math.max(380, Math.round((B.brand_end.startMs - B.new_user.startMs) / 3));
    await page.evaluate(() => window.STAGE.highlightAboutCard('new', 0));
    await waitUntil(page, t0, B.new_user.startMs + pillStep);
    await page.evaluate(() => window.STAGE.highlightAboutCard('new', 1));
    await waitUntil(page, t0, B.new_user.startMs + pillStep * 2);
    await page.evaluate(() => window.STAGE.highlightAboutCard('new', 2));

    // Beats 5-6 (brand_end / free): Highlight license card
    await waitUntil(page, t0, B.brand_end.startMs);
    await page.evaluate(() => window.STAGE.highlightAboutCard('license', -1));

    // Beats 7-8 (find / cta): Pulse top brand header & hold clean ending
    await waitUntil(page, t0, B.find.startMs);
    await page.evaluate(() => window.STAGE.highlightAboutCard('brand', -1));

    await waitUntil(page, t0, endTargetMs);
  }
}

async function main() {
  await fsp.mkdir(RAW_DIR, { recursive: true });
  await fsp.mkdir(BUILD_DIR, { recursive: true });
  await fsp.mkdir(EVIDENCE_DIR, { recursive: true });

  // Verify synth_tts.mjs outputs exist before recording
  for (const seg of STORY.segments) {
    const beatsPath = path.join(BUILD_DIR, `${seg.id}-beats.json`);
    if (!fs.existsSync(beatsPath)) {
      throw new Error(`Missing ${beatsPath} — run synth_tts.mjs first!`);
    }
  }

  const { server, baseUrl } = await startStaticServer();
  const browser = await chromium.launch({ headless: true });

  const onlyArg = process.argv.find((a) => a.startsWith('--only='));
  const onlySet = onlyArg ? new Set(onlyArg.slice('--only='.length).split(',').map((s) => s.trim()).filter(Boolean)) : null;

  try {
    for (const seg of STORY.segments) {
      if (onlySet && !onlySet.has(seg.id)) continue;
      const timing = JSON.parse(await fsp.readFile(path.join(BUILD_DIR, `${seg.id}-beats.json`), 'utf8'));
      const tmpVideoDir = await fsp.mkdtemp(path.join(os.tmpdir(), `octo-rec-${seg.id}-`));
      const contextStart = Date.now();
      const context = await browser.newContext({
        viewport: { width: 1080, height: 1920 },
        deviceScaleFactor: 1,
        recordVideo: { dir: tmpVideoDir, size: { width: 1080, height: 1920 } },
      });
      const page = await context.newPage();
      const pageErrors = [];
      const consoleMessages = [];
      const responseErrors = [];

      page.on('pageerror', (e) => pageErrors.push(String(e)));
      page.on('console', (m) => { if (m.type() === 'error') consoleMessages.push(m.text()); });
      page.on('response', (r) => { if (r.status() >= 400) responseErrors.push({ url: r.url(), status: r.status() }); });

      await page.goto(`${baseUrl}/stage.html`, { waitUntil: 'domcontentloaded' });
      await page.evaluate(() => document.fonts.ready);
      await prepareInitialFrame(page, seg);
      await page.waitForTimeout(160);

      // Measure exact elapsed ms from context creation to frame 0 of choreography!
      const t0 = Date.now();
      const trimSec = Math.max(0.25, (t0 - contextStart) / 1000);

      const evidencePath = path.join(EVIDENCE_DIR, `${seg.id}.png`);
      const squarePath = path.join(EVIDENCE_DIR, `square-${seg.id}.png`);

      await runBeatSyncedChoreography(page, seg, timing, t0, evidencePath, squarePath);
      // Tiny extra buffer so exact duration trim never runs short
      await page.waitForTimeout(220);

      const layoutMetrics = await page.evaluate(() => ({
        viewportW: window.innerWidth,
        scrollW: document.documentElement.scrollWidth,
        tapVisible: document.getElementById('tapRing').classList.contains('show'),
      }));

      const video = page.video();
      await context.close();
      const rawWebm = await video.path();

      const outMp4 = path.join(RAW_DIR, `${seg.id}.mp4`);
      const targetSec = (timing.targetVideoMs / 1000).toFixed(3);
      runFfmpeg([
        '-hide_banner', '-loglevel', 'error', '-y',
        '-ss', trimSec.toFixed(3),
        '-i', rawWebm,
        '-t', targetSec,
        '-vf', 'scale=1080:1920:flags=lanczos,fps=30',
        '-an',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',
        outMp4,
      ], `encode-${seg.id}`);

      await fsp.rm(tmpVideoDir, { recursive: true, force: true });

      const durationMs = probeDurationMs(outMp4);
      const report = {
        createdAt: new Date().toISOString(),
        baseUrl,
        scenario: STORY.name,
        segmentId: seg.id,
        title: seg.title,
        dataMode: STORY.dataMode,
        audience: STORY.audience,
        surface: STORY.surface,
        durationMs,
        captions: [
          {
            title: seg.title,
            body: seg.explainBody,
            narration: timing.narrationText,
            startMs: timing.leadInMs,
            endMs: Math.min(durationMs, timing.leadInMs + timing.rawDurationMs),
          },
        ],
        steps: [
          {
            label: seg.id,
            url: '/stage.html',
            highlightVisible: layoutMetrics.tapVisible,
            overflow: Math.max(0, layoutMetrics.scrollW - layoutMetrics.viewportW),
          },
        ],
        pageErrors,
        consoleMessages,
        responseErrors,
        qualityGates: { maxOverflow: 0 },
      };

      if (pageErrors.length || responseErrors.length || layoutMetrics.tapVisible || layoutMetrics.scrollW > layoutMetrics.viewportW) {
        throw new Error(`Segment ${seg.id} failed capture checks: ${JSON.stringify({ pageErrors, responseErrors, layoutMetrics })}`);
      }

      await fsp.writeFile(
        path.join(BUILD_DIR, `${seg.id}-report.json`),
        JSON.stringify(report, null, 2) + '\n',
        'utf8',
      );
      console.log(`RECORDED ${seg.id} -> video=${durationMs}ms target=${timing.targetVideoMs}ms trim=${trimSec.toFixed(2)}s (overflow=0, pageErrors=0)`);
    }
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

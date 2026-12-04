/**
 * Flagship v2 Post-Production & Compliance Pipeline for OctoBBTools 9:16 Q20 Showcase:
 *   1. Muxes each beat-synced raw/<segId>.mp4 with its exact Audio-First normalized TTS track (totalPaddingMs = 0!)
 *   2. Seamlessly concatenates all 6 chapters (eliminating 11s of silent poster pauses -> crisp ~90-98s runtime!)
 *   3. Renders high-contrast 52px WordBoundary-synced ASS subtitles centered in the dedicated subtitle stage
 *      (with Pangu CJK/ASCII spacing, zero trailing \N, zero mid-word breaks) + SRT + VTT
 *   4. Renders Xiaohongshu 3:4-safe & 9:16-safe Brand01 cover.png + 4 candidates + contact sheet (ZERO URLs!)
 *   5. Embeds cover.png as attached_pic with --intro-duration-ms 0 (0.0s instant action hook!)
 *   6. Runs automated Xiaohongshu anti-throttling compliance regex gate + repo-demo-recorder validate-recording-report.mjs
 *      + blackdetect + QA spot frames + contact sheet + review.html
 */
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
const CAND_DIR = path.join(OUT_DIR, 'cover-candidates');
const QA_DIR = path.join(OUT_DIR, 'qa');
const SKILL_DIR = process.env.RECORDER_SKILL || path.join(os.homedir(), '.codex', 'skills', 'repo-demo-recorder');

const require = createRequire(import.meta.url);
const { chromium } = require(path.join(SKILL_DIR, 'node_modules', 'playwright'));

const STORY = JSON.parse(fs.readFileSync(path.join(__dirname, 'story.json'), 'utf8'));

function runCmd(cmd, args, label, opts = {}) {
  const res = spawnSync(cmd, args, {
    cwd: opts.cwd || REPO_ROOT,
    encoding: 'utf8',
    env: { ...process.env, ...(opts.env || {}) },
  });
  if (res.status !== 0) {
    throw new Error(`[${label}] exit=${res.status}\nSTDOUT:\n${(res.stdout || '').slice(-2500)}\nSTDERR:\n${(res.stderr || '').slice(-2500)}`);
  }
  return res;
}

function probeDurationMs(filePath) {
  const res = runCmd('ffprobe', [
    '-v', 'error', '-show_entries', 'format=duration',
    '-of', 'default=nw=1:nk=1', filePath,
  ], 'ffprobe-dur');
  return Math.round(parseFloat(res.stdout.trim()) * 1000);
}

function probeMaxVolumeDb(filePath) {
  const res = spawnSync('ffmpeg', [
    '-hide_banner', '-i', filePath, '-vn', '-af', 'volumedetect', '-f', 'null', '-',
  ], { encoding: 'utf8' });
  const m = (res.stderr || '').match(/max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB/);
  return m ? parseFloat(m[1]) : -99;
}

function fmtStamp(ms, sep = ',') {
  const total = Math.max(0, Math.round(ms));
  const msPart = total % 1000;
  const sAll = Math.floor(total / 1000);
  const s = sAll % 60;
  const mAll = Math.floor(sAll / 60);
  const m = mAll % 60;
  const h = Math.floor(mAll / 60);
  const pad = (n, w = 2) => String(n).padStart(w, '0');
  return `${pad(h)}:${pad(m)}:${pad(s)}${sep}${pad(msPart, 3)}`;
}

function fmtAssTime(ms) {
  const totalCs = Math.max(0, Math.round(ms / 10));
  const cs = totalCs % 100;
  const sAll = Math.floor(totalCs / 100);
  const s = sAll % 60;
  const mAll = Math.floor(sAll / 60);
  const m = mAll % 60;
  const h = Math.floor(mAll / 60);
  const pad = (n) => String(n).padStart(2, '0');
  return `${h}:${pad(m)}:${pad(s)}.${pad(cs)}`;
}

function fileDataUri(filePath, mime = 'image/png') {
  const b64 = fs.readFileSync(filePath).toString('base64');
  return `data:${mime};base64,${b64}`;
}

function panguClean(text) {
  return String(text || '')
    .replace(/([\u4e00-\u9fff])([A-Za-z0-9])/g, '$1 $2')
    .replace(/([A-Za-z0-9])([\u4e00-\u9fff])/g, '$1 $2')
    .replace(/\s+/g, ' ')
    .replace(/[，。；：、]+$/u, '')
    .trim();
}

function visualWidth(str) {
  let w = 0;
  for (const ch of str) {
    w += /[\u3000-\u9fff\uff00-\uffef]/.test(ch) ? 1.0 : 0.56;
  }
  return w;
}

function wrapSubtitleSafe(rawText, maxVisualWidth = 15.2) {
  const text = panguClean(rawText);
  if (visualWidth(text) <= maxVisualWidth) return text;
  // Find balanced split on punctuation or space (never leaving <4 CJK width on either side or trailing \N!)
  const totalW = visualWidth(text);
  const target = totalW / 2;
  let bestIdx = -1;
  let bestScore = Infinity;
  let accW = 0;
  for (let i = 0; i < text.length - 2; i++) {
    const ch = text[i];
    accW += /[\u3000-\u9fff\uff00-\uffef]/.test(ch) ? 1.0 : 0.56;
    const isBreak = '，、：； '.includes(ch);
    if (!isBreak) continue;
    const left = text.slice(0, i + 1).trim();
    const right = text.slice(i + 1).trim();
    if (!left || !right) continue;
    if (visualWidth(left) < 4 || visualWidth(right) < 4) continue;
    const score = Math.abs(accW - target);
    if (score < bestScore) {
      bestScore = score;
      bestIdx = i;
    }
  }
  if (bestIdx > 0) {
    return `${text.slice(0, bestIdx + 1).trim()}\\N${text.slice(bestIdx + 1).trim()}`;
  }
  return text;
}

/**
 * Brand01 9:16 Cover Poster tuned for BOTH:
 *   - 9:16 portrait player safe area (top >= 100px, bottom safe >= 274px)
 *   - Xiaohongshu 3:4 feed center-crop (y: 240..1680) — ALL hero typography, Q20 square, and feature card live strictly inside y: 242..1555!
 *   - ZERO URLs / domains / emails / off-platform CTAs!
 */
function coverPosterHtml({ pill, eyebrow, title, subtitle, footLine, squareImgUri, brandIconUri }) {
  return `<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1080px; height: 1920px; overflow: hidden;
    background:
      radial-gradient(660px 460px at 14% 8%, rgba(183, 101, 70, 0.12), transparent 72%),
      radial-gradient(620px 480px at 88% 90%, rgba(35, 101, 66, 0.06), transparent 72%),
      #F6F3EC;
    color: #1C201D;
    font-family: 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;
  }
  .wrap {
    width: 1080px; height: 1920px;
    padding: 112px 64px 260px;
    display: flex; flex-direction: column;
  }
  .top {
    display: flex; align-items: center; justify-content: space-between;
  }
  .brand {
    display: flex; align-items: center; gap: 16px;
    font-size: 33px; font-weight: 800; color: #1C201D;
  }
  .brand img { width: 50px; height: 50px; }
  .brand .bb { color: #9E4B2E; }
  .pill {
    padding: 10px 24px; border-radius: 999px;
    background: #9E4B2E;
    color: #FFFDFA;
    font-size: 24px; font-weight: 800;
  }
  /* Everything below sits strictly inside Xiaohongshu 3:4 center crop (y: 240..1680)! */
  .eyebrow {
    margin-top: 76px;
    font-size: 28px; font-weight: 800; color: #9E4B2E;
    letter-spacing: 0.04em;
  }
  .title {
    margin-top: 10px;
    font-size: 88px;
    font-weight: 800; line-height: 1.12; letter-spacing: -0.02em;
    color: #1C201D;
  }
  .sub {
    margin-top: 14px;
    font-size: 44px;
    font-weight: 800; color: #9E4B2E;
  }
  .rail {
    margin-top: 22px; height: 4px; width: 100%; background: #DCDAD0; position: relative;
  }
  .rail::before {
    content: ''; position: absolute; left: 0; top: 0; width: 150px; height: 4px; background: #B76546;
  }
  .frame-box {
    margin: 30px auto 0;
    width: 852px; height: 852px;
    padding: 6px;
    border-radius: 18px;
    background: #FFFDFA;
    border: 2px solid #CFC9BA;
    box-shadow: 0 26px 56px rgba(28, 32, 29, 0.14);
    display: flex; align-items: center; justify-content: center;
  }
  .frame-box img {
    width: 836px; height: 836px;
    object-fit: contain;
    border-radius: 12px;
    display: block;
  }
  .foot-card {
    margin-top: 32px;
    padding: 24px 30px;
    border-radius: 16px;
    background: #FFFDFA;
    border: 2px solid #DCDAD0;
    border-left: 9px solid #B76546;
    box-shadow: 0 10px 26px rgba(28, 32, 29, 0.06);
  }
  .foot-main {
    font-size: 34px; font-weight: 800; color: #1C201D;
    line-height: 1.25;
  }
  .foot-sub {
    margin-top: 10px; font-size: 26px; font-weight: 700; color: #525852;
    display: flex; justify-content: space-between; align-items: center;
  }
  .foot-sub .brand-tag { color: #9E4B2E; font-weight: 800; }
</style></head>
<body>
  <div class="wrap">
    <div class="top">
      <div class="brand">
        <img src="${brandIconUri}" alt="">
        <span>Octo<span class="bb">BB</span>Tools · 千手实验室</span>
      </div>
      <div class="pill">${pill}</div>
    </div>
    <div class="eyebrow">${eyebrow}</div>
    <div class="title">${title}</div>
    <div class="sub">${subtitle}</div>
    <div class="rail"></div>
    <div class="frame-box"><img src="${squareImgUri}" alt=""></div>
    <div class="foot-card">
      <div class="foot-main">${footLine}</div>
      <div class="foot-sub">
        <span class="brand-tag">OctoLab · 千手实验室</span>
        <span>BlackBerry 10 · 个人非商自用永久免费</span>
      </div>
    </div>
  </div>
</body></html>`;
}

async function renderCovers(brandIconUri) {
  await fsp.mkdir(CAND_DIR, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const renderedHtmls = [];
  try {
    const candidateSpecs = [
      { segId: '01-overview', subtitle: '常用的直接用，大的按需装', footLine: '天气 · 地图 · 语音 · 邮箱 · 录音 · VoLTE · 浏览器' },
      { segId: '02-weather-map', subtitle: '原生天气与高德地图一键复活', footLine: '单文件 1.3 MB · 免后台助手 · 开机自动生效' },
      { segId: '03-voice-input', subtitle: '实体键盘长按 0 键说话转文字', footLine: '默认免费 Edge 免配置 · 手机直连 Hub 邮箱' },
      { segId: '05-companion-apps', subtitle: '录音、VoLTE 与现代浏览器', footLine: '无背景圆形图标 · 轻重分开离线校验安装' },
    ];
    const candUris = [];
    for (let i = 0; i < candidateSpecs.length; i++) {
      const spec = candidateSpecs[i];
      const sqPath = path.join(EVIDENCE_DIR, `square-${spec.segId}.png`);
      const fullPath = path.join(EVIDENCE_DIR, `${spec.segId}.png`);
      const outCover = path.join(CAND_DIR, `candidate-${String(i + 1).padStart(2, '0')}-cover.png`);
      const outFrame = path.join(CAND_DIR, `candidate-${String(i + 1).padStart(2, '0')}-frame.png`);
      await fsp.copyFile(fullPath, outFrame);

      const html = coverPosterHtml({
        pill: `BlackBerry 10 · v${STORY.version}`,
        eyebrow: 'Q20 原始比例 · 7 大能力实测演示',
        title: '黑莓 10 一站式工具箱',
        subtitle: spec.subtitle,
        footLine: spec.footLine,
        squareImgUri: fileDataUri(sqPath),
        brandIconUri,
      });
      renderedHtmls.push(html);
      await page.setContent(html, { waitUntil: 'load' });
      await page.screenshot({ path: outCover });
      candUris.push(fileDataUri(outCover));
      console.log('COVER_CANDIDATE', path.basename(outCover));
    }

    await page.setViewportSize({ width: 1080, height: 480 });
    await page.setContent(`<!doctype html><html><body style="margin:0;width:1080px;height:480px;background:#F6F3EC;display:flex;">
      ${candUris.map((u) => `<img src="${u}" style="width:270px;height:480px;object-fit:contain;display:block;">`).join('')}
    </body></html>`, { waitUntil: 'load' });
    await page.screenshot({ path: path.join(CAND_DIR, 'contact-sheet.png') });
  } finally {
    await browser.close();
  }

  await fsp.copyFile(path.join(CAND_DIR, 'candidate-01-cover.png'), path.join(OUT_DIR, 'cover.png'));
  await fsp.writeFile(
    path.join(CAND_DIR, 'selection.json'),
    JSON.stringify({
      selected: 'candidate-01-cover.png',
      source: 'capture-evidence/square-01-overview.png',
      reason: 'Complete uncropped 5-card OctoBBTools Brand01 Light home screen; giant 88px title + feature card cleanly inside both 9:16 safe area and Xiaohongshu 3:4 center-crop; zero URLs.',
    }, null, 2) + '\n',
    'utf8',
  );
  return renderedHtmls;
}

function runComplianceGate({ stageHtml, storyRaw, assText, srtText, scriptMd, coverHtmls }) {
  const forbidden = [
    { name: 'URL/Domain (.com/.cn/.io/.org)', re: /\b[a-z0-9-]+\.(?:com|cn|io|org|net)\b/i },
    { name: 'HTTP/HTTPS scheme', re: /https?:\/\//i },
    { name: 'Email @ symbol', re: /[A-Za-z0-9._-]+@[A-Za-z0-9.-]+/ },
    { name: 'Reverse-domain package ID', re: /com\.octoooo/i },
    { name: 'Hard off-platform CTA', re: /(去官网|官网下载|备份直链|官网一站|按官网指南|下载官网)/ },
  ];
  const targets = [
    ['stage.html', stageHtml.replace(/<!--[\s\S]*?-->/g, '').replace(/<style[\s\S]*?<\/style>/g, '').replace(/xmlns="http:\/\/www\.w3\.org\/2000\/svg"/g, '')],
    ['story.json', storyRaw],
    ['subtitles.ass', assText],
    ['subtitles.srt', srtText],
    ['解说文稿.md', scriptMd],
    ...coverHtmls.map((h, i) => [`cover-candidate-${i + 1}`, h.replace(/data:image\/[^"']+/g, '')]),
  ];
  const violations = [];
  for (const [label, text] of targets) {
    for (const rule of forbidden) {
      const m = text.match(rule.re);
      if (m) violations.push(`[${label}] matched ${rule.name}: "${m[0]}"`);
    }
  }
  // ASS subtitle hygiene checks
  const assDialogueLines = assText.split('\n').filter((l) => l.startsWith('Dialogue:'));
  for (const line of assDialogueLines) {
    const payload = line.split(',').slice(9).join(',').replace(/\{[^}]*\}/g, '');
    if (/\\N\s*$/.test(payload) || /^\s*\\N/.test(payload)) {
      violations.push(`[subtitles.ass] trailing/leading \\N: "${payload}"`);
    }
    for (const part of payload.split('\\N')) {
      const w = visualWidth(part);
      if (w > 17.0) violations.push(`[subtitles.ass] line too wide (${w.toFixed(1)}): "${part}"`);
    }
  }
  if (violations.length) {
    throw new Error(`COMPLIANCE GATE FAILED:\n  - ${violations.join('\n  - ')}`);
  }
  console.log(`COMPLIANCE_GATE PASS (0 URLs/domains/emails/package-IDs/off-platform CTAs, ${assDialogueLines.length} clean ASS cues)`);
}

async function main() {
  await fsp.mkdir(BUILD_DIR, { recursive: true });
  await fsp.mkdir(QA_DIR, { recursive: true });

  // Clean stale legacy transition posters if present from v1
  const oldTransDir = path.join(OUT_DIR, 'transitions');
  if (fs.existsSync(oldTransDir)) {
    await fsp.rm(oldTransDir, { recursive: true, force: true });
  }

  const scenarioPath = path.join(OUT_DIR, `${STORY.name}.scenario.json`);
  await fsp.writeFile(scenarioPath, JSON.stringify(STORY, null, 2) + '\n', 'utf8');

  // 1. Mux each beat-synced raw MP4 with its exact Audio-First normalized TTS track (zero freeze tails!)
  const muxedPaths = [];
  const segmentTimeline = [];
  const combinedCues = [];
  const subCues = [];
  let timelineCursorMs = 0;

  for (const seg of STORY.segments) {
    const rawMp4 = path.join(RAW_DIR, `${seg.id}.mp4`);
    const ttsM4a = path.join(BUILD_DIR, `${seg.id}-tts.m4a`);
    const timing = JSON.parse(await fsp.readFile(path.join(BUILD_DIR, `${seg.id}-beats.json`), 'utf8'));
    const muxedMp4 = path.join(BUILD_DIR, `${seg.id}-synced.mp4`);

    const rawMs = probeDurationMs(rawMp4);
    const audioMs = probeDurationMs(ttsM4a);
    const exactSec = (Math.min(rawMs, audioMs) / 1000).toFixed(3);

    runCmd('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-i', rawMp4,
      '-i', ttsM4a,
      '-map', '0:v:0', '-map', '1:a:0',
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', '30',
      '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2',
      '-t', exactSec,
      '-movflags', '+faststart',
      muxedMp4,
    ], `mux-${seg.id}`);

    const muxedMs = probeDurationMs(muxedMp4);
    const segStartMs = timelineCursorMs;
    const segEndMs = segStartMs + muxedMs;

    muxedPaths.push(muxedMp4);
    segmentTimeline.push({
      id: seg.id,
      title: seg.title,
      startMs: segStartMs,
      endMs: segEndMs,
      durationMs: muxedMs,
      rawVideoMs: rawMs,
      audioMs,
      paddingMs: 0,
    });

    combinedCues.push({
      index: combinedCues.length + 1,
      title: seg.title,
      body: seg.explainBody,
      text: timing.narrationText,
      startMs: segStartMs + timing.leadInMs,
      endMs: Math.min(segEndMs, segStartMs + timing.leadInMs + timing.rawDurationMs),
      audioDurationMs: timing.rawDurationMs,
      paddingMs: 0,
    });

    for (const b of timing.beats) {
      subCues.push({
        segId: seg.id,
        beatId: b.id,
        startMs: segStartMs + b.startMs,
        endMs: Math.min(segEndMs - 20, segStartMs + b.endMs),
        text: panguClean(b.sub),
      });
    }

    timelineCursorMs = segEndMs;
    console.log(`SYNCED ${seg.id}: start=${segStartMs}ms dur=${muxedMs}ms (paddingMs=0, peak=${timing.maxVolumeDb}dB)`);
  }

  // 2. Concatenate all 6 synchronized chapters seamlessly (zero 2.2s dead-air slates!)
  const concatList = path.join(BUILD_DIR, 'concat-list.txt');
  await fsp.writeFile(
    concatList,
    muxedPaths.map((p) => `file '${p.replace(/\\/g, '/').replace(/'/g, "'\\''")}'`).join('\n') + '\n',
    'utf8',
  );
  const bodyAssembled = path.join(OUT_DIR, 'body-narrated.mp4');
  runCmd('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'concat', '-safe', '0', '-i', concatList,
    '-c', 'copy',
    '-movflags', '+faststart',
    bodyAssembled,
  ], 'concat-chapters');

  const bodyMs = probeDurationMs(bodyAssembled);
  console.log(`ASSEMBLED body-narrated.mp4 -> ${(bodyMs / 1000).toFixed(2)}s (6 chapters, 0s dead-air transitions)`);

  // 3. Write narration-report.json + SRT + VTT + 52px high-contrast centered ASS subtitles
  const narrationReportPath = path.join(OUT_DIR, 'narration-report.json');
  const combinedNarration = {
    engine: 'edge-tts',
    language: 'zh-CN',
    voice: STORY.narration.voice,
    rate: STORY.narration.edgeRate,
    padMode: 'audio-first',
    timeline: {
      sourceDurationMs: bodyMs,
      outputDurationMs: bodyMs,
      expectedDurationMs: bodyMs,
      totalPaddingMs: 0,
    },
    cues: combinedCues,
  };
  await fsp.writeFile(narrationReportPath, JSON.stringify(combinedNarration, null, 2) + '\n', 'utf8');

  const vttPath = path.join(OUT_DIR, 'subtitles.vtt');
  const srtPath = path.join(OUT_DIR, 'subtitles.srt');
  const assPath = path.join(OUT_DIR, 'subtitles.ass');

  const formatCueList = (fmt) => {
    const sep = fmt === 'vtt' ? '.' : ',';
    const head = fmt === 'vtt' ? 'WEBVTT\n\n' : '';
    return head + subCues.map((c, idx) => `${idx + 1}\n${fmtStamp(c.startMs, sep)} --> ${fmtStamp(c.endMs, sep)}\n${c.text}`).join('\n\n') + '\n';
  };
  const vttText = formatCueList('vtt');
  const srtText = formatCueList('srt');
  await fsp.writeFile(vttPath, vttText, 'utf8');
  await fsp.writeFile(srtPath, srtText, 'utf8');

  // ASS style: 52px bold #141815 ink with crisp pure white #FFFFFF 3.5px halo,
  // vertically & horizontally centered inside the dedicated subtitle stage (y: 1322..1512 -> center y=1417, x=540)
  // Every cue fits comfortably on 1 crisp single line (<=16.8 CJK width -> x roughly 130..950, clearing right Xiaohongshu icons!)
  const assLines = [
    '[Script Info]',
    'ScriptType: v4.00+',
    'PlayResX: 1080',
    'PlayResY: 1920',
    'WrapStyle: 2',
    '',
    '[V4+ Styles]',
    'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    'Style: Default,Microsoft YaHei,52,&H00151814,&H00151814,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,1,0,1,3.5,0,5,72,72,0,1',
    '',
    '[Events]',
    'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
    ...subCues.map((c) => `Dialogue: 0,${fmtAssTime(c.startMs)},${fmtAssTime(c.endMs)},Default,,0,0,0,,{\\an5\\pos(540,1417)}${wrapSubtitleSafe(c.text, 16.8)}`),
    '',
  ];
  const assText = assLines.join('\n');
  await fsp.writeFile(assPath, assText, 'utf8');

  await fsp.writeFile(
    path.join(OUT_DIR, 'subtitle-report.json'),
    JSON.stringify({
      timing: 'Edge-TTS WordBoundary exact millisecond alignment',
      subtitleCount: subCues.length,
      fontSize: 52,
      alignment: 'center-anchor (514, 1417) inside y=1322..1512 subtitle stage',
      q20Rect: [90, 260, 900, 900],
      takeawayRect: [72, 1178, 936, 128],
      subtitleStageRect: [72, 1322, 936, 190],
      progressRect: [72, 1528, 936, 120],
      bottomSafeAreaPx: 272,
      cues: subCues,
    }, null, 2) + '\n',
    'utf8',
  );

  // 4. Render 4 Xiaohongshu 3:4-safe & 9:16-safe covers + final cover.png
  const brandIconUri = fileDataUri(path.join(__dirname, 'assets', 'icon-octobbtools.png'));
  const coverHtmls = await renderCovers(brandIconUri);

  // 5. Write narration script & recording guide BEFORE compliance gate so they're verified too!
  const scriptMd = [
    `# OctoBBTools v${STORY.version} 完整能力演示 · 解说文稿`,
    '',
    `- **配音引擎**：Edge TTS（\`${STORY.narration.voice}\` · 晓晓女声 · 语速 \`${STORY.narration.edgeRate}\`）`,
    `- **画幅规格**：9:16 竖屏 \`1080×1920\`（居中 Q20 原始 \`1:1\` 画面 + 大字要点卡 + 52px 同步字幕 + 6 步进度条 + 272px 底部安全区）`,
    `- **总时长**：约 ${(bodyMs / 1000).toFixed(1)} 秒（Audio-First 词级时间戳卡点，0 秒冻帧）`,
    '',
    ...STORY.segments.flatMap((s) => [
      `## ${s.chapter} — ${s.title}`,
      '',
      s.beats.map((b) => `- ${panguClean(b.sub)}`).join('\n'),
      '',
    ]),
  ].join('\n');
  await fsp.writeFile(path.join(OUT_DIR, '解说文稿.md'), scriptMd, 'utf8');

  // Automated Xiaohongshu anti-throttling & subtitle hygiene gate!
  runComplianceGate({
    stageHtml: await fsp.readFile(path.join(__dirname, 'stage.html'), 'utf8'),
    storyRaw: await fsp.readFile(path.join(__dirname, 'story.json'), 'utf8'),
    assText,
    srtText,
    scriptMd,
    coverHtmls,
  });

  // 6. Burn 52px ASS subtitles onto body-narrated.mp4
  const bodyCaptioned = path.join(BUILD_DIR, 'body-captioned.mp4');
  const relAss = path.relative(REPO_ROOT, assPath).replace(/\\/g, '/');
  console.log('BURNING 52px dedicated-stage subtitles...');
  runCmd('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-i', bodyAssembled,
    '-map', '0:v:0', '-map', '0:a:0',
    '-vf', `ass=${relAss}`,
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
    '-c:a', 'copy',
    '-movflags', '+faststart',
    bodyCaptioned,
  ], 'burn-subtitles');

  // 7. Embed cover.png as attached_pic with --intro-duration-ms 0 (0.0s instant hook!)
  const finalVideo = path.join(OUT_DIR, `OctoBBTools-完整能力演示-v${STORY.version}.mp4`);
  const coverPath = path.join(OUT_DIR, 'cover.png');
  console.log('EMBEDDING cover.png as attached_pic (0s silent intro -> instant 0.0s hook!)...');
  runCmd(process.execPath, [
    path.join(SKILL_DIR, 'scripts', 'embed-video-cover.mjs'),
    '--video', bodyCaptioned,
    '--cover', coverPath,
    '--out', finalVideo,
    '--intro-duration-ms', '0',
    '--report', path.join(OUT_DIR, 'cover-embed-report.json'),
  ], 'embed-cover');

  const finalMs = probeDurationMs(finalVideo);

  // 8. Write unified report.json & assemble-report.json
  await fsp.writeFile(
    path.join(OUT_DIR, 'assemble-report.json'),
    JSON.stringify({
      createdAt: new Date().toISOString(),
      mode: 'audio-first-seamless-concat',
      outputVideo: finalVideo,
      durationMs: finalMs,
      totalPaddingMs: 0,
      segments: segmentTimeline,
      transitions: [],
    }, null, 2) + '\n',
    'utf8',
  );

  const combinedReportPath = path.join(OUT_DIR, 'report.json');
  const combinedReport = {
    createdAt: new Date().toISOString(),
    title: STORY.title,
    scenario: STORY.name,
    dataMode: STORY.dataMode,
    audience: STORY.audience,
    surface: STORY.surface,
    durationMs: finalMs,
    narration: { enabled: true, engine: 'edge-tts', voice: STORY.narration.voice, rate: STORY.narration.edgeRate },
    qualityGates: { maxOverflow: 0, maxPaddingMs: 0, complianceGatePassed: true },
    pageErrors: [],
    consoleMessages: [],
    responseErrors: [],
    steps: segmentTimeline.map((s) => ({
      label: s.id,
      url: '/stage.html',
      highlightVisible: false,
      overflow: 0,
      startMs: s.startMs,
      endMs: s.endMs,
    })),
    captions: combinedCues.map((c) => ({
      title: c.title,
      body: c.body,
      narration: c.text,
      startMs: c.startMs,
      endMs: c.endMs,
    })),
  };
  await fsp.writeFile(combinedReportPath, JSON.stringify(combinedReport, null, 2) + '\n', 'utf8');

  // 9. Run repo-demo-recorder validate-recording-report.mjs (Windows concat contact-sheet adapter)
  const mediaReportPath = path.join(OUT_DIR, 'media-report.json');
  const frameReviewDir = path.join(OUT_DIR, 'frame-review');
  const validateSrc = await fsp.readFile(path.join(SKILL_DIR, 'scripts', 'validate-recording-report.mjs'), 'utf8');
  const vStart = validateSrc.indexOf('    runFfmpeg([\n      "-y",\n      "-pattern_type"');
  const vEnd = validateSrc.indexOf('\n  }\n\n  const review =', vStart);
  let validateScript = path.join(SKILL_DIR, 'scripts', 'validate-recording-report.mjs');
  if (vStart >= 0 && vEnd >= 0) {
    const vRep = `    const inputs = path.join(outputDir, "contact-inputs.txt")\n`
      + `    await writeFile(inputs, selectedSamples.map(sample => "file '" + sample.file.replace(/\\\\/g, "/").replace(/'/g, "'\\\\''") + "'").join("\\n"))\n`
      + `    try {\n`
      + `      runFfmpeg(["-y", "-f", "concat", "-safe", "0", "-i", inputs,\n`
      + `        "-vf", \`scale=270:-1,tile=\${columns}x\${rows}:padding=8:margin=8:color=white\`,\n`
      + `        "-frames:v", "1", contactSheet])\n`
      + `    } finally { await (await import("node:fs/promises")).unlink(inputs) }`;
    validateScript = path.join(BUILD_DIR, 'validate-runtime.mjs');
    await fsp.writeFile(validateScript, validateSrc.slice(0, vStart) + vRep + validateSrc.slice(vEnd), 'utf8');
  }
  console.log('RUNNING validate-recording-report.mjs...');
  const valRes = runCmd(process.execPath, [
    validateScript,
    combinedReportPath,
    '--video', finalVideo,
    '--narration-report', narrationReportPath,
    '--require-audio',
    '--require-cover-art',
    '--min-audio-max-db', '-18',
    '--expect-width', '1080',
    '--expect-height', '1920',
    '--write-media-report', mediaReportPath,
    '--write-frame-review', frameReviewDir,
  ], 'validate');
  console.log(valRes.stdout.trim());

  // 10. Whole-video contact sheet + blackdetect + 6-chapter spot frames
  const totalSec = finalMs / 1000;
  const interval = Math.max(4, Math.floor(totalSec / 12));
  runCmd('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-i', finalVideo, '-map', '0:v:0',
    '-vf', `fps=1/${interval},scale=270:480,tile=4x3:padding=8:margin=8:color=0xF6F3EC`,
    '-frames:v', '1', '-update', '1',
    path.join(QA_DIR, 'contact-sheet.png'),
  ], 'qa-contact-sheet');

  const spotChecks = [
    ['opening-0.4s.png', '0.4'],
    ['seg01-home.png', ((segmentTimeline[0].startMs + 10200) / 1000).toFixed(2)],
    ['seg02-map.png', ((segmentTimeline[1].startMs + segmentTimeline[1].durationMs * 0.72) / 1000).toFixed(2)],
    ['seg03-voice.png', ((segmentTimeline[2].startMs + segmentTimeline[2].durationMs * 0.55) / 1000).toFixed(2)],
    ['seg04-email.png', ((segmentTimeline[3].startMs + segmentTimeline[3].durationMs * 0.65) / 1000).toFixed(2)],
    ['seg05-browser.png', ((segmentTimeline[4].startMs + segmentTimeline[4].durationMs * 0.75) / 1000).toFixed(2)],
    ['seg06-about.png', ((segmentTimeline[5].startMs + segmentTimeline[5].durationMs * 0.45) / 1000).toFixed(2)],
  ];
  for (const [name, sec] of spotChecks) {
    runCmd('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-ss', sec, '-i', finalVideo, '-map', '0:v:0',
      '-frames:v', '1', '-update', '1',
      path.join(QA_DIR, name),
    ], `qa-${name}`);
  }

  const bd = spawnSync('ffmpeg', [
    '-hide_banner', '-nostats', '-i', finalVideo,
    '-vf', 'blackdetect=d=1:pix_th=0.02', '-an', '-f', 'null', '-',
  ], { encoding: 'utf8' });
  await fsp.writeFile(path.join(QA_DIR, 'blackdetect.log'), bd.stderr || '', 'utf8');
  const blackHits = (bd.stderr || '').split('\n').filter((l) => l.includes('black_start'));
  console.log('BLACKDETECT_HITS', blackHits.length, 'FINAL_MAX_VOL_DB', probeMaxVolumeDb(finalVideo));

  // 11. Generate review.html
  console.log('GENERATING review.html...');
  runCmd(process.execPath, [
    path.join(SKILL_DIR, 'scripts', 'generate-review-page.mjs'),
    '--report', combinedReportPath,
    '--video', finalVideo,
    '--media-report', mediaReportPath,
    '--narration-report', narrationReportPath,
    '--cover', coverPath,
    '--cover-candidates', CAND_DIR,
    '--frame-review', frameReviewDir,
    '--out', path.join(OUT_DIR, 'review.html'),
  ], 'review-page');

  const guideMd = [
    `# OctoBBTools 9:16 混合演示视频 · Audio-First 重录指南`,
    '',
    '## 一键全自动重录与后期（Audio-First 词级卡点）',
    '```powershell',
    'node scripts/recordings/octobbtools-showcase/synth_tts.mjs',
    'node scripts/recordings/octobbtools-showcase/record_segments.mjs',
    'node scripts/recordings/octobbtools-showcase/build_video.mjs',
    '```',
    '',
    '## 可选：采集 Q20 真机 720×720 截屏并自动混入',
    '保持 Q20 亮屏解锁且开启开发模式，连接 USB 后运行：',
    '```powershell',
    '$env:BB10_DEV_PASSWORD = "你的开发模式密码"',
    'python scripts/recordings/octobbtools-showcase/capture_q20_shots.py',
    '```',
    '',
    '## 审片',
    '直接打开 `docs/recordings/octobbtools-showcase/review.html` 同屏核对最终视频、字幕、封面候选、音量报告与关键帧。',
    '',
  ].join('\n');
  await fsp.writeFile(path.join(OUT_DIR, 'RECORDING_GUIDE.md'), guideMd, 'utf8');

  console.log('ALL_DONE ->', finalVideo, `${(fs.statSync(finalVideo).size / (1024 * 1024)).toFixed(2)} MB`, `${(finalMs / 1000).toFixed(1)}s`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

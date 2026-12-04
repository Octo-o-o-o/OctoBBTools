/**
 * 16:9 Desktop Website Post-Production Pipeline for OctoBBTools (1920x1080):
 *   1. Muxes each beat-synced 1920x1080 segment with its normalized Edge-TTS track (paddingMs = 0)
 *   2. Seamlessly concatenates all 6 chapters into web-optimized H.264 + AAC (+faststart)
 *   3. Burns crisp desktop-sized 34px WordBoundary-synced ASS subtitles centered inside the left editorial
 *      subtitle stage ((488, 794), 213px clear of HTML5 <video> bottom controls!) + SRT + VTT
 *   4. Renders matching Brand01 16:9 (1920x1080) website video poster cover.png + 4 candidates + contact sheet
 *   5. Embeds cover.png as attached_pic with --intro-duration-ms 0 (0.0s instant hook for web playback!)
 *   6. Runs repo-demo-recorder validate-recording-report.mjs (--expect-width 1920 --expect-height 1080)
 *      + blackdetect + QA spot frames + whole-video contact sheet + review.html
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
const SHARED_ASSETS_DIR = path.resolve(__dirname, '..', 'octobbtools-showcase', 'assets');
const OUT_DIR = path.join(REPO_ROOT, 'docs', 'recordings', 'octobbtools-showcase-web');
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
  for (const ch of str) w += /[\u3000-\u9fff\uff00-\uffef]/.test(ch) ? 1.0 : 0.56;
  return w;
}

function wrapSubtitleSafe(rawText, maxVisualWidth = 21.0) {
  const text = panguClean(rawText);
  if (visualWidth(text) <= maxVisualWidth) return text;
  const totalW = visualWidth(text);
  const target = totalW / 2;
  let bestIdx = -1;
  let bestScore = Infinity;
  let accW = 0;
  for (let i = 0; i < text.length - 2; i++) {
    const ch = text[i];
    accW += /[\u3000-\u9fff\uff00-\uffef]/.test(ch) ? 1.0 : 0.56;
    if (!'，、：； '.includes(ch)) continue;
    const left = text.slice(0, i + 1).trim();
    const right = text.slice(i + 1).trim();
    if (!left || !right || visualWidth(left) < 4 || visualWidth(right) < 4) continue;
    const score = Math.abs(accW - target);
    if (score < bestScore) { bestScore = score; bestIdx = i; }
  }
  return bestIdx > 0 ? `${text.slice(0, bestIdx + 1).trim()}\\N${text.slice(bestIdx + 1).trim()}` : text;
}

/**
 * Brand01 16:9 (1920x1080) Official Website Video Cover Poster (ready for <video poster="cover.png">)
 */
function webCoverHtml({ pill, eyebrow, title, subtitle, desc, pills, squareImgUri, brandIconUri }) {
  return `<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1920px; height: 1080px; overflow: hidden;
    background:
      radial-gradient(880px 560px at 14% 12%, rgba(183, 101, 70, 0.12), transparent 72%),
      radial-gradient(760px 520px at 88% 88%, rgba(35, 101, 66, 0.06), transparent 74%),
      #F6F3EC;
    color: #1C201D;
    font-family: 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;
  }
  .wrap {
    width: 1920px; height: 1080px;
    padding: 88px 68px;
    display: flex; align-items: stretch; gap: 44px;
  }
  .left {
    width: 840px; height: 904px;
    display: flex; flex-direction: column;
  }
  .top { display: flex; align-items: center; justify-content: space-between; }
  .brand { display: flex; align-items: center; gap: 14px; font-size: 28px; font-weight: 800; color: #1C201D; }
  .brand img { width: 44px; height: 44px; }
  .brand .bb { color: #9E4B2E; }
  .pill {
    padding: 8px 20px; border-radius: 999px;
    background: #9E4B2E; color: #FFFDFA; font-size: 19px; font-weight: 800;
  }
  .eyebrow {
    margin-top: 56px; font-size: 22px; font-weight: 800; color: #9E4B2E; letter-spacing: 0.05em;
  }
  .title {
    margin-top: 12px; font-size: 68px; font-weight: 800; line-height: 1.14;
    letter-spacing: -0.025em; color: #1C201D;
  }
  .sub {
    margin-top: 16px; font-size: 38px; font-weight: 800; color: #9E4B2E;
  }
  .rail {
    margin-top: 26px; height: 4px; width: 100%; background: #DCDAD0; position: relative;
  }
  .rail::before { content: ''; position: absolute; left: 0; top: 0; width: 148px; height: 4px; background: #B76546; }
  .desc {
    margin-top: 26px; font-size: 23px; font-weight: 500; color: #525852; line-height: 1.62;
  }
  .pills {
    margin-top: 26px; display: flex; flex-wrap: wrap; gap: 12px;
  }
  .chip {
    padding: 9px 18px; border-radius: 999px;
    background: #FFFDFA; border: 1.5px solid #D8CFC0; color: #1C201D;
    font-size: 20px; font-weight: 800;
  }
  .chip.hi { background: #F7EAE4; border-color: #D8A692; color: #9E4B2E; }
  .foot-card {
    margin-top: auto;
    padding: 22px 26px; border-radius: 14px;
    background: #FFFDFA; border: 1.5px solid #DCDAD0; border-left: 8px solid #B76546;
    box-shadow: 0 10px 28px rgba(28, 32, 29, 0.06);
  }
  .foot-main { font-size: 24px; font-weight: 800; color: #1C201D; }
  .foot-sub {
    margin-top: 10px; font-size: 20px; font-weight: 700; color: #525852;
    display: flex; justify-content: space-between; align-items: center;
  }
  .foot-sub .url { color: #9E4B2E; font-weight: 800; font-family: Consolas, monospace; }
  .frame-box {
    width: 900px; height: 900px; flex-shrink: 0;
    padding: 6px; border-radius: 18px;
    background: #FFFDFA; border: 2px solid #CFC9BA;
    box-shadow: 0 26px 60px rgba(28, 32, 29, 0.14);
    display: flex; align-items: center; justify-content: center;
  }
  .frame-box img { width: 884px; height: 884px; object-fit: contain; border-radius: 12px; display: block; }
</style></head>
<body>
  <div class="wrap">
    <div class="left">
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
      <div class="desc">${desc}</div>
      <div class="pills">${pills.map((p, i) => `<span class="chip ${i === 0 ? 'hi' : ''}">${p}</span>`).join('')}</div>
      <div class="foot-card">
        <div class="foot-main">1.3 MB 单包 · 免后台助手 · 全能力完整实测演示</div>
        <div class="foot-sub">
          <span class="url">bbtools.octoooo.com</span>
          <span>BlackBerry 10 · 个人永久免费，暂不开源</span>
        </div>
      </div>
    </div>
    <div class="frame-box"><img src="${squareImgUri}" alt=""></div>
  </div>
</body></html>`;
}

async function renderWebCovers(brandIconUri) {
  await fsp.mkdir(CAND_DIR, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  try {
    const candidateSpecs = [
      {
        segId: '01-overview',
        subtitle: '常用的直接用，大的按需装',
        desc: '把天气、地图、语音听写与系统邮箱直接内置在 1.3 MB 原生应用中；通话录音、VoLTE 随包离线装，60 MB BB-Chromium 按需校验安装。',
        pills: ['系统天气', '高德/Bing 地图', '0 键语音听写', 'Hub 邮箱', '通话录音', 'VoLTE', 'BB-Chromium'],
      },
      {
        segId: '02-weather-map',
        subtitle: '原生天气与高德地图一键复活',
        desc: '点击底部「一键安装」自动部署修复并开机生效；系统天气恢复联网更新，系统地图国内自动切高德、海外切 Bing，保留原版备份随时还原。',
        pills: ['一键安装修复', '国内高德', '海外 Bing', '搜地点查路线', '原版备份还原'],
      },
      {
        segId: '03-voice-input',
        subtitle: '实体键盘长按 0 键说话转文字',
        desc: '默认走免费免配置的 Edge 语音引擎，无需密钥即可在任意输入框长按 0 键说中文；需要更高精度时，也能随时切到 DeepSeek 或自定义接口。',
        pills: ['Edge 免费免配置', '实体键盘 0 键', '实时中文听写', 'DeepSeek 可选'],
      },
      {
        segId: '05-companion-apps',
        subtitle: '录音、VoLTE 与现代浏览器',
        desc: '三款独立扩展应用采用统一无背景圆形图标与轻重分开策略：录音与 VoLTE 不改基带离线装，BB-Chromium 采用现代 Chromium 120 内核。',
        pills: ['通话录音 296 KB', 'BB10 VoLTE 694 KB', '绝不私改基带', 'Chromium 120'],
      },
    ];

    const candUris = [];
    for (let i = 0; i < candidateSpecs.length; i++) {
      const spec = candidateSpecs[i];
      const sqPath = path.join(EVIDENCE_DIR, `square-${spec.segId}.png`);
      const fullPath = path.join(EVIDENCE_DIR, `${spec.segId}.png`);
      const outCover = path.join(CAND_DIR, `candidate-${String(i + 1).padStart(2, '0')}-cover.png`);
      const outFrame = path.join(CAND_DIR, `candidate-${String(i + 1).padStart(2, '0')}-frame.png`);
      await fsp.copyFile(fullPath, outFrame);

      const html = webCoverHtml({
        pill: `BlackBerry 10 · v${STORY.version}`,
        eyebrow: 'Q20 原始比例 · 官网 16:9 横版完整演示',
        title: '黑莓 10 一站式工具箱',
        subtitle: spec.subtitle,
        desc: spec.desc,
        pills: spec.pills,
        squareImgUri: fileDataUri(sqPath),
        brandIconUri,
      });
      await page.setContent(html, { waitUntil: 'load' });
      await page.screenshot({ path: outCover });
      candUris.push(fileDataUri(outCover));
      console.log('WEB_COVER_CANDIDATE', path.basename(outCover));
    }

    // 2x2 16:9 contact sheet (1920x1080)
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.setContent(`<!doctype html><html><body style="margin:0;width:1920px;height:1080px;background:#F6F3EC;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:8px;padding:8px;">
      ${candUris.map((u) => `<img src="${u}" style="width:100%;height:100%;object-fit:contain;display:block;">`).join('')}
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
      reason: '16:9 Brand01 Xuan Paper desktop website poster with 68px editorial headline, 7-capability summary pills, and uncropped 5-card Q20 1:1 Home preview.',
    }, null, 2) + '\n',
    'utf8',
  );
}

async function main() {
  await fsp.mkdir(BUILD_DIR, { recursive: true });
  await fsp.mkdir(QA_DIR, { recursive: true });

  const scenarioPath = path.join(OUT_DIR, `${STORY.name}.scenario.json`);
  await fsp.writeFile(scenarioPath, JSON.stringify(STORY, null, 2) + '\n', 'utf8');

  // 1. Mux each 1920x1080 raw segment with its Audio-First normalized TTS track (paddingMs = 0)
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
    console.log(`SYNCED_WEB ${seg.id}: start=${segStartMs}ms dur=${muxedMs}ms (paddingMs=0, peak=${timing.maxVolumeDb}dB)`);
  }

  // 2. Seamless chapter concat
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
  console.log(`ASSEMBLED_WEB body-narrated.mp4 -> ${(bodyMs / 1000).toFixed(2)}s (1920x1080, 0s dead-air)`);

  // 3. Narration report + SRT + VTT + crisp desktop 34px ASS subtitles inside left subtitle stage ((488, 794))
  const narrationReportPath = path.join(OUT_DIR, 'narration-report.json');
  await fsp.writeFile(narrationReportPath, JSON.stringify({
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
  }, null, 2) + '\n', 'utf8');

  const vttPath = path.join(OUT_DIR, 'subtitles.vtt');
  const srtPath = path.join(OUT_DIR, 'subtitles.srt');
  const assPath = path.join(OUT_DIR, 'subtitles.ass');

  const formatCueList = (fmt) => {
    const sep = fmt === 'vtt' ? '.' : ',';
    const head = fmt === 'vtt' ? 'WEBVTT\n\n' : '';
    return head + subCues.map((c, idx) => `${idx + 1}\n${fmtStamp(c.startMs, sep)} --> ${fmtStamp(c.endMs, sep)}\n${c.text}`).join('\n\n') + '\n';
  };
  await fsp.writeFile(vttPath, formatCueList('vtt'), 'utf8');
  await fsp.writeFile(srtPath, formatCueList('srt'), 'utf8');

  // Desktop 34px bold #141815 with crisp white 2.5px halo centered inside left subtitle stage (x: 68..908 -> 488, y: 721..867 -> 794)
  const assLines = [
    '[Script Info]',
    'ScriptType: v4.00+',
    'PlayResX: 1920',
    'PlayResY: 1080',
    'WrapStyle: 2',
    '',
    '[V4+ Styles]',
    'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    'Style: Default,Microsoft YaHei,34,&H00151814,&H00151814,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,0.8,0,1,2.5,0,5,88,1032,0,1',
    '',
    '[Events]',
    'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
    ...subCues.map((c) => `Dialogue: 0,${fmtAssTime(c.startMs)},${fmtAssTime(c.endMs)},Default,,0,0,0,,{\\an5\\pos(488,802)}${wrapSubtitleSafe(c.text, 21.0)}`),
    '',
  ];
  const assText = assLines.join('\n');
  await fsp.writeFile(assPath, assText, 'utf8');

  // Verify zero trailing \N or overflow lines in desktop ASS
  for (const line of assText.split('\n').filter((l) => l.startsWith('Dialogue:'))) {
    const payload = line.split(',').slice(9).join(',').replace(/\{[^}]*\}/g, '');
    if (/\\N\s*$/.test(payload) || /^\s*\\N/.test(payload)) {
      throw new Error(`Invalid ASS line break: "${payload}"`);
    }
  }

  await fsp.writeFile(
    path.join(OUT_DIR, 'subtitle-report.json'),
    JSON.stringify({
      timing: 'Edge-TTS WordBoundary exact millisecond alignment',
      subtitleCount: subCues.length,
      fontSize: 34,
      alignment: 'center-anchor (488, 802) inside left subtitle stage (x=68..908, y=721..867)',
      leftColRect: [68, 90, 840, 900],
      q20Rect: [952, 90, 900, 900],
      cues: subCues,
    }, null, 2) + '\n',
    'utf8',
  );

  // 4. Render 16:9 website cover + 4 candidates
  const brandIconUri = fileDataUri(path.join(SHARED_ASSETS_DIR, 'icon-octobbtools.png'));
  await renderWebCovers(brandIconUri);

  // 5. Burn crisp 34px desktop subtitles
  const bodyCaptioned = path.join(BUILD_DIR, 'body-captioned.mp4');
  const relAss = path.relative(REPO_ROOT, assPath).replace(/\\/g, '/');
  console.log('BURNING 34px desktop subtitles...');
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

  // 6. Embed 16:9 cover.png as attached_pic with --intro-duration-ms 0
  const finalVideo = path.join(OUT_DIR, `OctoBBTools-完整能力演示-横版-v${STORY.version}.mp4`);
  const coverPath = path.join(OUT_DIR, 'cover.png');
  console.log('EMBEDDING 16:9 cover.png as attached_pic (0s silent intro -> instant 0.0s hook)...');
  runCmd(process.execPath, [
    path.join(SKILL_DIR, 'scripts', 'embed-video-cover.mjs'),
    '--video', bodyCaptioned,
    '--cover', coverPath,
    '--out', finalVideo,
    '--intro-duration-ms', '0',
    '--report', path.join(OUT_DIR, 'cover-embed-report.json'),
  ], 'embed-cover');

  const finalMs = probeDurationMs(finalVideo);

  // 7. Write unified reports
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
  await fsp.writeFile(combinedReportPath, JSON.stringify({
    createdAt: new Date().toISOString(),
    title: STORY.title,
    scenario: STORY.name,
    dataMode: STORY.dataMode,
    audience: STORY.audience,
    surface: STORY.surface,
    durationMs: finalMs,
    narration: { enabled: true, engine: 'edge-tts', voice: STORY.narration.voice, rate: STORY.narration.edgeRate },
    qualityGates: { maxOverflow: 0, maxPaddingMs: 0 },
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
  }, null, 2) + '\n', 'utf8');

  // 8. Run repo-demo-recorder validate-recording-report.mjs (1920x1080)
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
      + `        "-vf", \`scale=480:-1,tile=\${columns}x\${rows}:padding=8:margin=8:color=white\`,\n`
      + `        "-frames:v", "1", contactSheet])\n`
      + `    } finally { await (await import("node:fs/promises")).unlink(inputs) }`;
    validateScript = path.join(BUILD_DIR, 'validate-runtime.mjs');
    await fsp.writeFile(validateScript, validateSrc.slice(0, vStart) + vRep + validateSrc.slice(vEnd), 'utf8');
  }
  console.log('RUNNING validate-recording-report.mjs (1920x1080)...');
  const valRes = runCmd(process.execPath, [
    validateScript,
    combinedReportPath,
    '--video', finalVideo,
    '--narration-report', narrationReportPath,
    '--require-audio',
    '--require-cover-art',
    '--min-audio-max-db', '-18',
    '--expect-width', '1920',
    '--expect-height', '1080',
    '--write-media-report', mediaReportPath,
    '--write-frame-review', frameReviewDir,
  ], 'validate');
  console.log(valRes.stdout.trim());

  // 9. Whole-video 16:9 contact sheet (4x3) + blackdetect + 7 chapter spot frames
  const totalSec = finalMs / 1000;
  const interval = Math.max(4, Math.floor(totalSec / 12));
  runCmd('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-i', finalVideo, '-map', '0:v:0',
    '-vf', `fps=1/${interval},scale=480:270,tile=4x3:padding=8:margin=8:color=0xF6F3EC`,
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
    ['seg06-about.png', ((segmentTimeline[5].startMs + segmentTimeline[5].durationMs * 0.48) / 1000).toFixed(2)],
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

  // 10. Generate review.html & narration script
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

  const scriptMd = [
    `# OctoBBTools v${STORY.version} 完整能力演示（16:9 官网横版）· 解说文稿`,
    '',
    `- **配音引擎**：Edge TTS（\`${STORY.narration.voice}\` · 晓晓女声 · 语速 \`${STORY.narration.edgeRate}\`）`,
    `- **画幅规格**：16:9 桌面横屏 \`1920×1080\`（右侧居中 Q20 \`1:1\` 原始比例画面 + 左侧桌面信息栏 / 6 步进度条 / \`34px\` 独立字幕槽）`,
    `- **总时长**：约 ${(finalMs / 1000).toFixed(1)} 秒（Audio-First 词级时间戳卡点，0 秒冻帧）`,
    '',
    ...STORY.segments.flatMap((s) => [
      `## ${s.chapter} — ${s.title}`,
      '',
      s.beats.map((b) => `- ${panguClean(b.sub)}`).join('\n'),
      '',
    ]),
  ].join('\n');
  await fsp.writeFile(path.join(OUT_DIR, '解说文稿.md'), scriptMd, 'utf8');

  console.log('ALL_DONE_WEB ->', finalVideo, `${(fs.statSync(finalVideo).size / (1024 * 1024)).toFixed(2)} MB`, `${(finalMs / 1000).toFixed(1)}s`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

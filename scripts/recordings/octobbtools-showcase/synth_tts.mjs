/**
 * Audio-First Edge-TTS synthesizer (zh-CN-XiaoxiaoNeural) with exact WordBoundary beat alignment.
 * Outputs per segment into docs/recordings/octobbtools-showcase/build/:
 *   - <segId>-tts.m4a  (48kHz stereo AAC, peak-normalized to -5.0 dB, prefixed by leadInMs silence)
 *   - <segId>-beats.json (exact startMs / endMs for every beat + totalAudioMs + targetVideoMs)
 */
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..', '..', '..');
const OUT_DIR = path.join(REPO_ROOT, 'docs', 'recordings', 'octobbtools-showcase');
const BUILD_DIR = path.join(OUT_DIR, 'build');
const STORY = JSON.parse(fs.readFileSync(path.join(__dirname, 'story.json'), 'utf8'));

function runCmd(cmd, args, label) {
  const res = spawnSync(cmd, args, { cwd: REPO_ROOT, encoding: 'utf8' });
  if (res.status !== 0) {
    throw new Error(`[${label}] exit=${res.status}\nSTDOUT:\n${(res.stdout || '').slice(-2000)}\nSTDERR:\n${(res.stderr || '').slice(-2000)}`);
  }
  return res;
}

function probeDurationMs(filePath) {
  const res = runCmd('ffprobe', [
    '-v', 'error', '-show_entries', 'format=duration',
    '-of', 'default=nw=1:nk=1', filePath,
  ], 'ffprobe');
  return Math.round(parseFloat(res.stdout.trim()) * 1000);
}

function probeMaxVolumeDb(filePath) {
  const res = spawnSync('ffmpeg', [
    '-hide_banner', '-i', filePath, '-vn', '-af', 'volumedetect', '-f', 'null', '-',
  ], { encoding: 'utf8' });
  const m = (res.stderr || '').match(/max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB/);
  return m ? parseFloat(m[1]) : -99;
}

function normChars(str) {
  return String(str || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');
}

function alignBeatsToWordBoundaries(beats, words, rawDurationMs, leadInMs) {
  // Build normalized character timeline over Edge-TTS WordBoundary tokens
  const charSpans = [];
  for (const w of words) {
    const startMs = Math.round(w.offset / 10000);
    const durMs = Math.max(20, Math.round(w.duration / 10000));
    const endMs = startMs + durMs;
    const clean = normChars(w.text);
    if (!clean) continue;
    for (let k = 0; k < clean.length; k++) {
      const cStart = startMs + Math.round((durMs * k) / clean.length);
      const cEnd = startMs + Math.round((durMs * (k + 1)) / clean.length);
      charSpans.push({ ch: clean[k], startMs: cStart, endMs: cEnd });
    }
  }
  const stream = charSpans.map((c) => c.ch).join('');

  let cursor = 0;
  const rawAligned = [];
  for (let i = 0; i < beats.length; i++) {
    const b = beats[i];
    const target = normChars(b.tts);
    let idx = -1;
    if (target.length > 0) {
      // Exact search near cursor first, then shorter prefix/suffix fallback
      const searchFrom = Math.max(0, cursor - 4);
      idx = stream.indexOf(target, searchFrom);
      if (idx < 0 && target.length >= 4) {
        idx = stream.indexOf(target.slice(0, 4), searchFrom);
      }
      if (idx < 0 && target.length >= 2) {
        idx = stream.indexOf(target.slice(0, 2), searchFrom);
      }
    }
    if (idx >= 0 && idx < charSpans.length) {
      const endIdx = Math.min(charSpans.length - 1, idx + Math.max(1, target.length) - 1);
      rawAligned.push({
        ...b,
        matched: true,
        startMs: charSpans[idx].startMs + leadInMs,
        endMs: charSpans[endIdx].endMs + leadInMs,
      });
      cursor = endIdx + 1;
    } else {
      rawAligned.push({ ...b, matched: false, startMs: null, endMs: null });
    }
  }

  // Fill any unmatched beats proportionally & ensure strict monotonic, gap-free subtitle continuity
  const totalSpanEnd = rawDurationMs + leadInMs;
  for (let i = 0; i < rawAligned.length; i++) {
    if (!rawAligned[i].matched) {
      const prevEnd = i > 0 ? rawAligned[i - 1].endMs : leadInMs;
      let nextIdx = i + 1;
      while (nextIdx < rawAligned.length && !rawAligned[nextIdx].matched) nextIdx++;
      const nextStart = nextIdx < rawAligned.length ? rawAligned[nextIdx].startMs : totalSpanEnd;
      const span = Math.max(300, nextStart - prevEnd);
      const count = nextIdx - i;
      rawAligned[i].startMs = Math.round(prevEnd + (span * 0) / count);
      rawAligned[i].endMs = Math.round(prevEnd + (span * 1) / count);
    }
  }

  // Clean subtitle transitions: close tiny micro-gaps (<= 450ms) so subtitles never flicker off mid-sentence
  for (let i = 0; i < rawAligned.length; i++) {
    if (i < rawAligned.length - 1) {
      const nextStart = rawAligned[i + 1].startMs;
      if (rawAligned[i].endMs > nextStart - 20) {
        rawAligned[i].endMs = Math.max(rawAligned[i].startMs + 220, nextStart - 20);
      } else if (nextStart - rawAligned[i].endMs <= 480) {
        rawAligned[i].endMs = nextStart - 20;
      }
    } else {
      rawAligned[i].endMs = Math.min(totalSpanEnd, Math.max(rawAligned[i].endMs + 160, totalSpanEnd - 60));
    }
  }

  return rawAligned.map(({ matched, ...rest }) => rest);
}

const PY_HELPER = `
import asyncio, json, sys, edge_tts

async def main():
    spec_path = sys.argv[1]
    with open(spec_path, 'r', encoding='utf-8') as f:
        spec = json.load(f)
    for item in spec['items']:
        c = edge_tts.Communicate(
            item['text'],
            spec['voice'],
            rate=spec['rate'],
            pitch=spec['pitch'],
            volume=spec['volume'],
            boundary='WordBoundary',
        )
        words = []
        with open(item['mp3'], 'wb') as out:
            async for ch in c.stream():
                if ch['type'] == 'audio':
                    out.write(ch['data'])
                elif ch['type'] == 'WordBoundary':
                    words.append({
                        'offset': ch['offset'],
                        'duration': ch['duration'],
                        'text': ch['text'],
                    })
        with open(item['wordsJson'], 'w', encoding='utf-8') as wf:
            json.dump(words, wf, ensure_ascii=False, indent=2)
        print('SYNTH_OK', item['id'], 'words=', len(words))

asyncio.run(main())
`;

async function main() {
  await fsp.mkdir(BUILD_DIR, { recursive: true });
  const leadInMs = STORY.narration.leadInMs ?? 140;
  const tailBreathMs = STORY.narration.tailBreathMs ?? 280;

  const pyPath = path.join(BUILD_DIR, '_edge_tts_batch.py');
  const specPath = path.join(BUILD_DIR, '_edge_tts_spec.json');
  await fsp.writeFile(pyPath, PY_HELPER.trim() + '\n', 'utf8');

  const items = STORY.segments.map((seg) => ({
    id: seg.id,
    text: seg.beats.map((b) => b.tts).join(''),
    mp3: path.join(BUILD_DIR, `${seg.id}-raw.mp3`),
    wordsJson: path.join(BUILD_DIR, `${seg.id}-words.json`),
  }));

  await fsp.writeFile(specPath, JSON.stringify({
    voice: STORY.narration.voice,
    rate: STORY.narration.edgeRate,
    pitch: STORY.narration.edgePitch || '+0Hz',
    volume: STORY.narration.edgeVolume || '+0%',
    items,
  }, null, 2) + '\n', 'utf8');

  console.log(`Synthesizing ${items.length} segments via Edge-TTS (${STORY.narration.voice}, rate=${STORY.narration.edgeRate})...`);
  const pyRes = runCmd('uvx', ['--with', 'edge-tts', 'python', pyPath, specPath], 'edge-tts-batch');
  console.log(pyRes.stdout.trim());

  let totalEstMs = 0;
  for (let i = 0; i < STORY.segments.length; i++) {
    const seg = STORY.segments[i];
    const item = items[i];
    const words = JSON.parse(await fsp.readFile(item.wordsJson, 'utf8'));
    const rawDurationMs = probeDurationMs(item.mp3);
    const rawMaxDb = probeMaxVolumeDb(item.mp3);
    const gainDb = rawMaxDb > -45 ? Math.max(-4, Math.min(12, Number((-5.0 - rawMaxDb).toFixed(1)))) : 0;

    // Produce clean 48kHz stereo M4A with leadInMs silence prefix + tailBreathMs silence suffix + peak normalization to -5.0 dB
    const outM4a = path.join(BUILD_DIR, `${seg.id}-tts.m4a`);
    const targetDurationMs = leadInMs + rawDurationMs + tailBreathMs;
    const filterParts = [
      `adelay=${leadInMs}|${leadInMs}`,
      `apad=pad_dur=${(tailBreathMs / 1000).toFixed(3)}`,
    ];
    if (Math.abs(gainDb) >= 0.3) {
      filterParts.push(`volume=${gainDb}dB`);
    }
    filterParts.push('alimiter=limit=0.92');

    runCmd('ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-i', item.mp3,
      '-af', filterParts.join(','),
      '-ar', '48000', '-ac', '2',
      '-c:a', 'aac', '-b:a', '192k',
      '-t', (targetDurationMs / 1000).toFixed(3),
      outM4a,
    ], `norm-${seg.id}`);

    const finalAudioMs = probeDurationMs(outM4a);
    const finalMaxDb = probeMaxVolumeDb(outM4a);
    const alignedBeats = alignBeatsToWordBoundaries(seg.beats, words, rawDurationMs, leadInMs);

    const beatMap = {};
    for (const b of alignedBeats) beatMap[b.id] = b;

    const timingOut = {
      id: seg.id,
      voice: STORY.narration.voice,
      rate: STORY.narration.edgeRate,
      leadInMs,
      tailBreathMs,
      rawDurationMs,
      audioDurationMs: finalAudioMs,
      targetVideoMs: finalAudioMs,
      maxVolumeDb: finalMaxDb,
      narrationText: item.text,
      beats: alignedBeats,
      beatMap,
    };
    await fsp.writeFile(
      path.join(BUILD_DIR, `${seg.id}-beats.json`),
      JSON.stringify(timingOut, null, 2) + '\n',
      'utf8',
    );
    totalEstMs += finalAudioMs;
    console.log(
      `TTS_READY ${seg.id}: raw=${rawDurationMs}ms final=${finalAudioMs}ms peak=${finalMaxDb}dB (gain=${gainDb >= 0 ? '+' : ''}${gainDb}dB)`,
    );
    for (const b of alignedBeats) {
      console.log(`   [${String(b.startMs).padStart(5)}..${String(b.endMs).padStart(5)}] (${b.id}) ${b.sub}`);
    }
  }
  console.log(`TOTAL_NARRATED_RUNTIME_EST: ${(totalEstMs / 1000).toFixed(2)}s`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

(() => {
  const root = document.documentElement;
  const toastEl = document.getElementById('toast');
  let toastTimer = null;

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('show'), 2000);
  }

  function safeStoreGet(key, fallback) {
    try {
      return localStorage.getItem(key) || fallback;
    } catch {
      return fallback;
    }
  }
  function safeStoreSet(key, val) {
    try {
      localStorage.setItem(key, val);
    } catch {
      // ignore storage restrictions in private browsing
    }
  }

  // Standard Light / Dark theme toggle with Sun / Moon icon
  let siteUi = null;
  const siteUiEl = document.getElementById('site-i18n');
  if (siteUiEl) {
    try {
      siteUi = JSON.parse(siteUiEl.textContent || '{}');
    } catch {
      siteUi = null;
    }
  }
  const themeBtn = document.getElementById('themeToggle');
  const themeMeta = document.querySelector('meta[name="theme-color"]');
  function applyTheme(pref) {
    const dark = pref === 'dark' || (pref === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    root.dataset.theme = dark ? 'dark' : 'light';
    root.dataset.preference = pref;
    if (themeMeta) themeMeta.setAttribute('content', dark ? '#121613' : '#F6F3EC');
    if (themeBtn) {
      const zh = root.dataset.lang === 'zh';
      const label = siteUi
        ? (dark ? (siteUi.theme_to_light || 'Switch to Light Mode') : (siteUi.theme_to_dark || 'Switch to Dark Mode'))
        : (dark ? (zh ? '切换到浅色模式' : 'Switch to Light Mode') : (zh ? '切换到深色模式' : 'Switch to Dark Mode'));
      themeBtn.setAttribute('aria-label', label);
      themeBtn.setAttribute('title', label);
    }
  }
  const savedTheme = safeStoreGet('octobbtools-theme', 'system');
  applyTheme(savedTheme);
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      safeStoreSet('octobbtools-theme', next);
      root.classList.add('theme-switching');
      applyTheme(next);
      requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('theme-switching')));
      const zh = root.dataset.lang === 'zh';
      const msg = siteUi
        ? (next === 'dark' ? (siteUi.toast_dark || 'Switched to Dark mode') : (siteUi.toast_light || 'Switched to Light mode'))
        : (next === 'dark' ? (zh ? '已切换到深色模式' : 'Switched to Dark mode') : (zh ? '已切换到浅色模式' : 'Switched to Light mode'));
      showToast(msg);
    });
  }

  // Page language follows the static HTML route (/ for zh-CN, /en/ for en) so search crawlers index both cleanly.
  const langBtn = document.getElementById('langToggle');
  function applyLang(lang) {
    root.dataset.lang = lang;
    root.lang = lang === 'en' ? 'en' : 'zh-CN';
    document.querySelectorAll('[data-zh][data-en]').forEach((el) => {
      el.textContent = lang === 'en' ? el.dataset.en : el.dataset.zh;
    });
    applyTheme(root.dataset.preference || 'system');
    renderLayer(activeLayer);
    syncSponsorWidgets();
  }

  // Interactive BB10 720x720 Preview Tabs (Home / Voice / Email / Font / About)
  document.querySelectorAll('.stage-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = btn.dataset.tab;
      document.querySelectorAll('.stage-tab').forEach((b) => b.classList.toggle('active', b === btn));
      document.querySelectorAll('.bb-pane').forEach((p) => p.classList.toggle('active', p.dataset.pane === target));
    });
  });

  // Two-Track Install Guide Tabs (Existing VoLTE / Rooted vs New User)
  document.querySelectorAll('.track-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = btn.dataset.track;
      document.querySelectorAll('.track-tab').forEach((b) => b.classList.toggle('active', b === btn));
      document.querySelectorAll('.track-pane').forEach((p) => p.classList.toggle('active', p.dataset.trackPane === target));
    });
  });

  // Safety & Design Layers
  const LAYERS = [
    {
      kicker: '01 · DIRECT ROOT BRIDGE',
      zhTitle: '免后台常驻，按需直调 Root',
      enTitle: 'Zero Daemon, Direct Root on Demand',
      zhBody: '界面以常规黑莓应用运行，仅在修复或安装时通过私有管道调用 AutoRoot V4。无需额外安装后台助手，装好单个 BAR 就能用。',
      enBody: 'Runs as a standard BB10 app and invokes AutoRoot V4 only when needed over a private pipe — no background daemon or PC scripts.',
      zhCode: `// 单包执行通道\n{\n  "package": "com.octoooo.octobbtools",\n  "bridge": "async QProcess -> u_root / __root",\n  "background_daemon": false\n}`,
      enCode: `// Single-BAR Execution Bridge\n{\n  "package": "com.octoooo.octobbtools",\n  "bridge": "async QProcess -> u_root / __root",\n  "background_daemon": false\n}`
    },
    {
      kicker: '02 · INTEGRITY CHECK',
      zhTitle: '装前验指纹，不降级覆盖',
      enTitle: 'SHA-256 Verified, Never Downgrades',
      zhBody: '内置包与外部 BB-Chromium 浏览器在安装前都会校验大小和 SHA-256；若手机已是同版或新版，会自动跳过保护现有环境。',
      enBody: 'Every bundled payload and the optional BB-Chromium package is SHA-256 verified before install; newer versions already on-device are always preserved.',
      zhCode: `// 校验策略\n{\n  "bundled_offline": ["weather", "map", "voice", "recorder", "volte", "auth"],\n  "optional_external": ["bb10-browser.bar"],\n  "integrity": "exact_size + sha256 + no_downgrade"\n}`,
      enCode: `// Integrity Policy\n{\n  "bundled_offline": ["weather", "map", "voice", "recorder", "volte", "auth"],\n  "optional_external": ["bb10-browser.bar"],\n  "integrity": "exact_size + sha256 + no_downgrade"\n}`
    },
    {
      kicker: '03 · CLEAN PERSISTENCE',
      zhTitle: '重启不失效，工具箱零自启',
      enTitle: 'Clean Cold-Boot Persistence',
      zhBody: '天气、地图、语音与系统字体各自维护独立自启段，关机重启自动恢复；工具箱本身不加开机自启，本地缓存冷启动仅约 138 ms。',
      enBody: 'Weather, Maps, Voice, and System Font maintain isolated startup hooks. OctoBBTools itself installs zero boot hooks and launches in ~138 ms from cache.',
      zhCode: `# 开机自启（Q10 / Q20 / Passport）\n系统天气      -> 独立自启 (1)\n系统地图      -> 独立自启 + 自动恢复信任 (1)\n语音输入      -> 独立自启 + 自动重定向听写 (1)\n系统字体      -> 独立挂载 + 自动重建字库 (1)\nOctoBBTools  -> 零开机钩子 (0)`,
      enCode: `# Boot Hooks (Q10 / Q20 / Passport)\nStock Weather -> isolated hook (1)\nStock Maps    -> isolated hook + pathtrust (1)\nVoice Input   -> isolated hook + redirect (1)\nSystem Font   -> isolated ln -sPf + zygote (1)\nOctoBBTools   -> zero boot hook (0)`
    },
    {
      kicker: '04 · SAFETY BOUNDARY',
      zhTitle: '安全有退路，隐私不留痕',
      enTitle: 'Reversible & Private by Default',
      zhBody: '不碰 /radio 基带与只读 /base 分区、不删系统商店；地图备份与系统字体均可一键还原；邮箱授权码走内存管道直写后立刻销毁，不落共享目录。',
      enBody: 'Never touches /radio, read-only /base, or App World. Stock Maps and System Font both support one-tap restore. Email auth codes stay off shared storage and are deleted immediately.',
      zhCode: `// 安全边界\n{\n  "modify_radio": false,\n  "modify_base_ro": false,\n  "font_one_tap_restore": true,\n  "email_secret_in_shared": false,\n  "license": "PolyForm-Noncommercial-1.0.0"\n}`,
      enCode: `// Safety Boundaries\n{\n  "modify_radio": false,\n  "modify_base_ro": false,\n  "font_one_tap_restore": true,\n  "email_secret_in_shared": false,\n  "license": "PolyForm-Noncommercial-1.0.0"\n}`
    }
  ];

  let activeLayer = 0;
  function renderLayer(idx) {
    activeLayer = idx;
    const item = LAYERS[idx];
    const en = root.dataset.lang === 'en';
    const kEl = document.getElementById('layerKicker');
    const tEl = document.getElementById('layerTitle');
    const bEl = document.getElementById('layerBody');
    const cEl = document.getElementById('layerCode');
    if (kEl) kEl.textContent = item.kicker;
    if (tEl) tEl.textContent = en ? item.enTitle : item.zhTitle;
    if (bEl) bEl.textContent = en ? item.enBody : item.zhBody;
    if (cEl) cEl.textContent = en ? item.enCode : item.zhCode;
    document.querySelectorAll('.layer-item').forEach((btn, i) => btn.classList.toggle('active', i === idx));
  }
  document.querySelectorAll('.layer-item').forEach((btn, i) => {
    btn.addEventListener('click', () => renderLayer(i));
  });

  const sponsorState = { provider: 'alipay', amount: 'custom' };
  const AMOUNT_LABELS = {
    custom: { zh: '自选金额', en: 'Custom' },
    '9_90': { zh: '¥9.90', en: 'CNY 9.90' },
    '19_90': { zh: '¥19.90', en: 'CNY 19.90' },
    '29_90': { zh: '¥29.90', en: 'CNY 29.90' }
  };
  function syncSponsorWidgets() {
    const en = root.dataset.lang === 'en';
    const providerLabel = sponsorState.provider === 'wechat'
      ? (en ? 'WeChat Pay' : '微信支付')
      : (en ? 'Alipay' : '支付宝');
    const amountLabel = (AMOUNT_LABELS[sponsorState.amount] || AMOUNT_LABELS.custom)[en ? 'en' : 'zh'];
    const qrSrc = `/site-assets/support/${sponsorState.provider}-${sponsorState.amount}.png`;
    const hint = sponsorState.amount === 'custom'
      ? (en
        ? `Scan with ${providerLabel} and enter any amount. Please verify recipient in your payment app.`
        : `请用${providerLabel}扫码，自行填写金额，并在支付应用中核对收款人。`)
      : (en
        ? `Scan with ${providerLabel} for ${amountLabel}. Please verify recipient and amount in your payment app.`
        : `请用${providerLabel}扫码，并在支付应用中核对收款人与金额（${amountLabel}）。`);

    document.querySelectorAll('[data-sponsor-widget]').forEach((widget) => {
      widget.querySelectorAll('[data-provider]').forEach((btn) => {
        const active = btn.dataset.provider === sponsorState.provider;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      widget.querySelectorAll('[data-amount]').forEach((btn) => {
        const active = btn.dataset.amount === sponsorState.amount;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      const img = widget.querySelector('.sponsor-qr-img');
      if (img && img.getAttribute('src') !== qrSrc) {
        img.setAttribute('src', qrSrc);
      }
      const badge = widget.querySelector('[data-sponsor-label]');
      if (badge) badge.textContent = `${providerLabel} · ${amountLabel}`;
      const hintEl = widget.querySelector('[data-sponsor-hint]');
      if (hintEl) hintEl.textContent = hint;
    });
  }

  document.querySelectorAll('[data-sponsor-widget]').forEach((widget) => {
    widget.querySelectorAll('[data-provider]').forEach((btn) => {
      btn.addEventListener('click', () => {
        sponsorState.provider = btn.dataset.provider;
        syncSponsorWidgets();
      });
    });
    widget.querySelectorAll('[data-amount]').forEach((btn) => {
      btn.addEventListener('click', () => {
        sponsorState.amount = btn.dataset.amount;
        syncSponsorWidgets();
      });
    });
  });

  const sponsorModal = document.getElementById('sponsorModal');
  const videoModal = document.getElementById('videoModal');
  const demoVideo = document.getElementById('demoVideoPlayer');
  const chapterBtns = Array.from(document.querySelectorAll('[data-video-seek]'));

  function syncBodyScrollLock() {
    const anyOpen = (sponsorModal && !sponsorModal.hidden) || (videoModal && !videoModal.hidden);
    document.body.style.overflow = anyOpen ? 'hidden' : '';
  }

  function setSponsorModal(open) {
    if (!sponsorModal) return;
    sponsorModal.hidden = !open;
    syncBodyScrollLock();
    if (open) syncSponsorWidgets();
  }
  document.querySelectorAll('[data-open-sponsor]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      setSponsorModal(true);
    });
  });
  document.querySelectorAll('[data-close-sponsor]').forEach((el) => {
    el.addEventListener('click', () => setSponsorModal(false));
  });

  function syncActiveChapter(currentSec) {
    if (!chapterBtns.length) return;
    let activeIdx = 0;
    for (let i = 0; i < chapterBtns.length; i += 1) {
      const start = Number(chapterBtns[i].dataset.videoSeek || 0);
      if (currentSec + 0.2 >= start) activeIdx = i;
    }
    chapterBtns.forEach((btn, idx) => btn.classList.toggle('active', idx === activeIdx));
  }

  function setVideoModal(open) {
    if (!videoModal) return;
    videoModal.hidden = !open;
    syncBodyScrollLock();
    if (demoVideo) {
      if (open) {
        if (demoVideo.readyState === 0) demoVideo.load();
        syncActiveChapter(demoVideo.currentTime || 0);
        const playPromise = demoVideo.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(() => {});
        }
      } else {
        demoVideo.pause();
      }
    }
  }

  document.querySelectorAll('[data-open-video]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      setVideoModal(true);
    });
  });
  document.querySelectorAll('[data-close-video]').forEach((el) => {
    el.addEventListener('click', () => setVideoModal(false));
  });
  chapterBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!demoVideo) return;
      const target = Number(btn.dataset.videoSeek || 0);
      demoVideo.currentTime = target;
      syncActiveChapter(target);
      const p = demoVideo.play();
      if (p && typeof p.catch === 'function') p.catch(() => {});
    });
  });
  if (demoVideo) {
    demoVideo.addEventListener('timeupdate', () => syncActiveChapter(demoVideo.currentTime || 0));
  }

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (videoModal && !videoModal.hidden) setVideoModal(false);
    else if (sponsorModal && !sponsorModal.hidden) setSponsorModal(false);
  });

  const initialLang = root.dataset.lang === 'en' ? 'en' : 'zh';
  applyLang(initialLang);
  if (langBtn && langBtn.tagName === 'A') {
    const syncLangHref = () => {
      const targetPath = root.dataset.lang === 'en' ? '/' : '/en/';
      langBtn.setAttribute('href', `${targetPath}${window.location.hash}`);
    };
    syncLangHref();
    window.addEventListener('hashchange', syncLangHref);
    langBtn.addEventListener('click', syncLangHref);
  } else if (langBtn) {
    langBtn.addEventListener('click', () => {
      const next = root.dataset.lang === 'en' ? 'zh' : 'en';
      applyLang(next);
    });
  }

  // Copy SHA-256
  document.querySelectorAll('[data-copy-sha]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const sha = btn.dataset.copySha;
      try {
        await navigator.clipboard.writeText(sha);
        showToast(root.dataset.lang === 'en' ? 'SHA-256 copied' : '已复制安装包校验值');
      } catch {
        showToast(sha.slice(0, 20) + '...');
      }
    });
  });
})();

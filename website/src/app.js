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

  // Standard Light / Dark theme toggle with Sun / Moon icon
  const themeBtn = document.getElementById('themeToggle');
  const themeMeta = document.querySelector('meta[name="theme-color"]');
  function applyTheme(pref) {
    const dark = pref === 'dark' || (pref === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    root.dataset.theme = dark ? 'dark' : 'light';
    root.dataset.preference = pref;
    if (themeMeta) themeMeta.setAttribute('content', dark ? '#121613' : '#F6F3EC');
    if (themeBtn) {
      const en = root.dataset.lang === 'en';
      const label = dark ? (en ? 'Switch to Light Mode' : '切换到浅色模式') : (en ? 'Switch to Dark Mode' : '切换到深色模式');
      themeBtn.setAttribute('aria-label', label);
      themeBtn.setAttribute('title', label);
    }
  }
  const savedTheme = localStorage.getItem('octobbtools-theme') || 'system';
  applyTheme(savedTheme);
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
      localStorage.setItem('octobbtools-theme', next);
      root.classList.add('theme-switching');
      applyTheme(next);
      requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('theme-switching')));
      const en = root.dataset.lang === 'en';
      showToast(next === 'dark' ? (en ? 'Switched to Dark mode' : '已切换到深色模式') : (en ? 'Switched to Light mode' : '已切换到浅色模式'));
    });
  }

  // Bilingual toggle (中 / EN)
  const langBtn = document.getElementById('langToggle');
  function applyLang(lang) {
    root.dataset.lang = lang;
    root.lang = lang === 'en' ? 'en' : 'zh-CN';
    document.querySelectorAll('[data-zh][data-en]').forEach((el) => {
      el.textContent = lang === 'en' ? el.dataset.en : el.dataset.zh;
    });
    if (langBtn) langBtn.textContent = lang === 'en' ? '中 / EN' : 'EN / 中';
    applyTheme(root.dataset.preference || 'system');
    renderLayer(activeLayer);
    syncSponsorWidgets();
  }

  // Interactive BB10 720x720 Preview Tabs (Home / Voice / Email / About)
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
      zhTitle: '单文件直连 Root，免装后台助手',
      enTitle: 'Single BAR, Direct Root Bridge',
      zhBody: 'OctoBBTools 界面以标准黑莓应用权限运行，需要执行修复或安装时，直接通过异步管道调用 AutoRoot V4 原生 Root 入口（自动兼容 u_root / __root）。无需额外安装后台常驻助手，也无需电脑脚本引导，装完单个 BAR 即可使用。',
      enBody: 'The Cascades UI runs in the standard BB10 sandbox and invokes AutoRoot V4 natively (auto-selecting u_root / __root) over a private pipe only when needed — zero background daemon and zero PC setup scripts.',
      zhCode: `// 单包架构与执行通道\n{\n  "package": "com.octoooo.octobbtools",\n  "bridge": "async QProcess -> u_root / __root",\n  "background_daemon": false,\n  "pathtrust_before_exec": true\n}`,
      enCode: `// Single-BAR Execution Bridge\n{\n  "package": "com.octoooo.octobbtools",\n  "bridge": "async QProcess -> u_root / __root",\n  "background_daemon": false,\n  "pathtrust_before_exec": true\n}`
    },
    {
      kicker: '02 · INTEGRITY & NO DOWNGRADE',
      zhTitle: '安装前校验完整性，不覆盖更高版本',
      enTitle: 'SHA-256 Verified, Never Downgrades',
      zhBody: '无论是内置在安装包里的天气、地图、语音、录音和 VoLTE，还是放入 downloads 的 BB-Chromium 浏览器（com.octoooo.bb10browser），安装前都会校验大小和 SHA-256；如果手机上已有同版或更新版本会自动跳过。',
      enBody: 'All five bundled payloads and the optional external BB-Chromium package (com.octoooo.bb10browser) are SHA-256 verified before installation. Newer versions already on your phone are never overwritten.',
      zhCode: `// 校验清单\n{\n  "bundled_offline": ["weather", "map", "voice", "recorder", "volte"],\n  "on_device_wizard": ["email"],\n  "optional_external": ["BB-Chromium (com.octoooo.bb10browser)"],\n  "integrity": "exact_size + sha256 + no_downgrade"\n}`,
      enCode: `// Integrity Manifest\n{\n  "bundled_offline": ["weather", "map", "voice", "recorder", "volte"],\n  "on_device_wizard": ["email"],\n  "optional_external": ["BB-Chromium (com.octoooo.bb10browser)"],\n  "integrity": "exact_size + sha256 + no_downgrade"\n}`
    },
    {
      kicker: '03 · CLEAN PERSISTENCE',
      zhTitle: '仅保留必要自启，工具箱本身零常驻',
      enTitle: 'Only Essential Hooks, Zero Toolkit Bloat',
      zhBody: '天气、地图、语音三项系统能力各自维护独立开机段，互不干扰；OctoBBTools 工具箱本身不添加任何开机自启项，冷启动通过本地缓存约 138 ms 完成，并在后台静默同步状态。',
      enBody: 'Weather, Maps, and Voice each maintain an isolated startup block. OctoBBTools itself installs zero boot hooks and cold-starts in ~138 ms from local cache while syncing status in the background.',
      zhCode: `# 开机自启核对（Q20 实测）\n系统天气       -> 独立自启 (1)\n系统地图       -> 独立自启 + 自动恢复信任 (1)\n语音输入       -> 独立自启 + 自动重定向听写 (1)\nOctoBBTools   -> 零常驻 / 零开机钩子 (0)`,
      enCode: `# Boot Hooks (Verified on Q20)\nStock Weather  -> isolated hook (count=1)\nStock Maps     -> isolated hook + cold-boot pathtrust (count=1)\nVoice Input    -> isolated hook + Dragon redirect (count=1)\nOctoBBTools    -> zero daemon / zero boot hook (count=0)`
    },
    {
      kicker: '04 · SAFETY, PRIVACY & POLICY',
      zhTitle: '明确的安全边界，个人永久免费',
      enTitle: 'Clear Safety Boundaries & Personal-Free Policy',
      zhBody: '不修改 /radio 基带分区、不卸载系统商店；系统地图保留原版备份随时可还原；添加邮箱时授权码仅经内存管道写入 root 私有 0700 目录并用完即删。本项目针对个人永久免费，暂不开源。',
      enBody: 'Never modifies /radio or removes sys.appworld. Keeps untouched stock Maps backup for restore. Email auth codes stay off shared storage and are deleted immediately. Free forever for personal use; closed-source.',
      zhCode: `// 安全边界与授权\n{\n  "modify_radio": false,\n  "remove_appworld": false,\n  "email_secret_in_shared": false,\n  "license": "free_for_personal_use (source_closed)"\n}`,
      enCode: `// Safety Boundaries & License\n{\n  "modify_radio": false,\n  "remove_appworld": false,\n  "email_secret_in_shared": false,\n  "license": "free_for_personal_use (source_closed)"\n}`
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
  function setSponsorModal(open) {
    if (!sponsorModal) return;
    sponsorModal.hidden = !open;
    document.body.style.overflow = open ? 'hidden' : '';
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
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && sponsorModal && !sponsorModal.hidden) {
      setSponsorModal(false);
    }
  });

  const savedLang = localStorage.getItem('octobbtools-lang') || 'zh';
  applyLang(savedLang);
  if (langBtn) {
    langBtn.addEventListener('click', () => {
      const next = root.dataset.lang === 'en' ? 'zh' : 'en';
      localStorage.setItem('octobbtools-lang', next);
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

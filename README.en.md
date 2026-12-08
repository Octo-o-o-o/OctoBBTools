# OctoBBTools — All-in-One BlackBerry 10 Toolkit

[中文](README.md) · **English** · [Translating](TRANSLATING.md)

**OctoBBTools** brings essential BlackBerry 10 repairs, daily utilities, and offline companion apps into a single lightweight native Cascades BAR package for BlackBerry Q10, Classic (Q20), and Passport running BB10 OS 10.3.3 with AutoRoot V4.

- **License**: PolyForm Noncommercial 1.0.0 (`LICENSE`). Personal, educational, and non-commercial use is permanently free; commercial licensing is available via `octoooo@octoooo.com`.
- **Website**: <https://bbtools.octoooo.com/en/>

## Included Tools

### Built-in Tools & Wizards
1. **Stock Weather (`sys.weather`)**: Repairs and activates the native BlackBerry Weather app and lock-screen live weather updates.
2. **Stock Maps (`com.tcs.maps`)**: Repairs search, autocomplete, map tiles, and GPS routing with bilingual/international support.
3. **Voice Input**: Hold key `0` (or the Voice key / mic icon on Passport) in any input box to dictate. Built-in free Edge speech works without an API key, alongside DeepSeek, Azure Speech, Google Gemini, and custom OpenAI-compatible endpoints, with quick dictation language selection (`en-US`, `zh-CN`, `vi-VN`, `ja-JP`, `ko-KR`, etc.).
4. **Hub Email Wizard**: Configure Gmail, iCloud, QQ, 163, or custom IMAP/POP3 accounts directly into BlackBerry Hub over direct server connections.
5. **System Font Installer**: Apply custom TrueType (`.ttf`) Unicode/CJK fonts across native Cascades apps, Hub, Stock Browser, and BB-Chromium without modifying read-only OS partitions, with one-tap stock font restore.
6. **Install BAR**: Browse shared storage or microSD and sideload `.bar` packages on-device with system-app overwrite protection.

### Bundled & Companion Apps
- **Call Recorder (`bb10-call-recorder`)**: Offline two-way call recording companion app.
- **BB10 VoLTE (`q10-unicom-volte`)**: VoLTE activator and IMS status helper.
- **BB10 Authenticator (`bb10-authenticator`)**: Zero-network TOTP 2FA authenticator.
- **BB-Chromium (`bb10-browser.bar`)**: Optional Chromium 120 modern browser (place `bb10-browser.bar` into device `downloads/` and install from OctoBBTools).

## Multi-Language Support

OctoBBTools includes built-in **English** (`en`) and **Simplified Chinese** (`zh`), automatically follows the BlackBerry 10 device locale (falling back to English when a language is not yet translated), and provides an in-app **Language** switcher in both the top swipe-down menu (`L`) and **About OctoLab**.

Want to add Vietnamese (`vi`), French (`fr`), German (`de`), or another language? See [TRANSLATING.md](TRANSLATING.md) — dropping a JSON pack into the i18n folders adds your language automatically with zero code edits.

## Building & Verifying

```bash
python tools/check_i18n.py
python app/build_app.py
python -m unittest discover -s tests -v
cd website && npm run build && npm test
```

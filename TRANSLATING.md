# Translating OctoBBTools

OctoBBTools loads every language pack dynamically from bundled JSON files — no C++, QML, or Python code changes are required to add a new language such as Vietnamese (`vi`).

## 1. JSON Schema

Every translation file uses UTF-8 JSON (no BOM):

```json
{
  "_meta": {
    "code": "vi",
    "name": "Vietnamese",
    "native_name": "Tiếng Việt",
    "direction": "ltr",
    "default_asr_language": "vi-VN"
  },
  "strings": {
    "lang_auto": "Theo hệ thống",
    "tools_all_title": "Tất cả công cụ"
  }
}
```

- Missing keys automatically fall back to English (`en.json`).
- Keep positional placeholders such as `{0}`, `{1}` intact; their order may be freely adjusted for natural grammar.

## 2. Where Language Files Live

| Component | Folder | Notes |
| --- | --- | --- |
| Main App UI & On-Device Agent | `app/native/assets/i18n/<lang>.json` | Automatically discovered by `I18n` in C++/QML; `_meta.default_asr_language` sets default voice dictation locale |
| Bundled Stock Maps Patch | `tools/map/i18n/<lang>.json` | Packed dynamically by `tools/package_lib.py` |
| Bundled Weather / Voice Patches | Upstream `bb10-weather-repair` & `bb10-voice-input` repos | Rebuilt into `weather_payload()` / `voice_payload()` automatically |
| Marketing Website (`/<lang>/`) | `website/i18n/<lang>.json` | `website/scripts/build.mjs` auto-generates `dist/<lang>/index.html`, `hreflang` links, and `sitemap.xml` entries |

## 3. Adding Vietnamese (`vi.json`)

1. Copy `app/native/assets/i18n/en.json` -> `app/native/assets/i18n/vi.json`.
2. Update `_meta`:
   - `"code": "vi"`, `"name": "Vietnamese"`, `"native_name": "Tiếng Việt"`, `"direction": "ltr"`, `"default_asr_language": "vi-VN"`.
3. Translate the values inside `"strings"` (never rename keys).
4. Optionally copy `website/i18n/en.json` -> `website/i18n/vi.json` (`"html_lang": "vi"`, `"og_locale": "vi_VN"`) and `tools/map/i18n/en.json` -> `tools/map/i18n/vi.json`.
5. Run the verification suite before opening a Pull Request:

```bash
python tools/check_i18n.py
python -m unittest discover -s tests -v
cd website && npm run build && npm test
```

#!/usr/bin/env python3
"""Validate OctoBBTools i18n packs, key coverage, website packs, and Python 3.2 safety."""
import ast
import html
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER_RE = re.compile(r"\{(\d+)\}")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_pack_dir(i18n_dir, label, required_meta=("code", "name", "native_name", "direction")):
    en_path = i18n_dir / "en.json"
    zh_path = i18n_dir / "zh.json"
    if not en_path.is_file() or not zh_path.is_file():
        raise AssertionError(f"[{label}] Missing en.json or zh.json in {i18n_dir}")

    en_data = load_json(en_path)
    en_strings = en_data.get("strings") or {}
    if not en_strings:
        raise AssertionError(f"[{label}] Empty strings in en.json")

    packs = sorted(i18n_dir.glob("*.json"))
    for pack_path in packs:
        data = load_json(pack_path)
        meta = data.get("_meta") or {}
        for field in required_meta:
            if not str(meta.get(field) or "").strip():
                raise AssertionError(f"[{label}] {pack_path.name} missing _meta.{field}")
        if meta["code"] != pack_path.stem:
            raise AssertionError(f"[{label}] {pack_path.name} _meta.code != filename stem")
        if meta["direction"] not in ("ltr", "rtl"):
            raise AssertionError(f"[{label}] {pack_path.name} invalid direction {meta['direction']!r}")

        strings = data.get("strings") or {}
        if pack_path.name == "zh.json":
            missing = sorted(set(en_strings) - set(strings))
            extra = sorted(set(strings) - set(en_strings))
            if missing or extra:
                raise AssertionError(f"[{label}] zh.json key drift: missing={missing[:5]}, extra={extra[:5]}")

        for key, val in strings.items():
            if not isinstance(val, str) or not val.strip():
                raise AssertionError(f"[{label}] {pack_path.name} empty value for key {key!r}")
            if key in en_strings:
                want_ph = set(PLACEHOLDER_RE.findall(en_strings[key]))
                got_ph = set(PLACEHOLDER_RE.findall(val))
                if pack_path.name == "zh.json" and want_ph != got_ph:
                    raise AssertionError(
                        f"[{label}] {pack_path.name} placeholder mismatch on {key!r}: want={sorted(want_ph)}, got={sorted(got_ph)}"
                    )
                if not got_ph.issubset(want_ph):
                    raise AssertionError(
                        f"[{label}] {pack_path.name} unknown placeholder on {key!r}: {sorted(got_ph - want_ph)}"
                    )

    # Synthetic partial vi.json fallback simulation
    vi_synth = {"_meta": {"code": "vi", "name": "Vietnamese", "native_name": "Tiếng Việt", "direction": "ltr"}, "strings": {}}
    first_key = next(iter(en_strings))
    vi_synth["strings"][first_key] = "Test VI"
    for k in en_strings:
        resolved = vi_synth["strings"].get(k) or en_strings[k]
        if not resolved:
            raise AssertionError(f"[{label}] Synthetic fallback failed on {k}")

    return en_data, packs


def check_key_references(en_strings):
    referenced = set()
    # QML key references
    for qml_path in sorted((ROOT / "app" / "native" / "assets").glob("*.qml")):
        text = qml_path.read_text(encoding="utf-8")
        for m in re.finditer(r'\b(?:t|t1|t2|i18n\.tr|i18n\.tr1|i18n\.tr2)\(\s*"([a-z0-9_]+)"\s*[,\)]', text):
            referenced.add(m.group(1))
        for m in re.finditer(r'\b(?:trKey|tr1Key)\([^,]+,\s*"([a-z0-9_]+)"\s*[,\)]', text):
            referenced.add(m.group(1))
        if qml_path.name == "EmailPage.qml":
            for m in re.finditer(r'"(auto|gmail|icloud|custom|qq|163|126|yeah|sina|aliyun|139|189|sohu|exmail_qq|qiye_aliyun|qiye_163)"', text):
                referenced.add("email_preset_" + m.group(1))

    # C++ key references
    for cpp_path in sorted((ROOT / "app" / "native" / "src").glob("*.cpp")):
        if cpp_path.name == "i18n.cpp":
            continue
        text = cpp_path.read_text(encoding="utf-8")
        for m in re.finditer(r'm_i18n->(?:tr|trf)\(\s*"([a-z0-9_]+)"\s*[,\)]', text):
            referenced.add(m.group(1))
        for m in re.finditer(r'trOrDefault\(\s*"([a-z0-9_]+)"\s*[,\)]', text):
            referenced.add(m.group(1))

    # agent.py structured code literals
    agent_text = (ROOT / "app" / "native" / "assets" / "agent.py").read_text(encoding="utf-8")
    for m in re.finditer(r'"((?:agent|tool|badge|act)_[a-z0-9_]+)"', agent_text):
        cand = m.group(1)
        # Skip dynamic prefixes
        if not cand.endswith("_"):
            referenced.add(cand)

    missing = sorted(referenced - set(en_strings))
    if missing:
        raise AssertionError(f"Keys referenced in QML/C++/agent.py missing from en.json: {missing}")


def check_py32_ast_and_lf():
    agent_path = ROOT / "app" / "native" / "assets" / "agent.py"
    raw = agent_path.read_bytes()
    if b"\r" in raw:
        raise AssertionError("agent.py contains CRLF (\\r\\n); QNX Python requires LF")
    tree = ast.parse(raw.decode("utf-8"), filename=str(agent_path))
    forbidden_nodes = []
    for node in ast.walk(tree):
        name = type(node).__name__
        if name in ("JoinedStr", "NamedExpr", "YieldFrom", "AsyncFunctionDef", "Await"):
            forbidden_nodes.append(name)
        elif isinstance(node, ast.FunctionDef):
            if node.returns is not None or any(a.annotation is not None for a in node.args.args):
                forbidden_nodes.append(f"annotation:{node.name}")
    if forbidden_nodes:
        raise AssertionError(f"agent.py uses Python 3.3+ syntax unsupported on BB10 Python 3.2: {forbidden_nodes[:5]}")


def check_zero_hardcoded_cjk():
    for qml_path in sorted((ROOT / "app" / "native" / "assets").glob("*.qml")):
        for idx, line in enumerate(qml_path.read_text(encoding="utf-8").splitlines(), 1):
            if CJK_RE.search(line):
                raise AssertionError(f"Hardcoded CJK in {qml_path.name}:{idx}: {line.strip()}")

    agent_path = ROOT / "app" / "native" / "assets" / "agent.py"
    for idx, line in enumerate(agent_path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith("#"):
            continue
        if CJK_RE.search(line):
            raise AssertionError(f"Hardcoded CJK in agent.py:{idx}: {line.strip()}")

    for cpp_path in sorted((ROOT / "app" / "native" / "src").glob("*.cpp")):
        if cpp_path.name == "i18n.cpp":
            continue
        for idx, line in enumerate(cpp_path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if CJK_RE.search(line):
                raise AssertionError(f"Hardcoded CJK in {cpp_path.name}:{idx}: {line.strip()}")


def check_website_packs():
    web_i18n = ROOT / "website" / "i18n"
    en_data, web_packs = check_pack_dir(
        web_i18n, "website", required_meta=("code", "name", "native_name", "direction", "html_lang", "og_locale")
    )
    zh_data = load_json(web_i18n / "zh.json")
    for section in ("meta", "ui"):
        en_keys = set((en_data.get(section) or {}).keys())
        zh_keys = set((zh_data.get(section) or {}).keys())
        if en_keys != zh_keys:
            raise AssertionError(f"[website] {section} keys mismatch between en.json and zh.json")

    html_src = (ROOT / "website" / "src" / "index.html").read_text(encoding="utf-8")
    data_ens = {html.unescape(m.group(1)) for m in re.finditer(r'data-en="([^"]*)"', html_src)}
    missing_web = sorted(data_ens - set(en_data["strings"].keys()))
    if missing_web:
        raise AssertionError(f"[website] data-en strings missing from website/i18n/en.json: {missing_web[:5]}")
    return web_packs


def main():
    app_en, app_packs = check_pack_dir(
        ROOT / "app" / "native" / "assets" / "i18n",
        "app",
    )
    if not app_en["_meta"].get("default_asr_language"):
        raise AssertionError("[app] en.json missing _meta.default_asr_language")
    check_key_references(app_en["strings"])
    check_py32_ast_and_lf()
    check_zero_hardcoded_cjk()

    _map_en, map_packs = check_pack_dir(ROOT / "tools" / "map" / "i18n", "map")
    web_packs = check_website_packs()

    print(
        "OK: OctoBBTools i18n validated (app=%d packs/%d keys, map=%d packs, website=%d packs)"
        % (len(app_packs), len(app_en["strings"]), len(map_packs), len(web_packs))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

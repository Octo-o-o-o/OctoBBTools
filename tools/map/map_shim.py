# -*- coding: utf-8 -*-
"""On-device BlackBerry 10 stock Maps repair daemon (Python 3.2).

Listens on 127.0.0.1:8768 and handles:
  1. POST /  -> TCS/NIM TPS RPC:
       - iden!
       - analytics-events-query
       - metadata-source-query  (MAT + BR2..BR18 PNG raster layers)
       - auth-query             (active feature set)
       - fileset-download-query (clean empty reply)
       - search-query / proxpoi-query (Photon TLS1.2 + Open-Meteo + Map Tray categories)
       - geocode-query / reverse-geocode-query (Photon + BigDataCloud fallback)
       - nav-query              (Driving / Walking / Cycling routing via OSRM)
  2. POST /glquery/*            -> BB10 system rimlocp Network Location Provider proxy
                                   (Cell + Wi-Fi + IP WGS-84 indoor positioning)
  3. GET /mat/<mode>            -> zlib-compressed stock COMMON_MATERIAL NBM
  4. GET /tile/<z>/<x>/<y>.png  -> AMap resampled onto the WGS-84 tile grid
                                   (China, HK, Macau) + Bing Maps (world fallback) PNG
"""
from __future__ import print_function

import glob
import json
import math
import os
import re
import socket
import ssl
import struct
import subprocess
import sys
import threading
import time
import zlib

try:
    import pwd
except ImportError:
    pwd = None

try:
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from socketserver import ThreadingMixIn
    from urllib.parse import quote, urljoin, urlparse, urlsplit
    from urllib.request import Request, getproxies, urlopen
except ImportError:
    from BaseHTTPServer import BaseHTTPRequestHandler, HTTPServer
    from SocketServer import ThreadingMixIn
    from urllib import quote, getproxies
    from urlparse import urljoin, urlparse, urlsplit
    from urllib2 import Request, urlopen

HOST = "127.0.0.1"
PORT = 8768
BASE = "/var/bb10_map"
LOG_PATH = BASE + "/shim.log"
CACHE_DIR = BASE + "/tiles"
MAX_CACHE_FILES = 1500
MAX_LOG_BYTES = 512 * 1024

TPSLIB_ID = b"\xf1\xd3\xa2Y\xd0\x11C_il\x0b\x89\xc7y\x0c\xd77cM^"
TPSLIB_OFFSET = 0x19B676
TPSLIB_END = 0x1A37CB
LSS_TPSLIB_ID = b"YAS\xb9$R~-\x9bXH\xb3I\xa5\xafy\xe8\x06\x12\n"
LSS_TPSLIB_OFFSET = 0x17C9F
LSS_TPSLIB_END = 0x1FF93
RE3D_TPSLIB_ID = b"I\xc6\xa7m\x03\xa9\xda\xea=\x8c*\n\x88Jn\x99\xed{f\xef"
RE3D_TPSLIB_OFFSET = 0x1F26E
RE3D_TPSLIB_END = 0x273BC
NIM_LL_SCALE = 186413.51
GPS_PACK_SCALE = 186413.5111036453

LOG_LOCK = threading.Lock()
CACHE_LOCK = threading.Lock()
AMAP_RGB_LOCK = threading.Lock()
MAT_LOCK = threading.Lock()
GLQ_CACHE_LOCK = threading.Lock()
SEARCH_CACHE_LOCK = threading.Lock()
TEMPLATES = []
TMPL_LOOKUP = {}
TPSLIBS = {}
MAT_COMPRESSED = None
CACHE_WRITES = 0
SEARCH_CACHE = {}
AMAP_RGB_CACHE = {}
AMAP_RGB_ORDER = []
AMAP_RGB_MAX = 24
_LEGACY_TILE_CACHE_SWEPT = False
# Below this pixel shift the GCJ/WGS datum error is sub-pixel, so the raw
# AMap tile already lands on the Web Mercator cell BB10 requested.
_WARP_SHIFT_PX = 0.75
_WARP_BLOCK = 16

RIMLOCP_PPS_PATH = "/pps/services/carrier_config/geolocation/rimnetworklocation/location_provider"
WIFI_STATUS_PPS_PATH = "/pps/services/wifi/status"
LSS_PATCHED_LIB = "/var/bb10_map/liblocalsearchservice.so"
LSS_BIN = "/base/services/sys.service.localsearch/localsearchservice"
GLQ_CACHE = {}
GLQ_LAST_CELL_FIX_TS = 0.0
GLQ_MAX_CACHE = 512

# Built-in English fallback if i18n JSON files are absent.
_FALLBACK_PACK = {
    "_meta": {
        "code": "en",
        "name": "English",
        "native_name": "English",
        "direction": "ltr",
        "bing_mkt": "en-US",
        "open_meteo_lang": "en",
        "arcgis_lang": "EN",
    },
    "categories": {
        "AE": "Restaurant",
        "AEA": "Western Restaurant",
        "AEC": "Bar",
        "AED": "Chinese Restaurant",
        "AEE": "Coffee",
        "AEF": "Fast Food",
        "AEG": "Indian Food",
        "AEH": "Italian Food",
        "AEI": "Japanese Food",
        "AEJ": "Mexican Food",
        "AEK": "Pizza",
        "AEL": "Seafood",
        "AEM": "Vegetarian",
        "AEYJ": "Korean Food",
        "AEYP": "Thai Food",
        "ACC": "Gas Station",
        "AIRPORTS": "Airport",
        "AH": "Hotel",
        "AHA": "Guesthouse",
        "AHB": "Campground",
        "AHC": "Hotel",
        "AHD": "Resort",
        "AK": "Shopping Mall",
        "AKA": "Bookstore",
        "AKB": "Convenience Store",
        "AKC": "Department Store",
        "AKD": "Supermarket",
        "AKE": "Pharmacy",
        "AKF": "Shop",
        "AID": "Hospital",
        "AIE": "Hospital",
        "AIC": "Dentist",
        "AIH": "Clinic",
        "AB": "Attraction",
        "ABA": "Bar",
        "ABE": "Cinema",
        "ABF": "Museum",
        "ABG": "Park",
        "ABH": "Theater",
        "ABI": "Stadium",
        "AA": "Bank",
        "AAA": "ATM",
        "AAB": "Bank",
        "AAC": "Bank",
        "AF": "Government",
        "AFA": "Courthouse",
        "AFB": "Library",
        "AFC": "Police Station",
        "AFD": "Post Office",
        "AFE": "School",
        "AC": "Auto Service",
        "ACA": "Auto Repair",
        "ACB": "Car Dealer",
    },
    "strings": {
        "location": "Location",
        "origin": "Origin",
        "destination": "Destination",
        "route": "Route",
        "country_cn": "China",
    },
}

I18N_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n")
_I18N_PACKS = None
_I18N_LOCK = threading.Lock()


def _load_i18n_packs(i18n_dir=None):
    target_dir = i18n_dir or I18N_DIR
    packs = {"en": _FALLBACK_PACK}
    if os.path.isdir(target_dir):
        for name in sorted(os.listdir(target_dir)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(target_dir, name)
            if not os.path.isfile(path):
                continue
            try:
                handle = open(path, "rb")
                try:
                    data = json.loads(handle.read().decode("utf-8"))
                finally:
                    handle.close()
                if not isinstance(data, dict):
                    continue
                meta = data.get("_meta")
                if not isinstance(meta, dict):
                    continue
                code = str(meta.get("code") or name[:-5]).strip().lower().replace("_", "-")
                if code:
                    packs[code] = data
            except Exception:
                pass
    return packs


def _get_i18n_packs():
    global _I18N_PACKS
    with _I18N_LOCK:
        if _I18N_PACKS is None:
            _I18N_PACKS = _load_i18n_packs()
        return _I18N_PACKS


def reload_i18n(i18n_dir=None):
    global _I18N_PACKS
    with _I18N_LOCK:
        _I18N_PACKS = _load_i18n_packs(i18n_dir)
        return _I18N_PACKS


def resolve_language_tag(tag, available=None):
    packs = available if available is not None else _get_i18n_packs()
    if not tag:
        return "en"
    raw = str(tag).strip().split(":", 1)[0].split(".", 1)[0].split("@", 1)[0]
    norm = raw.replace("_", "-").lower()
    if not norm or norm in ("c", "posix", "und", "unknown"):
        return "en"
    if norm in packs:
        return norm
    if norm in ("zh-hant", "zh-tw", "zh-hk", "zh-mo"):
        if "zh-hant" in packs:
            return "zh-hant"
        if "zh" in packs:
            return "zh"
    primary = norm.split("-", 1)[0]
    if primary in ("zh", "zho", "chi", "cmn", "yue"):
        return "zh" if "zh" in packs else "en"
    if primary in packs:
        return primary
    return "en"


def _extract_pps_locale(text):
    for line in str(text).splitlines():
        s = line.strip()
        if not s or s.startswith("@"):
            continue
        for prefix in ("language::", "locale::", "language=", "locale="):
            if s.startswith(prefix):
                val = s[len(prefix):].strip()
                if val:
                    return val
    for token in str(text).replace(":", " ").replace("=", " ").split():
        low = token.lower()
        if low.startswith(("zh", "en", "vi", "fr", "de", "es", "ja", "ko", "ru", "id", "pt", "it", "th")):
            return token
    return ""


def device_language(pps_path="/pps/services/locale/settings"):
    try:
        handle = open(pps_path, "rb")
        try:
            text = handle.read().decode("utf-8", "replace")
        finally:
            handle.close()
    except Exception:
        return "en"
    return resolve_language_tag(_extract_pps_locale(text))


def _pack_for(language=None):
    packs = _get_i18n_packs()
    key = resolve_language_tag(language if language is not None else device_language(), packs)
    return packs.get(key) or packs.get("en") or _FALLBACK_PACK


def _pack_meta(key, default="", language=None):
    pack = _pack_for(language)
    meta = pack.get("_meta") or {}
    val = meta.get(key)
    if val:
        return val
    return (_pack_for("en").get("_meta") or {}).get(key) or default


def _pack_str(key, default="", language=None):
    pack = _pack_for(language)
    strings = pack.get("strings") or {}
    val = strings.get(key)
    if val:
        return val
    return (_pack_for("en").get("strings") or {}).get(key) or default


def _category_keyword(cat, language=None):
    if not cat:
        return ""
    cat_up = cat.upper()
    cats = _pack_for(language).get("categories") or {}
    en_cats = _pack_for("en").get("categories") or _FALLBACK_PACK["categories"]
    return cats.get(cat_up) or cats.get(cat) or en_cats.get(cat_up) or en_cats.get(cat) or cat


def _all_category_values():
    vals = set()
    for pack in _get_i18n_packs().values():
        cats = pack.get("categories") or {}
        for v in cats.values():
            if v:
                vals.add(v)
    return vals


BING_CN_PLACES = "https://cn.bing.com/api/v6/Places/AutoSuggest"
BING_APPID = "D41D8CD98F00B204E9800998ECF8427E1FBE79C2"
AMAP_RGC = "https://ditu.amap.com/service/regeo"
BILI_IP = "https://api.live.bilibili.com/xlive/web-room/v1/index/getIpInfo"
QQ_IP = "https://r.inews.qq.com/api/ip2city"
ARCGIS_FIND = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates"
ARCGIS_RGC = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/reverseGeocode"

# ArcGIS native category mapping for nearby category exploration
ARCGIS_CATEGORIES = {
    "AE": "Food",
    "AEA": "Food",
    "AEC": "Bar or Pub",
    "AED": "Chinese Food",
    "AEE": "Coffee Shop",
    "AEF": "Fast Food",
    "ACC": "Gas Station",
    "AIRPORTS": "Airport",
    "AH": "Hotel",
    "AHC": "Hotel",
    "AHD": "Resort",
    "AK": "Shopping Center",
    "AKA": "Bookstore",
    "AKB": "Convenience Store",
    "AKC": "Department Store",
    "AKD": "Grocery",
    "AKE": "Pharmacy",
    "AID": "Hospital",
    "AIE": "Hospital",
    "AIH": "Medical Clinic",
    "AB": "Tourist Attraction",
    "ABE": "Cinema",
    "ABF": "Museum",
    "ABG": "Park",
    "ABH": "Theater",
    "AA": "Bank",
    "AAA": "ATM",
    "AAB": "Bank",
    "AAC": "Bank",
    "AFB": "Library",
    "AFC": "Police Station",
    "AFD": "Post Office",
    "AFE": "School",
}


def _find_libmaps_candidates():
    found = glob.glob("/apps/com.tcs.maps.*/native/libmaps.so.1.0.0")
    found.extend([
        "/var/bb10_map/libmaps.so.1.0.0.orig",
        "/var/tmp/libmaps.orig",
    ])
    return tuple(found)


def _find_common_material_path():
    found = glob.glob("/apps/com.tcs.maps.*/native/assets/enhancedcontent/COMMON_MATERIAL")
    if found:
        return found[0]
    return "/apps/com.tcs.maps.gYABgCxm2rf5o5xfFP8dPCQnlJY/native/assets/enhancedcontent/COMMON_MATERIAL"


def log(msg, to_stderr=False):
    line = "%.3f %s" % (time.time(), msg)
    raw = (line + "\n").encode("utf-8", "replace")
    with LOG_LOCK:
        try:
            if not os.path.isdir(BASE):
                os.makedirs(BASE)
            if os.path.isfile(LOG_PATH) and os.path.getsize(LOG_PATH) > MAX_LOG_BYTES:
                try:
                    os.rename(LOG_PATH, LOG_PATH + ".old")
                except Exception:
                    pass
            f = open(LOG_PATH, "ab")
            try:
                f.write(raw)
            finally:
                f.close()
        except Exception:
            pass
        if to_stderr:
            try:
                sys.stderr.write(line + "\n")
                sys.stderr.flush()
            except Exception:
                try:
                    sys.stderr.write(raw.decode("ascii", "replace"))
                    sys.stderr.flush()
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# Accurate Mainland China (+ HK/Macau) polygon & WGS-84 <-> GCJ-02 conversion
# ---------------------------------------------------------------------------

_PI = math.pi
_A = 6378245.0
_EE = 0.00669342162296594323

# Simplified clockwise polygon covering Mainland China, Hainan, Hong Kong and Macau.
# Taiwan sits east of this coast and is included separately: AMap's geocoder
# resolves the GCJ-02 point of Taipei 101, not its WGS-84 point.
# Korea, Japan, Mongolia, Vietnam, Laos, Myanmar, India and Russia stay outside.
_CHINA_GCJ_POLY = (
    (53.55, 121.40), (53.20, 125.80), (49.40, 129.60), (48.40, 134.80),
    (45.20, 133.20), (42.50, 130.60), (41.40, 128.10), (39.80, 124.20),
    (38.60, 121.00), (37.50, 122.70), (35.10, 119.50), (31.00, 122.80),
    (29.80, 122.80), (27.00, 120.70), (24.40, 118.60), (22.05, 114.60), (21.85, 113.20),
    (20.00, 111.30), (18.10, 109.70), (18.40, 108.50), (20.10, 109.80),
    (21.45, 108.05), (22.90, 106.70), (22.50, 102.20), (21.15, 101.20),
    (22.00, 99.10), (24.00, 97.55), (27.80, 98.30), (28.20, 94.00),
    (27.40, 88.90), (28.30, 85.00), (30.50, 80.50), (32.80, 78.80),
    (35.50, 77.50), (37.20, 74.80), (39.50, 73.55), (42.20, 79.80),
    (45.00, 80.00), (47.20, 83.00), (49.10, 87.30), (45.00, 90.50),
    (42.80, 96.30), (41.70, 104.50), (43.50, 111.80), (46.50, 119.50),
    (49.50, 117.00), (50.20, 119.30),
)


def _point_in_poly(lat, lon, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        yi, xi = poly[i]
        yj, xj = poly[j]
        if ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-15) + xi
        ):
            inside = not inside
        j = i
    return inside


def in_gcj02_region(lat, lon):
    if not (18.0 <= lat <= 53.6 and 73.4 <= lon <= 135.1):
        return False
    # Taiwan, Penghu and the nearby islands. Same AMap GCJ-02 tile grid.
    if 21.8 <= lat <= 25.4 and 119.3 <= lon <= 122.3:
        return True
    return _point_in_poly(lat, lon, _CHINA_GCJ_POLY)


def should_try_amap(lat, lon):
    # Mainland, Hong Kong, Macau and Taiwan. AMap serves all of them in GCJ-02.
    return in_gcj02_region(lat, lon)


def _transform_lat(x, y):
    r = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * math.sqrt(abs(x))
    r += (20.0 * math.sin(6.0 * x * _PI) + 20.0 * math.sin(2.0 * x * _PI)) * 2.0 / 3.0
    r += (20.0 * math.sin(y * _PI) + 40.0 * math.sin(y / 3.0 * _PI)) * 2.0 / 3.0
    r += (160.0 * math.sin(y / 12.0 * _PI) + 320.0 * math.sin(y * _PI / 30.0)) * 2.0 / 3.0
    return r


def _transform_lon(x, y):
    r = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * math.sqrt(abs(x))
    r += (20.0 * math.sin(6.0 * x * _PI) + 20.0 * math.sin(2.0 * x * _PI)) * 2.0 / 3.0
    r += (20.0 * math.sin(x * _PI) + 40.0 * math.sin(x / 3.0 * _PI)) * 2.0 / 3.0
    r += (150.0 * math.sin(x / 12.0 * _PI) + 300.0 * math.sin(x / 30.0 * _PI)) * 2.0 / 3.0
    return r


def _wgs84_to_gcj02_raw(lat, lon):
    dlat = _transform_lat(lon - 105.0, lat - 35.0)
    dlon = _transform_lon(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * _PI
    magic = math.sin(radlat)
    magic = 1.0 - _EE * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1.0 - _EE)) / (magic * sqrtmagic) * _PI)
    dlon = (dlon * 180.0) / (_A / sqrtmagic * math.cos(radlat) * _PI)
    return lat + dlat, lon + dlon


def wgs84_to_gcj02(lat, lon):
    if not in_gcj02_region(lat, lon):
        return lat, lon
    return _wgs84_to_gcj02_raw(lat, lon)


def gcj02_to_wgs84(lat, lon):
    if not in_gcj02_region(lat, lon):
        return lat, lon
    # One step of the usual approximation still leaves up to ~2 m.
    # Three iterations converge to well under a centimetre.
    wlat = lat
    wlon = lon
    for _ in range(3):
        glat, glon = _wgs84_to_gcj02_raw(wlat, wlon)
        wlat += lat - glat
        wlon += lon - glon
    return wlat, wlon


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def initial_bearing(lat1, lon1, lat2, lon2):
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def tile_center_latlon(z, x, y):
    n = float(1 << z)
    lon = (x + 0.5) / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(_PI * (1.0 - 2.0 * (y + 0.5) / n)))
    lat = math.degrees(lat_rad)
    return lat, lon


def tile_to_quadkey(z, x, y):
    out = []
    for i in range(z, 0, -1):
        d = 0
        m = 1 << (i - 1)
        if x & m:
            d += 1
        if y & m:
            d += 2
        out.append(str(d))
    return "".join(out)


# ---------------------------------------------------------------------------
# TPS library & binary wire codec
# ---------------------------------------------------------------------------

def _parse_tpslib_blob(data):
    num_caps = struct.unpack_from(">I", data, 20)[0]
    p = 24
    for _ in range(num_caps):
        p = data.find(b"\x00", p) + 1
        p = data.find(b"\x00", p) + 1

    templates = []
    lookup = {}
    end = len(data)
    while p + 4 <= end:
        tlen = struct.unpack_from(">I", data, p)[0]
        if tlen < 2 or p + 4 + tlen > end:
            break
        chunk = data[p + 4:p + 4 + tlen]
        parts = [x.decode("ascii") for x in chunk[:-1].split(b"\x00")]
        tid = len(templates)
        templates.append((parts[0], parts[1:]))
        key = (parts[0], tuple(sorted(parts[1:])))
        if key not in lookup:
            lookup[key] = tid
        p += 4 + tlen
    return templates, lookup


def _extract_tpslib_from_file(path, tps_id, offset, end):
    f = open(path, "rb")
    try:
        f.seek(offset)
        blob = f.read(end - offset)
        if blob[:20] == tps_id:
            return blob
        # Fallback: scan full binary in case a minor OS build shifted the section offset
        f.seek(0)
        full = f.read()
    finally:
        f.close()
    idx = full.find(tps_id)
    if idx < 0:
        return None
    span = end - offset
    return full[idx:idx + span]


def load_tpslib(override_path=None):
    global TEMPLATES, TMPL_LOOKUP, TPSLIBS
    data = None
    candidates = (override_path,) if override_path else _find_libmaps_candidates()
    for path in candidates:
        if path and os.path.isfile(path):
            blob = _extract_tpslib_from_file(path, TPSLIB_ID, TPSLIB_OFFSET, TPSLIB_END)
            if blob is not None:
                data = blob
                log("tpslib loaded from %s (%d bytes)" % (path, len(blob)), to_stderr=True)
                break
    if data is None:
        raise RuntimeError("Could not locate embedded tpslib in libmaps.so.1.0.0")

    TEMPLATES, TMPL_LOOKUP = _parse_tpslib_blob(data)
    TPSLIBS[TPSLIB_ID] = (TEMPLATES, TMPL_LOOKUP)
    log("parsed %d Maps TPS templates" % len(TEMPLATES), to_stderr=True)

    # Also load LocalSearchService (SingleSearch) embedded TPSLIB so Maps search & suggestions work
    for lss_path in (LSS_PATCHED_LIB, "/base/usr/lib/liblocalsearchservice.so", "/usr/lib/liblocalsearchservice.so"):
        if os.path.isfile(lss_path):
            try:
                lblob = _extract_tpslib_from_file(lss_path, LSS_TPSLIB_ID, LSS_TPSLIB_OFFSET, LSS_TPSLIB_END)
                if lblob is not None:
                    ltmpl, llook = _parse_tpslib_blob(lblob)
                    TPSLIBS[LSS_TPSLIB_ID] = (ltmpl, llook)
                    log("parsed %d LocalSearch TPS templates from %s" % (len(ltmpl), lss_path), to_stderr=True)
                    break
            except Exception as exc:
                log("lss tpslib load err %s: %s" % (lss_path, exc))

    # Also load RenderEngine3d (Place Details mini-map / StaticMapImage) embedded TPSLIB
    re3d_candidates = list(glob.glob("/apps/com.tcs.maps.*/native/lib/mapview-renderengine/libRenderEngine3d.so"))
    re3d_candidates.append("/base/usr/lib/qt4/plugins/mapview-renderengine/libRenderEngine3d.so")
    for re3d_path in re3d_candidates:
        if os.path.isfile(re3d_path):
            try:
                rblob = _extract_tpslib_from_file(re3d_path, RE3D_TPSLIB_ID, RE3D_TPSLIB_OFFSET, RE3D_TPSLIB_END)
                if rblob is not None:
                    rtmpl, rlook = _parse_tpslib_blob(rblob)
                    TPSLIBS[RE3D_TPSLIB_ID] = (rtmpl, rlook)
                    log("parsed %d RenderEngine3d TPS templates from %s" % (len(rtmpl), re3d_path), to_stderr=True)
                    break
            except Exception as exc:
                log("re3d tpslib load err %s: %s" % (re3d_path, exc))


def uintpack(v):
    out = bytearray()
    while True:
        b = v & 0x7F
        v >>= 7
        if v == 0:
            out.append(b | 0x80)
            return bytes(out)
        out.append(b)


def uintunpack(buf, off):
    val = 0
    shift = 0
    while True:
        b = buf[off]
        off += 1
        val |= (b & 0x7F) << shift
        if b & 0x80:
            return val, off
        shift += 7


def _invert(raw):
    return bytes((b ^ 0xFF) for b in raw)


def decode_tps(buf, obsecure=True, templates=None, exact=False):
    tmpls = templates if templates is not None else TEMPLATES
    off = 0
    n_nodes, off = uintunpack(buf, off)
    topo_bytes = (n_nodes + 3) // 4
    topo = buf[off:off + topo_bytes]
    off += topo_bytes
    tids = []
    for _ in range(n_nodes):
        tid, off = uintunpack(buf, off)
        tids.append(tid)
    nodes = []
    for i in range(n_nodes):
        bits = (topo[i // 4] >> ((3 - (i % 4)) * 2)) & 3
        tname, tattrs = tmpls[tids[i]]
        attrs = {}
        for a in tattrs:
            alen, off = uintunpack(buf, off)
            raw = buf[off:off + alen]
            off += alen
            if obsecure:
                raw = _invert(raw)
            attrs[a] = raw
        nodes.append({
            "tid": tids[i],
            "name": tname,
            "is_last": (bits >> 1) & 1,
            "is_leaf": bits & 1,
            "attrs": attrs,
            "children": [],
        })
    stack = []
    root = None
    for nd in nodes:
        if stack:
            stack[-1]["children"].append(nd)
            if nd["is_last"]:
                stack.pop()
        else:
            root = nd
        if not nd["is_leaf"]:
            stack.append(nd)
    if exact and (not nodes or off != len(buf) or stack or root is not nodes[0]):
        raise ValueError("incomplete TPS tree or trailing data")
    return root


def encode_tps(node, obsecure=True, templates=None, lookup=None):
    tmpls = templates if templates is not None else TEMPLATES
    tmap = lookup if lookup is not None else TMPL_LOOKUP
    flat = []

    def walk(nd, is_last):
        name, attrs, children = nd
        key = (name, tuple(sorted(attrs.keys())))
        tid = tmap.get(key)
        if tid is None:
            raise KeyError("No TPS template for %s %r" % (name, sorted(attrs.keys())))
        is_leaf = 1 if not children else 0
        flat.append((tid, is_last, is_leaf, attrs))
        last_idx = len(children) - 1
        for idx, ch in enumerate(children):
            walk(ch, 1 if idx == last_idx else 0)

    walk(node, 1)
    n = len(flat)
    topo = bytearray((n + 3) // 4)
    tid_buf = bytearray()
    attr_buf = bytearray()
    for i, (tid, is_last, is_leaf, attrs) in enumerate(flat):
        bits = (is_last << 1) | is_leaf
        topo[i // 4] |= bits << ((3 - (i % 4)) * 2)
        tid_buf.extend(uintpack(tid))
        _, tattrs = tmpls[tid]
        for a in tattrs:
            val = attrs[a]
            if isinstance(val, str):
                val = val.encode("utf-8")
            attr_buf.extend(uintpack(len(val)))
            if obsecure:
                attr_buf.extend(_invert(val))
            else:
                attr_buf.extend(val)
    return uintpack(n) + bytes(topo) + bytes(tid_buf) + bytes(attr_buf)


def u32(v):
    return struct.pack(">I", int(v))


def u64(v):
    return struct.pack(">Q", int(v))


def f32(v):
    return struct.pack(">f", float(v))


def f64(v):
    return struct.pack(">d", float(v))


def encode_nim_polyline(points):
    """Encode [(lat, lon), ...] into libnbbase.so data_polyline_from_tps_attr binary format.

    Wire layout (delta_size=4, trailing format byte 0x40):
      [int32_BE lat0][int32_BE lon0]([int32_BE dlat][int32_BE dlon])*[0x40]
      scaled by NIM_LL_SCALE = 186413.51.
    """
    if not points:
        return b""
    out = bytearray()
    prev_lat = int(round(points[0][0] * NIM_LL_SCALE))
    prev_lon = int(round(points[0][1] * NIM_LL_SCALE))
    out.extend(struct.pack(">ii", prev_lat, prev_lon))
    for lat, lon in points[1:]:
        ilat = int(round(lat * NIM_LL_SCALE))
        ilon = int(round(lon * NIM_LL_SCALE))
        out.extend(struct.pack(">ii", ilat - prev_lat, ilon - prev_lon))
        prev_lat = ilat
        prev_lon = ilon
    out.append(0x40)
    return bytes(out)


def decode_google_polyline(encoded):
    """Decode OSRM precision-5 encoded polyline into [(lat, lon), ...]."""
    pts = []
    idx = 0
    n = len(encoded)
    lat = 0
    lon = 0
    while idx < n:
        shift = 0
        res = 0
        while idx < n:
            b = ord(encoded[idx]) - 63
            idx += 1
            res |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        lat += (~(res >> 1)) if (res & 1) else (res >> 1)
        shift = 0
        res = 0
        while idx < n:
            b = ord(encoded[idx]) - 63
            idx += 1
            res |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        lon += (~(res >> 1)) if (res & 1) else (res >> 1)
        pts.append((lat / 1e5, lon / 1e5))
    return pts


def fmt_tree(nd, depth=0):
    parts = ["%s<%s %s>" % (
        "  " * depth,
        nd["name"],
        ", ".join("%s=%r" % (k, v) for k, v in sorted(nd["attrs"].items())),
    )]
    for ch in nd["children"]:
        parts.append(fmt_tree(ch, depth + 1))
    return "\n".join(parts)


def make_frame(target, query_id, tps_tree, templates=None, lookup=None):
    tbytes = target.encode("ascii")
    hdr = bytes([0xC0 | (len(tbytes) - 1)])
    packed = encode_tps(tps_tree, obsecure=True, templates=templates, lookup=lookup)
    payload = bytes([0x00, query_id & 0xFF]) + packed
    return hdr + tbytes + struct.pack(">I", len(payload)) + payload


def _walk_nodes(nd):
    yield nd
    for ch in nd["children"]:
        for sub in _walk_nodes(ch):
            yield sub


def _attr_str(nd, key):
    v = nd["attrs"].get(key)
    if not v:
        return ""
    if isinstance(v, bytes):
        return v.decode("utf-8", "ignore").strip("\x00").strip()
    return str(v).strip()


def _extract_point_with_source(tree):
    """Extract (lat, lon, from_gps) from <point> or 19-byte <gps packed>.

    Both are WGS-84. BB10 draws the GPS dot and every pin in Web Mercator,
    and China raster tiles are resampled from GCJ-02 AMap into that grid.
    from_gps is true only for the hardware packed fix.
    """
    for nd in _walk_nodes(tree):
        if nd["name"] == "point":
            lat_b = nd["attrs"].get("lat")
            lon_b = nd["attrs"].get("lon")
            if lat_b and lon_b and len(lat_b) == 8 and len(lon_b) == 8:
                lat = struct.unpack(">d", lat_b)[0]
                lon = struct.unpack(">d", lon_b)[0]
                if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0 and (lat != 0.0 or lon != 0.0):
                    return lat, lon, False
        elif nd["name"] == "gps":
            pk = nd["attrs"].get("packed")
            if pk and len(pk) == 19:
                lat_i, lon_i = struct.unpack_from(">ii", pk, 4)
                lat = lat_i / GPS_PACK_SCALE
                lon = lon_i / GPS_PACK_SCALE
                if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0 and (lat != 0.0 or lon != 0.0):
                    return lat, lon, True
    return None, None, False


# ---------------------------------------------------------------------------
# Upstream HTTP / TLS 1.2 helpers (Q20 Python 3.2 + OpenSSL 1.0.2g)
# ---------------------------------------------------------------------------

def _dechunk(body):
    out = bytearray()
    pos = 0
    n = len(body)
    while pos < n:
        nl = body.find(b"\r\n", pos)
        if nl == -1:
            break
        size_s = body[pos:nl].split(b";", 1)[0].strip()
        try:
            sz = int(size_s, 16)
        except Exception:
            break
        if sz == 0:
            break
        pos = nl + 2
        out.extend(body[pos:pos + sz])
        pos += sz + 2
    return bytes(out) if out else body


def _connect_ipv4_first(host, port, timeout=8):
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    v4 = [info for info in infos if info[0] == socket.AF_INET]
    other = [info for info in infos if info[0] != socket.AF_INET]
    last_exc = None
    for af, socktype, proto, _canon, sa in (v4 + other):
        s = None
        try:
            s = socket.socket(af, socktype, proto)
            s.settimeout(timeout)
            s.connect(sa)
            return s
        except Exception as exc:
            last_exc = exc
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass
    if last_exc is not None:
        raise last_exc
    raise socket.error("getaddrinfo returned empty list")


def _safe_request_path(url):
    u = urlsplit(url)
    path = (u.path or "/") + (("?" + u.query) if u.query else "")
    try:
        path.encode("ascii")
        return u, path
    except UnicodeEncodeError:
        return u, quote(path.encode("utf-8"), safe="/:?&=,+%;@$-_.!~*'()")


def https_get_tls12(url, timeout=8, redirects=2, user_agent="BB10MapsRepair/1.0", accept="application/json"):
    u, path = _safe_request_path(url)
    host = u.hostname or ""
    port = u.port or 443
    netloc = u.netloc or host
    proto = getattr(ssl, "PROTOCOL_TLSv1_2", ssl.PROTOCOL_SSLv23)
    ctx = ssl.SSLContext(proto)
    s = _connect_ipv4_first(host, port, timeout=timeout)
    ss = None
    try:
        ss = ctx.wrap_socket(s, server_hostname=host)
        ss.settimeout(timeout)
        req = (
            "GET %s HTTP/1.0\r\n"
            "Host: %s\r\n"
            "User-Agent: %s\r\n"
            "Accept: %s\r\n"
            "Accept-Encoding: identity\r\n"
            "Connection: close\r\n\r\n" % (path, netloc, user_agent, accept)
        ).encode("ascii")
        ss.sendall(req)
        buf = bytearray()
        body_start = -1
        content_len = -1
        while True:
            try:
                c = ss.recv(8192)
            except ssl.SSLError:
                if body_start != -1 and content_len < 0:
                    break
                raise
            if not c:
                break
            buf.extend(c)
            if body_start == -1:
                sep = buf.find(b"\r\n\r\n")
                if sep != -1:
                    body_start = sep + 4
                    for ln in bytes(buf[:sep]).splitlines()[1:]:
                        if ln.lower().startswith(b"content-length:"):
                            try:
                                content_len = int(ln.split(b":", 1)[1].strip())
                            except Exception:
                                content_len = -1
                            break
            if content_len >= 0 and body_start != -1 and (len(buf) - body_start) >= content_len:
                break
    finally:
        if ss is not None:
            try:
                ss.close()
            except Exception:
                pass
        else:
            try:
                s.close()
            except Exception:
                pass
    raw = bytes(buf)
    hdr, _, body = raw.partition(b"\r\n\r\n")
    hdr_lines = hdr.splitlines() if hdr else []
    first = hdr_lines[0] if hdr_lines else b""
    parts = first.split(None, 2)
    code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
    if code in (301, 302, 307, 308) and redirects > 0:
        loc = ""
        for ln in hdr_lines[1:]:
            if ln.lower().startswith(b"location:"):
                loc = ln.split(b":", 1)[1].strip().decode("utf-8", "ignore")
                break
        if loc:
            loc = urljoin(url, loc)
            if loc.startswith("https://"):
                return https_get_tls12(loc, timeout=timeout, redirects=redirects - 1, user_agent=user_agent, accept=accept)
            if loc.startswith("http://"):
                return _http_get_plain(loc, timeout=timeout, redirects=redirects - 1, user_agent=user_agent, accept=accept)
    if code != 200:
        raise RuntimeError("HTTP status %r" % (first,))
    hdr_low = hdr.lower()
    if b"transfer-encoding: chunked" in hdr_low:
        body = _dechunk(body)
    if b"content-encoding: gzip" in hdr_low:
        body = zlib.decompress(body, 16 + zlib.MAX_WBITS)
    return body


def _http_get_plain(url, timeout=8, redirects=2, user_agent="BB10MapsRepair/1.0", accept="application/json"):
    u, path = _safe_request_path(url)
    host = u.hostname or ""
    port = u.port or 80
    netloc = u.netloc or host
    s = _connect_ipv4_first(host, port, timeout=timeout)
    try:
        s.settimeout(timeout)
        req = (
            "GET %s HTTP/1.1\r\n"
            "Host: %s\r\n"
            "User-Agent: %s\r\n"
            "Accept: %s\r\n"
            "Accept-Encoding: identity\r\n"
            "Connection: close\r\n\r\n" % (path, netloc, user_agent, accept)
        ).encode("ascii")
        s.sendall(req)
        chunks = []
        while True:
            c = s.recv(8192)
            if not c:
                break
            chunks.append(c)
    finally:
        try:
            s.close()
        except Exception:
            pass
    raw = b"".join(chunks)
    hdr, _, body = raw.partition(b"\r\n\r\n")
    hdr_lines = hdr.splitlines() if hdr else []
    first = hdr_lines[0] if hdr_lines else b""
    parts = first.split(None, 2)
    code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
    if code in (301, 302, 307, 308) and redirects > 0:
        loc = ""
        for ln in hdr_lines[1:]:
            if ln.lower().startswith(b"location:"):
                loc = ln.split(b":", 1)[1].strip().decode("utf-8", "ignore")
                break
        if loc:
            loc = urljoin(url, loc)
            if loc.startswith("https://"):
                return https_get_tls12(loc, timeout=timeout, redirects=redirects - 1, user_agent=user_agent, accept=accept)
            if loc.startswith("http://"):
                return _http_get_plain(loc, timeout=timeout, redirects=redirects - 1, user_agent=user_agent, accept=accept)
    if code != 200:
        raise RuntimeError("HTTP status %r" % (first,))
    hdr_low = hdr.lower()
    if b"transfer-encoding: chunked" in hdr_low:
        body = _dechunk(body)
    if b"content-encoding: gzip" in hdr_low:
        body = zlib.decompress(body, 16 + zlib.MAX_WBITS)
    return body


def http_get_json(url, timeout=8, retries=2):
    attempts = max(1, int(retries))
    last_exc = None
    for _ in range(attempts):
        try:
            if url.startswith("https://"):
                body = https_get_tls12(url, timeout=timeout)
            else:
                body = _http_get_plain(url, timeout=timeout)
            return json.loads(body.decode("utf-8", "ignore"))
        except Exception as exc:
            last_exc = exc
    raise last_exc


def _has_cjk(text):
    for ch in text or "":
        code = ord(ch)
        if 0x4E00 <= code <= 0x9FFF or 0x3400 <= code <= 0x4DBF:
            return True
    return False


def _format_arcgis_candidate(cand):
    loc = cand.get("location") or {}
    if "x" not in loc or "y" not in loc:
        return None
    wgs_lon, wgs_lat = float(loc["x"]), float(loc["y"])
    if not _valid_wgs84(wgs_lat, wgs_lon):
        return None
    lat, lon = wgs_lat, wgs_lon
    attrs = cand.get("attributes") or {}
    name = attrs.get("PlaceName") or cand.get("address") or attrs.get("Match_addr") or ""
    street = attrs.get("StAddr") or ""
    city = attrs.get("City") or attrs.get("Subregion") or ""
    county = attrs.get("Subregion") or ""
    state = attrs.get("Region") or ""
    postal = attrs.get("Postal") or ""
    country = (attrs.get("Country") or "").upper()[:3]
    country_name = _pack_str("country_cn", "China") if country == "CHN" else (country or "")
    parts = []
    for p in (state, city, county, street):
        if p and p not in parts and p != name:
            parts.append(p)
    freeform = " ".join(parts) if parts else (attrs.get("Match_addr") or name)
    if not name:
        name = freeform or ("%.5f, %.5f" % (lat, lon))
    return {
        "name": name,
        "street": street,
        "sa": "",
        "city": city,
        "county": county,
        "state": state,
        "postal": postal,
        "country": country,
        "country_name": country_name,
        "freeform": freeform,
        "lat": lat,
        "lon": lon,
    }


def _search_bing_cn(query_text, glat, glon, limit=10, mkt="zh-CN"):
    q = (query_text or "").strip()
    if not q:
        return []
    url = (
        "%s?q=%s&mkt=%s&setlang=%s&appid=%s&structuredAddress=true"
        % (BING_CN_PLACES, quote(q.encode("utf-8")), mkt, mkt, BING_APPID)
    )
    if glat is not None and glon is not None:
        url += "&userLocation=%.5f,%.5f,500" % (glat, glon)
        dlat = 0.15
        dlon = 0.18
        url += "&localMapView=%.5f,%.5f,%.5f,%.5f" % (
            glat - dlat, glon - dlon, glat + dlat, glon + dlon
        )
    js = http_get_json(url, timeout=5, retries=1)
    out = []
    seen = set()
    for val in js.get("value") or []:
        if not isinstance(val, dict):
            continue
        geo = val.get("geo")
        if not isinstance(geo, dict):
            continue
        try:
            rlat = float(geo.get("latitude"))
            rlon = float(geo.get("longitude"))
        except Exception:
            continue
        if not _valid_wgs84(rlat, rlon):
            continue
        addr = val.get("address") or {}
        iso_raw = (addr.get("countryIso") or "").upper()
        # cn.bing.com returns GCJ-02 inside the Mars-coordinate region and
        # WGS-84 elsewhere. Publish WGS-84 so pins match the reprojected tiles.
        if in_gcj02_region(rlat, rlon):
            lat, lon = gcj02_to_wgs84(rlat, rlon)
        else:
            lat, lon = rlat, rlon
        name = (val.get("name") or "").strip()
        street = (addr.get("streetAddress") or "").strip()
        locality = (addr.get("addressLocality") or "").strip()
        region = (addr.get("addressRegion") or "").strip()
        text_addr = (addr.get("text") or "").strip()
        country = "CHN" if iso_raw == "CN" else iso_raw[:3]
        country_name = _pack_str("country_cn", "China") if iso_raw == "CN" else (addr.get("countryRegion") or iso_raw)
        city = locality or region
        county = locality if (region and locality and region != locality) else ""
        parts = []
        for p in (region, locality, street):
            if p and p not in parts and p != name:
                parts.append(p)
        freeform = text_addr or (" ".join(parts) if parts else (country_name or name))
        if not name:
            name = freeform or ("%.5f, %.5f" % (lat, lon))
        dedup_key = (
            name.lower(),
            freeform.lower(),
            round(lat, 4),
            round(lon, 4),
        )
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        out.append({
            "name": name,
            "street": street,
            "sa": "",
            "city": city,
            "county": county,
            "state": region,
            "postal": (addr.get("postalCode") or "").strip(),
            "country": country,
            "country_name": country_name,
            "freeform": freeform,
            "lat": lat,
            "lon": lon,
        })
        if len(out) >= int(limit):
            break
    return out


def _search_arcgis(query_text, wlat, wlon, limit=10, arcgis_cat=None):
    fetch_limit = min(int(limit) * 2, 20)
    ag_lang = _pack_meta("arcgis_lang", "EN")
    params = (
        "outFields=City,Region,Country,PlaceName,Match_addr,StAddr,Subregion,Postal"
        "&maxLocations=%d&langCode=%s&f=pjson" % (fetch_limit, ag_lang)
    )
    if arcgis_cat:
        params += "&category=%s" % quote(arcgis_cat.encode("utf-8"))
        if query_text and query_text not in _all_category_values():
            params += "&SingleLine=%s" % quote(query_text.encode("utf-8"))
    else:
        params += "&SingleLine=%s" % quote(query_text.encode("utf-8"))
    if wlat is not None and wlon is not None:
        params += "&location=%.5f,%.5f" % (wlon, wlat)
    url = "%s?%s" % (ARCGIS_FIND, params)
    js = http_get_json(url, timeout=3.5, retries=1)
    out = []
    seen = set()
    for cand in js.get("candidates") or []:
        item = _format_arcgis_candidate(cand)
        if not item:
            continue
        dedup_key = (
            (item["name"] or "").strip().lower(),
            (item["freeform"] or "").strip().lower(),
            round(item["lat"], 4),
            round(item["lon"], 4),
        )
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        out.append(item)
        if len(out) >= int(limit):
            break
    return out


def _search_photon(query_text, wlat, wlon, limit=10):
    fetch_limit = min(int(limit) * 2, 20)
    url = "https://photon.komoot.io/api/?q=%s&limit=%d" % (
        quote(query_text.encode("utf-8")), fetch_limit
    )
    if wlat is not None and wlon is not None:
        url += "&lat=%.5f&lon=%.5f" % (wlat, wlon)
    js = http_get_json(url, timeout=6)
    out = []
    seen = set()
    for feat in js.get("features") or []:
        item = _format_photon_item(feat)
        if not item:
            continue
        dedup_key = (
            (item["name"] or "").strip().lower(),
            (item["freeform"] or "").strip().lower(),
            round(item["lat"], 4),
            round(item["lon"], 4),
        )
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        out.append(item)
        if len(out) >= int(limit):
            break
    return out


def _search_openmeteo(query_text, limit=10):
    q = query_text.strip()
    variants = [q]
    if _has_cjk(q):
        for suf in ("特别行政区", "自治区", "市", "区", "县", "省"):
            if q.endswith(suf) and len(q) > len(suf) + 1:
                variants.append(q[:-len(suf)])
                break
        if not q.endswith("市") and len(q) >= 2:
            variants.append(q + "市")
    om_lang = _pack_meta("open_meteo_lang", "en")
    out = []
    for variant in variants:
        url = (
            "https://geocoding-api.open-meteo.com/v1/search"
            "?name=%s&count=%d&language=%s" % (quote(variant.encode("utf-8")), int(limit), om_lang)
        )
        js = http_get_json(url, timeout=5, retries=1)
        rows = js.get("results") or []
        if not rows:
            continue
        for r in rows:
            rwlat = float(r.get("latitude", 0.0))
            rwlon = float(r.get("longitude", 0.0))
            lat, lon = rwlat, rwlon
            name = r.get("name") or variant
            state = r.get("admin1") or ""
            city = r.get("admin2") or name
            country_name = r.get("country") or ""
            country = (r.get("country_code") or "").upper()[:3]
            freeform = " ".join([p for p in (country_name, state, city) if p])
            out.append({
                "name": name,
                "street": "",
                "sa": "",
                "city": city,
                "county": "",
                "state": state,
                "postal": "",
                "country": country,
                "country_name": country_name,
                "freeform": freeform or name,
                "lat": lat,
                "lon": lon,
            })
        if out:
            break
    return out


def _format_photon_item(feat):
    props = feat.get("properties") or {}
    coords = (feat.get("geometry") or {}).get("coordinates") or []
    if len(coords) < 2:
        return None
    wgs_lon, wgs_lat = float(coords[0]), float(coords[1])
    lat, lon = wgs_lat, wgs_lon
    name = props.get("name") or props.get("street") or props.get("city") or ""
    street = props.get("street") or ""
    housenum = props.get("housenumber") or ""
    city = props.get("city") or props.get("county") or props.get("district") or ""
    county = props.get("district") or props.get("locality") or props.get("county") or ""
    state = props.get("state") or ""
    postal = props.get("postcode") or ""
    country = props.get("countrycode") or ""
    country_name = props.get("country") or ""
    parts = []
    for p in (state, city, county, street, housenum):
        if p and p not in parts and p != name:
            parts.append(p)
    freeform = " ".join(parts) if parts else (country_name or name)
    if not name:
        name = freeform or ("%.5f, %.5f" % (lat, lon))
    return {
        "name": name,
        "street": street,
        "sa": housenum,
        "city": city,
        "county": county,
        "state": state,
        "postal": postal,
        "country": country.upper()[:3],
        "country_name": country_name,
        "freeform": freeform,
        "lat": lat,
        "lon": lon,
    }


def search_places_upstream(query_text, ref_lat=None, ref_lon=None, ref_is_wgs84=False, limit=10, arcgis_cat=None):
    if not query_text and not arcgis_cat:
        return []
    wlat, wlon = None, None
    glat, glon = None, None
    if ref_lat is not None and ref_lon is not None:
        # Map taps and GPS fixes are both WGS-84. Bing China's bias box still
        # wants GCJ-02; ref_is_wgs84 only records which field the client used.
        wlat, wlon = ref_lat, ref_lon
        glat, glon = wgs84_to_gcj02(ref_lat, ref_lon)

    cache_key = (
        (query_text or "").strip().lower(),
        arcgis_cat or "",
        round(wlat, 2) if wlat is not None else None,
        round(wlon, 2) if wlon is not None else None,
        int(limit),
    )
    now = time.time()
    with SEARCH_CACHE_LOCK:
        cached = SEARCH_CACHE.get(cache_key)
        if cached and cached[0] > now:
            items = [dict(x) for x in cached[1]]
            for item in items:
                if wlat is not None and wlon is not None:
                    item["dist"] = haversine_m(wlat, wlon, item["lat"], item["lon"])
                else:
                    item["dist"] = 0.0
            return items

    results = []
    effective_query = (query_text or "").strip() or (arcgis_cat or "")
    has_cjk = _has_cjk(effective_query)
    # 1. China-direct Bing Places (domestic IP, TLS 1.2). Results are converted to WGS-84.
    if effective_query:
        pref_mkt = _pack_meta("bing_mkt", "en-US")
        if has_cjk:
            mkts = ("zh-CN",)
        elif pref_mkt == "en-US":
            mkts = ("en-US", "zh-CN")
        else:
            mkts = (pref_mkt, "en-US")
        for mkt in mkts:
            try:
                results = _search_bing_cn(effective_query, glat, glon, limit=limit, mkt=mkt)
                if results:
                    break
            except Exception as exc:
                log("SEARCH bing(%s) err: %s" % (mkt, exc), to_stderr=True)

    # 2. Fallback: Open-Meteo HTTPS Geocoding (global, IPv4-first, fast for cities/districts)
    if not results and query_text:
        try:
            results = _search_openmeteo(query_text, limit=limit)
        except Exception as exc:
            log("SEARCH openmeteo err: %s" % exc, to_stderr=True)

    # 3. Last-resort fallback: ArcGIS (short 3.5s timeout; DNS-poisoned on mainland China ISPs)
    if not results:
        try:
            results = _search_arcgis(query_text or "", wlat, wlon, limit=limit, arcgis_cat=arcgis_cat)
        except Exception as exc:
            log("SEARCH arcgis err: %s" % exc, to_stderr=True)

    if results:
        with SEARCH_CACHE_LOCK:
            if len(SEARCH_CACHE) >= 128:
                oldest = sorted(SEARCH_CACHE.items(), key=lambda kv: kv[1][0])[:32]
                for k, _ in oldest:
                    try:
                        del SEARCH_CACHE[k]
                    except KeyError:
                        pass
            SEARCH_CACHE[cache_key] = (now + 120.0, [dict(x) for x in results])

    for item in results:
        if wlat is not None and wlon is not None:
            item["dist"] = haversine_m(wlat, wlon, item["lat"], item["lon"])
        else:
            item["dist"] = 0.0
    return results


def _rgc_amap(glat, glon):
    url = "%s?longitude=%.6f&latitude=%.6f" % (AMAP_RGC, glon, glat)
    js = http_get_json(url, timeout=4, retries=1)
    d = js.get("data") if isinstance(js, dict) else None
    if not isinstance(d, dict) or not d.get("country"):
        return None
    state = (d.get("province") or "").strip()
    city = (d.get("city") or state or "").strip()
    county = (d.get("district") or "").strip()
    roads = d.get("road_list") or []
    street = (roads[0].get("name") or "").strip() if (roads and isinstance(roads[0], dict)) else ""
    hn = (d.get("hn") or "").strip()
    country_name = (d.get("country") or _pack_str("country_cn", "China")).strip()
    cc = (d.get("countrycode") or "CN").upper()
    country = "CHN" if cc == "CN" else cc[:3]
    name = (street + hn).strip() if street else (county or city or state)
    parts = []
    for p in (state, city, county, street):
        if p and p not in parts and p != name:
            parts.append(p)
    freeform = " ".join(parts) if parts else ((d.get("desc") or "").replace(",", " ") or name)
    if not name:
        return None
    return {
        "name": name,
        "street": street,
        "sa": hn,
        "city": city,
        "county": county,
        "state": state,
        "postal": "",
        "country": country,
        "country_name": country_name,
        "freeform": freeform,
        "lat": glat,
        "lon": glon,
    }


def _rgc_arcgis(wlat, wlon, glat, glon):
    ag_lang = _pack_meta("arcgis_lang", "EN")
    url = "%s?location=%.6f,%.6f&langCode=%s&f=pjson" % (ARCGIS_RGC, wlon, wlat, ag_lang)
    js = http_get_json(url, timeout=3.5, retries=1)
    addr = js.get("address") or {}
    if not addr:
        return None
    street = addr.get("Address") or addr.get("ShortLabel") or ""
    city = addr.get("City") or addr.get("Subregion") or ""
    county = addr.get("District") or addr.get("Neighborhood") or ""
    state = addr.get("Region") or ""
    postal = addr.get("Postal") or ""
    country = (addr.get("CountryCode") or "").upper()[:3]
    country_name = addr.get("CntryName") or (_pack_str("country_cn", "China") if country == "CHN" else "")
    name = addr.get("PlaceName") or street or county or city or state or addr.get("Match_addr") or ""
    parts = []
    for p in (state, city, county, street):
        if p and p not in parts and p != name:
            parts.append(p)
    freeform = " ".join(parts) if parts else (addr.get("Match_addr") or name)
    if not name:
        return None
    return {
        "name": name,
        "street": street,
        "sa": addr.get("AddNum") or "",
        "city": city,
        "county": county,
        "state": state,
        "postal": postal,
        "country": country,
        "country_name": country_name,
        "freeform": freeform,
        "lat": glat,
        "lon": glon,
    }


def reverse_geocode_upstream(lat, lon, is_wgs84=False):
    # is_wgs84 is retained for callers; the map frame itself is WGS-84.
    wlat, wlon = lat, lon
    glat, glon = wgs84_to_gcj02(lat, lon)

    in_cn = should_try_amap(wlat, wlon)
    if in_cn:
        # 1. China-direct AMap Reverse Geocode (domestic IP, TLS 1.2, exact Chinese address)
        try:
            item = _rgc_amap(glat, glon)
            if item:
                item["lat"] = wlat
                item["lon"] = wlon
                return item
        except Exception as exc:
            log("RGC amap err: %s" % exc, to_stderr=True)

    # 2. BigDataCloud HTTPS reverse geocoder (global, IPv4-first)
    try:
        url = (
            "https://api.bigdatacloud.net/data/reverse-geocode-client"
            "?latitude=%.6f&longitude=%.6f&localityLanguage=zh" % (wlat, wlon)
        )
        js = http_get_json(url, timeout=5, retries=1)
        country_name = js.get("countryName") or ""
        country = (js.get("countryCode") or "").upper()[:3]
        state = js.get("principalSubdivision") or ""
        city = js.get("city") or js.get("locality") or ""
        county = js.get("locality") or ""
        parts = []
        for p in (country_name, state, city, county):
            if p and p not in parts:
                parts.append(p)
        freeform = " ".join(parts) or ("%.5f, %.5f" % (wlat, wlon))
        if city or county or state:
            return {
                "name": county or city or state or freeform,
                "street": "",
                "sa": "",
                "city": city,
                "county": county,
                "state": state,
                "postal": "",
                "country": country,
                "country_name": country_name,
                "freeform": freeform,
                "lat": wlat,
                "lon": wlon,
            }
    except Exception as exc:
        log("RGC bdc err: %s" % exc, to_stderr=True)

    # 3. Last-resort ArcGIS reverse geocode (short 3.5s timeout; DNS-poisoned on mainland China ISPs)
    try:
        item = _rgc_arcgis(wlat, wlon, glat, glon)
        if item:
            item["lat"] = wlat
            item["lon"] = wlon
            return item
    except Exception as exc:
        log("RGC arcgis err: %s" % exc, to_stderr=True)

    label = "%.5f, %.5f" % (wlat, wlon)
    return {
        "name": label,
        "street": "",
        "sa": "",
        "city": "",
        "county": "",
        "state": "",
        "postal": "",
        "country": "",
        "country_name": "",
        "freeform": label,
        "lat": wlat,
        "lon": wlon,
    }


def _osrm_to_nim_cmd(mtype, modifier):
    mt = (mtype or "").lower()
    md = (modifier or "").lower()
    if mt == "depart":
        return "OR."
    if mt == "arrive":
        if "left" in md:
            return "DT.L"
        if "right" in md:
            return "DT.R"
        return "DT.U"
    if "uturn" in md:
        return "UT."
    if mt in ("roundabout", "rotary", "exit roundabout", "roundabout turn"):
        return "RE."
    if mt == "merge":
        return "MR."
    if mt == "off ramp":
        return "EX."
    if mt == "on ramp":
        return "EN.L" if "left" in md else "EN.R"
    if "left" in md:
        return "TR.L"
    if "right" in md:
        return "TR.R"
    return "NC."


def fetch_osrm_route(orig_wgs, dest_wgs, profile="driving"):
    fossgis_router = "routed-car"
    if profile == "foot":
        fossgis_router = "routed-foot"
    elif profile == "bicycle":
        fossgis_router = "routed-bike"
    coords = "%.6f,%.6f;%.6f,%.6f" % (orig_wgs[1], orig_wgs[0], dest_wgs[1], dest_wgs[0])
    urls = (
        "http://routing.openstreetmap.de/%s/route/v1/driving/%s?overview=full&steps=true&geometries=polyline" % (fossgis_router, coords),
        "http://router.project-osrm.org/route/v1/%s/%s?overview=full&steps=true&geometries=polyline" % (profile, coords),
    )
    last_exc = None
    for url in urls:
        try:
            js = http_get_json(url, timeout=6, retries=1)
            routes = js.get("routes") or []
            if routes:
                return routes[0]
            last_exc = RuntimeError("OSRM returned no route: %r" % (js.get("code"),))
        except Exception as exc:
            last_exc = exc
            log("NAV upstream err %s: %s" % (url.split("/", 3)[2], exc))
    raise last_exc or RuntimeError("OSRM routing failed")


# ---------------------------------------------------------------------------
# TPS reply builders
# ---------------------------------------------------------------------------

def _build_address_node(item, include_formatted=False):
    children = []
    if include_formatted:
        line1 = item["street"]
        if item["sa"] and item["sa"] not in line1:
            line1 = (line1 + " " + item["sa"]).strip()
        line2_parts = []
        for p in (item["state"], item["city"], item["county"]):
            if p and p not in line2_parts:
                line2_parts.append(p)
        line2 = " ".join(line2_parts)
        compact_lines = []
        if line1:
            # Map callout joins compactAddress lines without a separator; a trailing space
            # keeps two-line list view clean while separating street and city on map callouts.
            compact_lines.append(("address-line", {"text": (line1 + " ") if line2 else line1}, []))
        if line2:
            compact_lines.append(("address-line", {"text": line2}, []))
        if not compact_lines and item["freeform"]:
            compact_lines.append(("address-line", {"text": item["freeform"]}, []))
        if compact_lines:
            children.append(("compact-address", {}, compact_lines))
            ext_lines = []
            if line1:
                ext_lines.append(("address-line", {"text": line1}, []))
            if line2:
                ext_lines.append(("address-line", {"text": line2}, []))
            if not ext_lines and item["freeform"]:
                ext_lines.append(("address-line", {"text": item["freeform"]}, []))
            if item["country_name"] and item["country_name"] not in line2:
                ext_lines.append(("address-line", {"text": item["country_name"]}, []))
            children.append(("extended-address", {}, ext_lines))
    return (
        "address",
        {
            "airport": "",
            "city": item["city"],
            "country": item["country"],
            "country-name": item["country_name"],
            "county": item["county"],
            "freeform": item["freeform"],
            "postal": item["postal"],
            "sa": item["sa"],
            "state": item["state"],
            "str": item["street"],
            "type": "",
            "xstr": "",
        },
        children,
    )


def _build_location_node(item, tag="location", include_formatted=False):
    pt = ("point", {"lat": f64(item["lat"]), "lon": f64(item["lon"])}, [])
    return (tag, {"name": item["name"]}, [_build_address_node(item, include_formatted=include_formatted), pt])


def build_metadata_source_reply():
    url_templates = []
    # 1. Common Material layers (type="MAT") -> triggers CommonMaterialRequestSuccess
    for idx, (mode, mat_name) in enumerate((("day", "DMAT"), ("night", "NMAT"))):
        url_templates.append((
            "url-args-template",
            {
                "base-draw-order": u32(0),
                "cache-id": u32(50 + idx),
                "download-priority": u32(0),
                "ds-gen-id": "1",
                "label-draw-order": u32(0),
                "lam-index": u32(0xFF),
                "max-zoom": u32(22),
                "min-zoom": u32(0),
                "ref-tile-grid-level": u32(0),
                "template": "/mat/%s" % mode,
                "tile-size": u32(256),
                "tile-store-template": "mat_%s" % mode,
                "type": "MAT",
            },
            [
                (
                    "format",
                    {
                        "name": "NBM",
                        "min-version": u32(0),
                        "max-version": u32(100),
                    },
                    [],
                ),
                (
                    "characteristics",
                    {},
                    [
                        ("pair", {"key": "name", "value": mat_name}, []),
                        ("pair", {"key": "tod-mode", "value": mode}, []),
                    ],
                ),
            ],
        ))

    # 2. Background Raster layers BR2..BR18 -> RasterTileConverter -> NBGM RAST
    # Draw orders 12..28 stay strictly below NBGM overlay 50 & top pin/avatar/route layers.
    for z in range(2, 19):
        min_z = 0 if z == 2 else z
        max_z = 22 if z == 18 else z
        layer_type = "BR%d" % z
        url_templates.append((
            "url-args-template",
            {
                "base-draw-order": u32(10 + z),
                "cache-id": u32(100 + z),
                "download-priority": u32(1),
                "ds-gen-id": "1",
                "label-draw-order": u32(30 + z),
                "lam-index": u32(0xFF),
                "max-zoom": u32(max_z),
                "min-zoom": u32(min_z),
                "ref-tile-grid-level": u32(z),
                "template": "/tile/$z/$x/$y.png",
                "tile-size": u32(256),
                "tile-store-template": "$x_$y_$z",
                "type": layer_type,
            },
            [
                (
                    "format",
                    {
                        "name": "PNG",
                        "min-version": u32(0),
                        "max-version": u32(100),
                    },
                    [],
                ),
                (
                    "characteristics",
                    {},
                    [
                        ("pair", {"key": "name", "value": layer_type}, []),
                    ],
                ),
            ],
        ))

    content_source = (
        "content-source",
        {
            "country": "",
            "gen": "1",
            "projection": "mercator",
        },
        [("url", {"value": "http://127.0.0.1:%d" % PORT}, [])] + url_templates,
    )
    return (
        "reply",
        {},
        [
            (
                "metadata-source-reply",
                {"ts": u64(int(time.time()))},
                [content_source],
            ),
        ],
    )


def build_auth_reply():
    enddate = u32(2140000000)
    features = [
        ("feature", {"enddate": enddate, "name": "NAV", "region": "USA", "type": "ASAPP"}, []),
        ("feature", {"enddate": enddate, "name": "MAP", "region": "USA", "type": "ASAPP"}, []),
        ("feature", {"enddate": enddate, "name": "SEARCH", "region": "USA", "type": "ASAPP"}, []),
        ("feature", {"enddate": enddate, "name": "TRAFFIC", "region": "USA", "type": "ASAPP"}, []),
    ]
    return ("reply", {}, [("auth-reply", {"status-code": u32(0)}, features)])


def build_fileset_download_reply():
    return ("reply", {}, [("fileset-download-reply", {}, [])])


def handle_search_query(inner, is_proxpoi=False, include_formatted=False):
    pairs = {}
    want_suggest = False
    saw_want_suggest_node = False
    result_style_key = ""
    for nd in _walk_nodes(inner):
        if nd["name"] == "pair":
            k = _attr_str(nd, "key")
            v = _attr_str(nd, "value")
            if k:
                pairs[k] = v
        elif nd["name"] == "result-style":
            result_style_key = _attr_str(nd, "key")
        elif nd["name"] in ("want-suggest-three-lines", "want-suggest-distance", "want-suggest-location"):
            saw_want_suggest_node = True
    scheme = _attr_str(inner, "scheme")
    if result_style_key:
        want_suggest = ("suggest" in result_style_key.lower())
    elif (
        "suggest" in scheme.lower()
        or "suggest" in pairs.get("result-style", "").lower()
        or saw_want_suggest_node
    ):
        want_suggest = True

    q = (
        pairs.get("name")
        or pairs.get("q")
        or pairs.get("query")
        or pairs.get("text")
        or pairs.get("freeform")
        or _attr_str(inner, "name")
    )
    if not q:
        addr_parts = []
        for nd in _walk_nodes(inner):
            if nd["name"] == "address":
                for k in ("freeform", "str", "sa", "city", "county", "state", "postal", "country"):
                    v = _attr_str(nd, k)
                    if v and v not in addr_parts:
                        addr_parts.append(v)
        q = " ".join(addr_parts).strip()
    arcgis_cat = None
    if not q:
        cat = pairs.get("category") or _attr_str(inner, "category")
        if cat:
            cat_up = cat.upper()
            q = _category_keyword(cat)
            arcgis_cat = ARCGIS_CATEGORIES.get(cat_up, ARCGIS_CATEGORIES.get(cat))

    ref_lat, ref_lon, ref_is_wgs84 = _extract_point_with_source(inner)
    log("SEARCH q=%r cat=%r suggest=%s prox=%s ref=(%r,%r,wgs=%s) pairs=%r" % (
        q, arcgis_cat, want_suggest, is_proxpoi, ref_lat, ref_lon, ref_is_wgs84, pairs
    ))

    # Direct placeBySuggestion shortcut when user tapped one of our suggestions
    if not want_suggest and pairs.get("octo_lat") and pairs.get("octo_lon"):
        try:
            slat = float(pairs["octo_lat"])
            slon = float(pairs["octo_lon"])
            dist = 0.0
            if ref_lat is not None and ref_lon is not None:
                dist = haversine_m(ref_lat, ref_lon, slat, slon)
            items = [{
                "name": pairs.get("name") or q or _pack_str("location", "Location"),
                "street": pairs.get("octo_street") or "",
                "sa": "",
                "city": pairs.get("octo_city") or "",
                "county": "",
                "state": pairs.get("octo_state") or "",
                "postal": "",
                "country": pairs.get("octo_cc") or "",
                "country_name": "",
                "freeform": pairs.get("octo_addr") or pairs.get("name") or "",
                "lat": slat,
                "lon": slon,
                "dist": dist,
            }]
        except Exception:
            items = search_places_upstream(q, ref_lat, ref_lon, ref_is_wgs84, limit=10, arcgis_cat=arcgis_cat)
    else:
        items = search_places_upstream(q, ref_lat, ref_lon, ref_is_wgs84, limit=10, arcgis_cat=arcgis_cat)

    children = [("iter-result", {"state": b""}, [("exhausted", {}, [])])]
    if want_suggest and not is_proxpoi:
        for item in items:
            sfilter = (
                "search-filter",
                {},
                [
                    ("result-style", {"key": "single-search"}, []),
                    ("pair", {"key": "name", "value": item["name"]}, []),
                    ("pair", {"key": "octo_lat", "value": "%.6f" % item["lat"]}, []),
                    ("pair", {"key": "octo_lon", "value": "%.6f" % item["lon"]}, []),
                    ("pair", {"key": "octo_street", "value": ((item["street"] + " " + item["sa"]).strip())}, []),
                    ("pair", {"key": "octo_addr", "value": item["freeform"]}, []),
                    ("pair", {"key": "octo_city", "value": item["city"]}, []),
                    ("pair", {"key": "octo_state", "value": item["state"]}, []),
                    ("pair", {"key": "octo_cc", "value": item["country"]}, []),
                ],
            )
            loc = _build_location_node(item, include_formatted=include_formatted)
            children.append((
                "suggest-match",
                {
                    "distance": f32(item["dist"]),
                    "line1": item["name"],
                    "line2": item["freeform"],
                    "match-type": "poi",
                },
                [sfilter, loc],
            ))
    else:
        for item in items:
            loc = _build_location_node(item, include_formatted=include_formatted)
            place = ("place", {"name": item["name"]}, [loc])
            children.append((
                "proxmatch",
                {
                    "accuracy": u32(100),
                    "distance": f32(item["dist"]),
                },
                [place],
            ))

    reply_name = "proxpoi-reply" if is_proxpoi else "search-reply"
    log("SEARCH TX %s count=%d" % (reply_name, len(items)))
    return ("reply", {}, [(reply_name, {}, children)])


def handle_geocode_query(inner):
    parts = []
    for nd in _walk_nodes(inner):
        if nd["name"] == "address":
            for k in ("freeform", "str", "sa", "city", "county", "state", "postal", "country"):
                v = _attr_str(nd, k)
                if v and v not in parts:
                    parts.append(v)
    q = " ".join(parts).strip()
    log("GEOCODE q=%r" % (q,))
    items = search_places_upstream(q, limit=5)
    children = [
        ("sliceres", {"start": u32(0), "end": u32(len(items)), "total": u32(len(items))}, [])
    ]
    for item in items:
        children.append(("locmatch", {"accuracy": u32(100)}, [_build_location_node(item)]))
    log("GEOCODE TX count=%d" % len(items))
    return ("reply", {}, [("geocode-reply", {}, children)])


def handle_reverse_geocode_query(inner):
    lat, lon, is_wgs84 = _extract_point_with_source(inner)
    if lat is None or lon is None:
        # Historical Tiananmen sample was a GCJ-02 pair. Publish its WGS-84 point.
        lat, lon = gcj02_to_wgs84(39.9087, 116.3975)
        is_wgs84 = False
    log("RGC lat=%.6f lon=%.6f wgs=%s" % (lat, lon, is_wgs84))
    item = reverse_geocode_upstream(lat, lon, is_wgs84=is_wgs84)
    log("RGC TX name=%r freeform=%r" % (item["name"], item["freeform"]))
    return ("reply", {}, [("reverse-geocode-reply", {}, [_build_location_node(item)])])


def _extract_address_text(nd):
    if not nd:
        return ""
    parts = []
    for sub in _walk_nodes(nd):
        if sub["name"] == "address":
            for k in ("freeform", "str", "sa", "city", "county", "state", "postal", "country"):
                v = _attr_str(sub, k)
                if v and v not in parts:
                    parts.append(v)
    return " ".join(parts).strip() or _attr_str(nd, "str")


def handle_nav_query(inner):
    orig_nd = None
    dest_nd = None
    vehicle = "car"
    optimize = "fastest"
    for nd in _walk_nodes(inner):
        if nd["name"] == "origin":
            orig_nd = nd
        elif nd["name"] == "destination":
            dest_nd = nd
        elif nd["name"] == "route-style":
            v = _attr_str(nd, "vehicle-type").lower()
            if v:
                vehicle = v
            o = _attr_str(nd, "optimize").lower()
            if o:
                optimize = o

    olat, olon, owgs = _extract_point_with_source(orig_nd) if orig_nd else (None, None, False)
    dlat, dlon, dwgs = _extract_point_with_source(dest_nd) if dest_nd else (None, None, False)
    if olat is None and orig_nd is not None:
        oq = _extract_address_text(orig_nd)
        if oq:
            hits = search_places_upstream(oq, limit=1)
            if hits:
                olat, olon, owgs = hits[0]["lat"], hits[0]["lon"], False
    if dlat is None and dest_nd is not None:
        dq = _extract_address_text(dest_nd)
        if dq:
            hits = search_places_upstream(dq, olat, olon, owgs, limit=1)
            if hits:
                dlat, dlon, dwgs = hits[0]["lat"], hits[0]["lon"], False
    if olat is None or dlat is None:
        raise RuntimeError("missing origin or destination coordinates")

    # Tiles, GPS, map taps and geocoder hits are all WGS-84. OSRM uses the
    # same frame, so the polyline is drawn without a GCJ-02 shift.
    orig_wgs = (olat, olon)
    dest_wgs = (dlat, dlon)

    profile = "driving"
    if "pedestrian" in vehicle or "walk" in vehicle:
        profile = "foot"
    elif "bicycle" in vehicle or "bike" in vehicle:
        profile = "bicycle"

    log("NAV profile=%s orig=(%.5f,%.5f) dest=(%.5f,%.5f)" % (
        profile, orig_wgs[0], orig_wgs[1], dest_wgs[0], dest_wgs[1]
    ))
    route = fetch_osrm_route(orig_wgs, dest_wgs, profile=profile)
    legs = route.get("legs") or []
    steps = legs[0].get("steps") if legs else []

    maneuvers = []
    all_pts = []
    prev_road = ""
    first_major_road = ""
    for s_idx, step in enumerate(steps):
        man = step.get("maneuver") or {}
        loc = man.get("location") or []
        if len(loc) >= 2:
            mlat, mlon = float(loc[1]), float(loc[0])
        else:
            mlat, mlon = orig_wgs if s_idx == 0 else dest_wgs

        raw_pts = decode_google_polyline(step.get("geometry") or "")
        step_pts = list(raw_pts)
        if not step_pts:
            step_pts = [(mlat, mlon)]
        if len(step_pts) == 1:
            step_pts.append(step_pts[0])
        all_pts.extend(step_pts)

        dist = float(step.get("distance") or 0.0)
        dur = float(step.get("duration") or 0.0)
        speed = (dist / dur) if dur > 0.1 else (1.4 if profile == "foot" else 10.0)
        if speed < 0.5:
            speed = 1.0
        heading = float(man.get("bearing_after") or 0.0)
        if heading == 0.0 and len(step_pts) >= 2 and step_pts[0] != step_pts[1]:
            heading = initial_bearing(step_pts[0][0], step_pts[0][1], step_pts[1][0], step_pts[1][1])

        road_name = step.get("name") or step.get("ref") or ""
        if road_name and not first_major_road:
            first_major_road = road_name
        cmd = _osrm_to_nim_cmd(man.get("type"), man.get("modifier"))
        m_children = [
            ("point", {"lat": f64(mlat), "lon": f64(mlon)}, []),
            ("current-roadinfo", {"primary": prev_road or road_name}, []),
            ("turn-roadinfo", {"primary": road_name}, []),
        ]
        prev_road = road_name or prev_road
        maneuvers.append((
            "nav-maneuver",
            {
                "command": cmd,
                "current-heading": f32(heading),
                "distance": f32(dist),
                "max-instruction-distance": f32(1000.0),
                "polyline": encode_nim_polyline(step_pts),
                "speed": f32(speed),
            },
            m_children,
        ))

    if not all_pts:
        all_pts = [orig_wgs, dest_wgs]
    min_lat = min(p[0] for p in all_pts)
    max_lat = max(p[0] for p in all_pts)
    min_lon = min(p[1] for p in all_pts)
    max_lon = max(p[1] for p in all_pts)
    mid_pt = all_pts[len(all_pts) // 2]

    orig_item = {
        "name": (_attr_str(orig_nd, "str") if orig_nd else "") or _pack_str("origin", "Origin"),
        "street": "", "sa": "", "city": "", "county": "", "state": "",
        "postal": "", "country": "", "country_name": "", "freeform": "",
        "lat": orig_wgs[0], "lon": orig_wgs[1],
    }
    dest_item = {
        "name": (_attr_str(dest_nd, "str") if dest_nd else "") or _pack_str("destination", "Destination"),
        "street": "", "sa": "", "city": "", "county": "", "state": "",
        "postal": "", "country": "", "country_name": "", "freeform": "",
        "lat": dest_wgs[0], "lon": dest_wgs[1],
    }

    route_extents = (
        "route-extents",
        {},
        [
            (
                "box",
                {},
                [
                    ("point", {"lat": f64(max_lat), "lon": f64(min_lon)}, []),
                    ("point", {"lat": f64(min_lat), "lon": f64(max_lon)}, []),
                ],
            )
        ],
    )
    label_pt_node = (
        "label-point",
        {},
        [("point", {"lat": f64(mid_pt[0]), "lon": f64(mid_pt[1])}, [])],
    )
    cur_label_pt_node = (
        "current-route-label-point",
        {},
        [("point", {"lat": f64(mid_pt[0]), "lon": f64(mid_pt[1])}, [])],
    )
    major_road_node = (
        "first-major-road",
        {},
        [("roadinfo", {"primary": first_major_road or _pack_str("route", "Route")}, [])],
    )
    route_style_node = (
        "route-style",
        {"optimize": optimize, "vehicle-type": vehicle},
        [],
    )
    sliceres = (
        "sliceres",
        {"start": u32(0), "end": u32(len(maneuvers)), "total": u32(len(maneuvers))},
        [],
    )
    nav_route = (
        "nav-route",
        {"route-id": b"bb10-osrm-1"},
        [
            route_extents,
            label_pt_node,
            major_road_node,
            route_style_node,
            sliceres,
        ] + maneuvers,
    )

    reply_children = [
        _build_location_node(orig_item, tag="origin-location"),
        _build_location_node(dest_item, tag="destination-location"),
        route_extents,
        cur_label_pt_node,
        nav_route,
    ]

    log("NAV TX steps=%d dist=%.0fm dur=%.0fs road=%r" % (
        len(maneuvers),
        float(route.get("distance") or 0.0),
        float(route.get("duration") or 0.0),
        first_major_road,
    ))
    return ("reply", {}, [("nav-reply", {}, reply_children)])


def handle_tps_request(body):
    off = 0
    replies = bytearray()
    cur_templates = TEMPLATES
    cur_lookup = TMPL_LOOKUP
    identified = False
    while off < len(body):
        hdr = body[off]
        tlen = (hdr & 0x3F) + 1
        target = body[off + 1:off + 1 + tlen].decode("ascii")
        plen = struct.unpack_from(">I", body, off + 1 + tlen)[0]
        payload = body[off + 1 + tlen + 4:off + 1 + tlen + 4 + plen]
        off += 1 + tlen + 4 + plen

        if target == "iden!":
            tid_key = payload[:20]
            pair = TPSLIBS.get(tid_key)
            if pair is not None:
                cur_templates, cur_lookup = pair
                identified = True
            lib_tag = (
                "lss" if tid_key == LSS_TPSLIB_ID
                else ("re3d" if tid_key == RE3D_TPSLIB_ID
                else ("maps" if tid_key == TPSLIB_ID else "unknown"))
            )
            try:
                tree = decode_tps(payload[20:], obsecure=True, templates=cur_templates)
                log("TPS RX iden! lib=%s lang=%r" % (lib_tag, tree["attrs"].get("language")))
            except Exception as exc:
                log("TPS RX iden! lib=%s decode err: %s" % (lib_tag, exc), to_stderr=True)
            resp = ("iden-receipt", {"client-guid": b"bb10-local-guid-01"}, [])
            replies.extend(make_frame("iden!", 0, resp, templates=cur_templates, lookup=cur_lookup))
            continue

        flags = payload[0]
        qid = payload[1]
        try:
            # A search POST can arrive without an iden! frame. Its template
            # numbers then belong to either Maps or LocalSearchService.
            if not identified and target in ("search", "proxpoi") and LSS_TPSLIB_ID in TPSLIBS:
                for templates, lookup in ((TEMPLATES, TMPL_LOOKUP), TPSLIBS[LSS_TPSLIB_ID]):
                    try:
                        tree = decode_tps(payload[2:], templates=templates, exact=True)
                    except (ValueError, IndexError, KeyError):
                        continue
                    if (tree["name"] == "query" and len(tree["children"]) == 1 and
                            tree["children"][0]["name"] == target + "-query"):
                        cur_templates, cur_lookup = templates, lookup
                        break
                else:
                    raise ValueError("unrecognized search query template")
            else:
                tree = decode_tps(payload[2:], obsecure=True, templates=cur_templates)
        except Exception as exc:
            log("TPS RX %s qid=%d decode err: %s raw=%s" % (
                target, qid, exc, payload[:40]
            ), to_stderr=True)
            continue

        inner = tree["children"][0] if tree["children"] else tree
        iname = inner["name"]
        log("TPS RX target=%s qid=%d flags=%d query=%s" % (target, qid, flags, iname))
        if iname != "analytics-events-query":
            log("TPS TREE:\n" + fmt_tree(tree))

        try:
            if iname == "analytics-events-query":
                resp = ("reply", {}, [("analytics-events-reply", {}, [])])
            elif iname == "metadata-source-query":
                resp = build_metadata_source_reply()
                log("TPS TX metadata-source-reply (MAT + BR2..BR18 -> 127.0.0.1:%d)" % PORT)
            elif iname == "auth-query":
                resp = build_auth_reply()
                log("TPS TX auth-reply (status=0)")
            elif iname == "fileset-download-query":
                resp = build_fileset_download_reply()
                log("TPS TX fileset-download-reply (empty)")
            elif iname == "search-query":
                has_fmt = ("compact-address", ()) in cur_lookup
                resp = handle_search_query(inner, is_proxpoi=False, include_formatted=has_fmt)
            elif iname == "proxpoi-query":
                has_fmt = ("compact-address", ()) in cur_lookup
                resp = handle_search_query(inner, is_proxpoi=True, include_formatted=has_fmt)
            elif iname == "geocode-query":
                resp = handle_geocode_query(inner)
            elif iname == "reverse-geocode-query":
                resp = handle_reverse_geocode_query(inner)
            elif iname == "nav-query":
                resp = handle_nav_query(inner)
            else:
                resp = ("error", {"code": "1", "description": "unhandled:" + iname}, [])
                log("TPS TX unhandled error for %s" % iname)
        except Exception as exc:
            log("TPS HANDLER ERR %s: %s" % (iname, exc), to_stderr=True)
            resp = ("error", {"code": "1", "description": str(exc)[:80]}, [])

        try:
            replies.extend(make_frame(target, qid, resp, templates=cur_templates, lookup=cur_lookup))
        except Exception as exc:
            log("TPS ENCODE ERR %s: %s" % (iname, exc), to_stderr=True)
            err_resp = ("error", {"code": "1", "description": str(exc)[:80]}, [])
            try:
                replies.extend(make_frame(target, qid, err_resp, templates=cur_templates, lookup=cur_lookup))
            except Exception:
                pass

    return bytes(replies)


# ---------------------------------------------------------------------------
# Map tile fetcher.
# BB10 requests standard Web Mercator (WGS-84) tiles and draws the GPS dot in
# that same grid. AMap's raster is GCJ-02, which is 300-600 m away in China,
# so those tiles are resampled onto the requested WGS-84 cell. Bing is already
# WGS-84 and is used outside the GCJ region, or when AMap has no coverage.
# ---------------------------------------------------------------------------

def _prune_cache():
    try:
        names = [n for n in os.listdir(CACHE_DIR) if n.endswith(".png")]
        if len(names) <= MAX_CACHE_FILES:
            return
        entries = []
        for fn in names:
            fp = CACHE_DIR + "/" + fn
            try:
                # Legacy "<z>_<x>_<y>.png" files are unaligned GCJ tiles. Drop them first.
                rank = 0 if (fn[:1].isdigit() and fn.count("_") == 2) else 1
                entries.append((rank, os.path.getmtime(fp), fp))
            except Exception:
                pass
        entries.sort()
        drop = len(entries) - (MAX_CACHE_FILES * 3 // 4)
        for _rank, _mtime, fp in entries[:drop]:
            try:
                os.remove(fp)
            except Exception:
                pass
    except Exception:
        pass


def _fetch_url_bytes(url, timeout=10):
    if url.startswith("https://"):
        return https_get_tls12(url, timeout=timeout, user_agent="Mozilla/5.0", accept="*/*")
    if not getproxies():
        return _http_get_plain(url, timeout=timeout, user_agent="Mozilla/5.0", accept="*/*")
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    resp = urlopen(req, timeout=timeout)
    try:
        return resp.read()
    finally:
        resp.close()


def _png_chunk(tag, payload):
    crc = zlib.crc32(tag)
    crc = zlib.crc32(payload, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def _paeth(a, b, c):
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _png_unfilter(raw, height, stride, bpp):
    if len(raw) < height * (stride + 1):
        return None
    out = bytearray(height * stride)
    prev = bytearray(stride)
    i = 0
    for y in range(height):
        filt = raw[i]
        i += 1
        row = bytearray(raw[i:i + stride])
        i += stride
        if filt == 1:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + left) & 255
        elif filt == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 255
        elif filt == 3:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + ((left + prev[x]) // 2)) & 255
        elif filt == 4:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                up = prev[x]
                ul = prev[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + _paeth(left, up, ul)) & 255
        elif filt != 0:
            return None
        out[y * stride:(y + 1) * stride] = row
        prev = row
    return out


def _unpack_png_bits(packed, width, height, bit_depth, stride):
    """Expand MSB-first packed samples into one byte per pixel."""
    out = bytearray(width * height)
    mask = (1 << bit_depth) - 1
    for y in range(height):
        row = packed[y * stride:(y + 1) * stride]
        x = 0
        base = y * width
        for byte in row:
            shift = 8 - bit_depth
            while shift >= 0 and x < width:
                out[base + x] = (byte >> shift) & mask
                x += 1
                shift -= bit_depth
            if x >= width:
                break
    return out


def _png_to_rgb(data):
    """Decode a 256x256 PNG into tightly packed RGB. Returns None if unsupported."""
    if not data or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    n = len(data)
    width = height = bit_depth = color_type = interlace = None
    idat = bytearray()
    plte = None
    trns = None
    while pos + 12 <= n:
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        if pos + 12 + ln > n:
            return None
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if tag == b"IHDR":
            if len(chunk) < 13:
                return None
            ihdr = struct.unpack(">IIBBBBB", chunk)
            width, height, bit_depth, color_type, interlace = ihdr[0], ihdr[1], ihdr[2], ihdr[3], ihdr[6]
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"PLTE":
            plte = chunk
        elif tag == b"tRNS":
            trns = chunk
        elif tag == b"IEND":
            break
    if width != 256 or height != 256 or interlace:
        return None
    if color_type not in (0, 2, 3, 4, 6) or bit_depth not in (1, 2, 4, 8):
        return None
    if bit_depth != 8 and color_type not in (0, 3):
        return None
    if color_type == 3 and not plte:
        return None
    samples = 1
    if color_type == 2:
        samples = 3
    elif color_type == 4:
        samples = 2
    elif color_type == 6:
        samples = 4
    # PNG filters see one byte per pixel at 8 bits, and one byte at a time below that.
    bpp = 1 if bit_depth < 8 else samples
    stride = (256 * samples * bit_depth + 7) // 8
    try:
        raw = zlib.decompress(bytes(idat))
    except Exception:
        return None
    rows = _png_unfilter(raw, 256, stride, bpp)
    if rows is None:
        return None
    if bit_depth < 8:
        rows = _unpack_png_bits(rows, 256, 256, bit_depth, stride)
    if color_type == 2:
        return rows
    rgb = bytearray(256 * 256 * 3)
    if color_type == 6:
        i = 0
        o = 0
        while i < len(rows):
            a = rows[i + 3]
            inv = 255 - a
            rgb[o] = (rows[i] * a + 255 * inv) // 255
            rgb[o + 1] = (rows[i + 1] * a + 255 * inv) // 255
            rgb[o + 2] = (rows[i + 2] * a + 255 * inv) // 255
            i += 4
            o += 3
        return rgb
    if color_type == 0:
        full = (1 << bit_depth) - 1
        for i, v in enumerate(rows):
            if bit_depth < 8 and full:
                v = v * 255 // full
            o = i * 3
            rgb[o] = v
            rgb[o + 1] = v
            rgb[o + 2] = v
        return rgb
    if color_type == 4:
        i = 0
        o = 0
        while i < len(rows):
            a = rows[i + 1]
            inv = 255 - a
            c = (rows[i] * a + 255 * inv) // 255
            rgb[o] = c
            rgb[o + 1] = c
            rgb[o + 2] = c
            i += 2
            o += 3
        return rgb
    plen = len(plte) // 3
    for i, idx in enumerate(rows):
        if idx >= plen:
            idx = 0
        p = idx * 3
        r = plte[p]
        g = plte[p + 1]
        b = plte[p + 2]
        if trns is not None and idx < len(trns):
            a = trns[idx]
            inv = 255 - a
            r = (r * a + 255 * inv) // 255
            g = (g * a + 255 * inv) // 255
            b = (b * a + 255 * inv) // 255
        o = i * 3
        rgb[o] = r
        rgb[o + 1] = g
        rgb[o + 2] = b
    return rgb


def _rgb_to_png(rgb, width, height):
    stride = width * 3
    parts = []
    for y in range(height):
        parts.append(b"\x00")
        parts.append(bytes(rgb[y * stride:(y + 1) * stride]))
    comp = zlib.compress(b"".join(parts), 6)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", comp)
        + _png_chunk(b"IEND", b"")
    )


def _latlon_to_global_pixel(lat, lon, z):
    n = float(256 << z)
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(lat * _PI / 180.0)
    if s > 0.9999:
        s = 0.9999
    elif s < -0.9999:
        s = -0.9999
    y = (0.5 - math.log((1.0 + s) / (1.0 - s)) / (4.0 * _PI)) * n
    return x, y


def _global_pixel_to_latlon(px, py, z):
    n = float(256 << z)
    lon = px / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(_PI * (1.0 - 2.0 * py / n)))
    return math.degrees(lat_rad), lon


def _gcj_pixel_delta(z, px, py):
    """Pixels to add to a WGS-84 global pixel to reach the same place on a GCJ-02 tile."""
    lat, lon = _global_pixel_to_latlon(px, py, z)
    glat, glon = wgs84_to_gcj02(lat, lon)
    gx, gy = _latlon_to_global_pixel(glat, glon, z)
    return gx - px, gy - py


def _tile_max_gcj_shift(z, x, y):
    origin_x = x * 256
    origin_y = y * 256
    worst = 0.0
    for px, py in ((0.5, 0.5), (255.5, 0.5), (0.5, 255.5), (255.5, 255.5), (128.0, 128.0)):
        dx, dy = _gcj_pixel_delta(z, origin_x + px, origin_y + py)
        adx = abs(dx)
        ady = abs(dy)
        if adx > worst:
            worst = adx
        if ady > worst:
            worst = ady
    return worst


def _coverage_source_tile(z, x, y):
    dx, dy = _gcj_pixel_delta(z, x * 256 + 128.0, y * 256 + 128.0)
    sx = int(math.floor(x * 256 + 128.0 + dx))
    sy = int(math.floor(y * 256 + 128.0 + dy))
    n = 1 << z
    ty = sy // 256
    if ty < 0 or ty >= n:
        return None
    return (sx // 256) % n, ty


def _drop_legacy_tile_cache():
    """Remove pre-reprojection tiles. Their bytes are GCJ imagery in a WGS slot."""
    global _LEGACY_TILE_CACHE_SWEPT
    if _LEGACY_TILE_CACHE_SWEPT:
        return
    _LEGACY_TILE_CACHE_SWEPT = True
    try:
        names = os.listdir(CACHE_DIR)
    except Exception:
        return
    for fn in names:
        if fn.endswith(".png") and fn[:1].isdigit() and fn.count("_") == 2:
            try:
                os.remove(CACHE_DIR + "/" + fn)
            except Exception:
                pass


def _cache_png_read(path):
    if not os.path.isfile(path):
        return None
    try:
        f = open(path, "rb")
        try:
            data = f.read()
        finally:
            f.close()
    except Exception:
        return None
    if len(data) >= 8 and data[:4] == b"\x89PNG":
        return data
    return None


def _cache_png_write(path, data):
    global CACHE_WRITES
    with CACHE_LOCK:
        try:
            if not os.path.isdir(CACHE_DIR):
                os.makedirs(CACHE_DIR)
            tmp_path = "%s.tmp.%d" % (path, threading.current_thread().ident or 0)
            f = open(tmp_path, "wb")
            try:
                f.write(data)
            finally:
                f.close()
            os.rename(tmp_path, path)
            CACHE_WRITES += 1
            if CACHE_WRITES % 100 == 0:
                _prune_cache()
        except Exception:
            pass


def _amap_tile_url(z, x, y):
    shard = ((x + y) % 4) + 1
    return (
        "http://webrd0%d.is.autonavi.com/appmaptile"
        "?lang=zh_cn&size=1&scale=1&style=8&x=%d&y=%d&z=%d"
    ) % (shard, x, y, z)


def _fetch_amap_png(z, x, y):
    n = 1 << z
    x = x % n
    if y < 0 or y >= n:
        return None
    path = "%s/src_%d_%d_%d.png" % (CACHE_DIR, z, x, y)
    cached = _cache_png_read(path)
    if cached:
        return cached
    data = _fetch_url_bytes(_amap_tile_url(z, x, y), timeout=10)
    if not data or data[:4] != b"\x89PNG":
        return None
    _cache_png_write(path, data)
    return data


def _amap_rgb(z, x, y):
    n = 1 << z
    x = x % n
    if y < 0 or y >= n:
        return None
    key = (z, x, y)
    with AMAP_RGB_LOCK:
        rgb = AMAP_RGB_CACHE.get(key)
        if rgb is not None:
            return rgb
    png = _fetch_amap_png(z, x, y)
    if not png:
        return None
    rgb = _png_to_rgb(png)
    if rgb is None:
        return None
    with AMAP_RGB_LOCK:
        AMAP_RGB_CACHE[key] = rgb
        AMAP_RGB_ORDER.append(key)
        while len(AMAP_RGB_ORDER) > AMAP_RGB_MAX:
            old = AMAP_RGB_ORDER.pop(0)
            try:
                del AMAP_RGB_CACHE[old]
            except KeyError:
                pass
    return rgb


def _amap_rgb_many(keys):
    pending = []
    seen = {}
    for key in keys:
        if key not in seen:
            seen[key] = True
            pending.append(key)
    out = {}
    if not pending:
        return out
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not pending:
                    return
                key = pending.pop()
            rgb = None
            try:
                rgb = _amap_rgb(key[0], key[1], key[2])
            except Exception:
                rgb = None
            with lock:
                out[key] = rgb

    workers = []
    count = len(pending) if len(pending) < 4 else 4
    for _i in range(count):
        t = threading.Thread(target=work)
        t.daemon = True
        t.start()
        workers.append(t)
    for t in workers:
        t.join()
    return out


def _blit_span(out, di, images, z, ix, iy, count):
    ntiles = 1 << z
    limit = ntiles * 256
    while count > 0:
        if iy < 0 or iy >= limit:
            return
        tx = (ix // 256) % ntiles
        ty = iy // 256
        px = ix % 256
        py = iy - ty * 256
        src = images.get((tx, ty))
        room = 256 - px
        ncopy = count if count < room else room
        if src is not None and 0 <= py < 256:
            si = (py * 256 + px) * 3
            out[di:di + ncopy * 3] = src[si:si + ncopy * 3]
        di += ncopy * 3
        ix += ncopy
        count -= ncopy


def _resample_amap_to_wgs(z, x, y):
    """Build the WGS-84 tile by sampling GCJ-02 AMap pixels on a 16px grid."""
    origin_x = x * 256
    origin_y = y * 256
    shifts = {}
    needed = {}
    n = 1 << z
    for by in range(0, 256, _WARP_BLOCK):
        for bx in range(0, 256, _WARP_BLOCK):
            dx, dy = _gcj_pixel_delta(
                z,
                origin_x + bx + (_WARP_BLOCK * 0.5),
                origin_y + by + (_WARP_BLOCK * 0.5),
            )
            shifts[(bx, by)] = (dx, dy)
            bw = _WARP_BLOCK if bx + _WARP_BLOCK <= 256 else 256 - bx
            bh = _WARP_BLOCK if by + _WARP_BLOCK <= 256 else 256 - by
            ix0 = int(math.floor(origin_x + bx + 0.5 + dx))
            ix1 = int(math.floor(origin_x + bx + bw - 1 + 0.5 + dx))
            iy0 = int(math.floor(origin_y + by + 0.5 + dy))
            iy1 = int(math.floor(origin_y + by + bh - 1 + 0.5 + dy))
            for ty in range(iy0 // 256, iy1 // 256 + 1):
                if ty < 0 or ty >= n:
                    continue
                for tx in range(ix0 // 256, ix1 // 256 + 1):
                    needed[(tx % n, ty)] = True
    if not needed or len(needed) > 48:
        return None
    keys = [(z, tx, ty) for tx, ty in needed]
    loaded = _amap_rgb_many(keys)
    images = {}
    for tx, ty in needed:
        rgb = loaded.get((z, tx, ty))
        if rgb is None:
            return None
        images[(tx, ty)] = rgb
    out = bytearray(256 * 256 * 3)
    for by in range(0, 256, _WARP_BLOCK):
        for bx in range(0, 256, _WARP_BLOCK):
            dx, dy = shifts[(bx, by)]
            bw = _WARP_BLOCK if bx + _WARP_BLOCK <= 256 else 256 - bx
            bh = _WARP_BLOCK if by + _WARP_BLOCK <= 256 else 256 - by
            for row in range(bh):
                py = by + row
                ix = int(math.floor(origin_x + bx + 0.5 + dx))
                iy = int(math.floor(origin_y + py + 0.5 + dy))
                _blit_span(out, (py * 256 + bx) * 3, images, z, ix, iy, bw)
    return _rgb_to_png(out, 256, 256)


def _aligned_amap_tile(z, x, y):
    if _tile_max_gcj_shift(z, x, y) < _WARP_SHIFT_PX:
        raw = _fetch_amap_png(z, x, y)
        if raw and len(raw) > 250:
            return raw, "amap"
        return None, None
    probe = _coverage_source_tile(z, x, y)
    if probe is None:
        return None, None
    probe_png = _fetch_amap_png(z, probe[0], probe[1])
    if not probe_png or len(probe_png) <= 250:
        return None, None
    png = _resample_amap_to_wgs(z, x, y)
    if not png:
        return None, None
    return png, "amap-wgs"


def fetch_map_tile(z, x, y):
    if z < 0 or z > 18:
        raise ValueError("zoom out of range: %d" % z)
    n = 1 << z
    x = x % n
    if y < 0 or y >= n:
        raise ValueError("y out of range: %d for z=%d" % (y, z))

    _drop_legacy_tile_cache()
    cache_path = "%s/w_%d_%d_%d.png" % (CACHE_DIR, z, x, y)
    cached = _cache_png_read(cache_path)
    if cached:
        return cached, "cache"

    lat, lon = tile_center_latlon(z, x, y)
    use_amap = (z >= 3 and should_try_amap(lat, lon))
    data = None
    src = "none"

    if use_amap:
        try:
            aligned, asrc = _aligned_amap_tile(z, x, y)
            if aligned:
                data = aligned
                src = asrc
        except Exception as exc:
            log("AMAP ERR z=%d x=%d y=%d: %s" % (z, x, y, exc))

    if data is None:
        qk = tile_to_quadkey(z, x, y)
        bshard = (x + y) % 4
        bing_mkt = _pack_meta("bing_mkt", "en-US")
        bing_url = (
            "http://ecn.t%d.tiles.virtualearth.net/tiles/r%s.png?g=1&mkt=%s"
        ) % (bshard, qk, bing_mkt)
        try:
            d = _fetch_url_bytes(bing_url, timeout=10)
            if d[:4] == b"\x89PNG":
                data = d
                src = "bing"
        except Exception as exc:
            log("BING ERR z=%d x=%d y=%d: %s" % (z, x, y, exc))
            if use_amap:
                try:
                    raw = _fetch_amap_png(z, x, y)
                    if raw and len(raw) > 250:
                        data = raw
                        src = "amap-raw"
                except Exception as exc2:
                    log("AMAP RAW ERR z=%d x=%d y=%d: %s" % (z, x, y, exc2))

    # amap-raw is the unshifted GCJ tile used only when Bing is down. Caching it
    # under the aligned key would keep the 300-600 m offset until eviction.
    if data and data[:4] == b"\x89PNG" and src != "amap-raw":
        _cache_png_write(cache_path, data)
    return data, src


def get_compressed_material():
    global MAT_COMPRESSED
    if MAT_COMPRESSED is not None:
        return MAT_COMPRESSED
    with MAT_LOCK:
        if MAT_COMPRESSED is None:
            f = open(_find_common_material_path(), "rb")
            try:
                raw = f.read()
            finally:
                f.close()
            MAT_COMPRESSED = struct.pack("<I", len(raw)) + zlib.compress(raw)
            log("MAT cached raw=%d comp=%d" % (len(raw), len(MAT_COMPRESSED)))
        return MAT_COMPRESSED


# ---------------------------------------------------------------------------
# BB10 system rimlocp Network Location Provider (/glquery/*)
# ---------------------------------------------------------------------------

def configure_rimlocp_pps(force=False):
    """Redirect BB10 system rimlocp from dead glquery.blackberry.com to localhost."""
    target_line = "query_server_url::http://%s:%d" % (HOST, PORT)
    if not os.path.exists(RIMLOCP_PPS_PATH):
        return False
    if not force:
        try:
            f = open(RIMLOCP_PPS_PATH, "rb")
            try:
                cur = f.read(4096).decode("utf-8", "ignore")
            finally:
                f.close()
            if (
                target_line in cur
                and "query_context::/glquery/" in cur
                and "allow_cell_positioning:b:true" in cur
                and "allow_wlan_positioning:b:true" in cur
            ):
                return True
        except Exception:
            pass
    payload = (
        "%s\n"
        "query_context::/glquery/\n"
        "allow_cell_positioning:b:true\n"
        "allow_wlan_positioning:b:true\n"
    ) % target_line
    try:
        f = open(RIMLOCP_PPS_PATH, "wb")
        try:
            f.write(payload.encode("ascii"))
        finally:
            f.close()
        log("GLQ configured rimlocp PPS -> http://%s:%d/glquery/" % (HOST, PORT))
        return True
    except Exception as exc:
        log("GLQ rimlocp PPS err: %s" % exc)
        return False


def _lookup_uid_gid(username, default_uid, default_gid):
    try:
        pw = pwd.getpwnam(username)
        return int(pw.pw_uid), int(pw.pw_gid)
    except Exception:
        return default_uid, default_gid


def _find_bin(candidates):
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[-1]


def _run_cmd_text(args):
    try:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, _ = proc.communicate()
        return out.decode("utf-8", "replace")
    except Exception:
        return ""


LSS_MARKER = "localsearchservice -i 604800"
ROOT_HELPERS = ("/base/bin/u_root", "/bin/u_root", "/base/bin/__root", "/bin/__root")
LSS_LAUNCH_STATE = {"via": None}


def _lss_running(pidin_bin):
    return LSS_MARKER in _run_cmd_text([pidin_bin, "ar"])


def _wait_lss_running(pidin_bin, seconds=4.0):
    deadline = time.time() + seconds
    while True:
        if _lss_running(pidin_bin):
            return True
        if time.time() >= deadline:
            return False
        time.sleep(0.5)


def _launch_via_root_helper(helper, command):
    """Run one shell command through an Autoroot helper shell (reads stdin)."""
    try:
        proc = subprocess.Popen(
            [helper],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        out, err = proc.communicate((command + "\nexit\n").encode("ascii"))
        return proc.returncode, (out + err).decode("utf-8", "replace").strip()
    except Exception as exc:
        return -1, str(exc)


def _launch_localsearch(on_bin, pidin_bin, lss_uid, lss_gid):
    """Start the patched localsearchservice as the localsearch user.

    A shim started by the Autoroot boot hook runs as root but WITHOUT the
    process-manager ability to switch users: `on -u 384:384` then fails with
    "Not allowed to switch to user" and the service silently never starts
    after a reboot. Fall back to the Autoroot u_root helper, which can.
    """
    command = (
        "LD_LIBRARY_PATH=/var/bb10_map:/usr/lib:/lib %s -d -u %d:%d %s -i 604800 </dev/null >/dev/null 2>&1"
        % (on_bin, lss_uid, lss_gid, LSS_BIN)
    )
    methods = ["direct"] + [h for h in ROOT_HELPERS if os.path.exists(h)]
    preferred = LSS_LAUNCH_STATE.get("via")
    if preferred in methods:
        methods.remove(preferred)
        methods.insert(0, preferred)
    errors = []
    for method in methods:
        if method == "direct":
            probe = _run_cmd_text_err([on_bin, "-u", "%d:%d" % (lss_uid, lss_gid), "/bin/echo", "ok"])
            if probe.strip() != "ok":
                errors.append("direct: %s" % (probe.strip()[:120] or "on -u denied"))
                continue
            os.system(command)
        else:
            rc, text = _launch_via_root_helper(method, command)
            if rc != 0:
                errors.append("%s: rc=%r %s" % (method, rc, text[:120]))
                continue
        if _wait_lss_running(pidin_bin):
            LSS_LAUNCH_STATE["via"] = method
            return method
        errors.append("%s: started but not running" % method)
    log("LSS launch FAILED (%s)" % "; ".join(errors), to_stderr=True)
    return None


def _run_cmd_text_err(args):
    try:
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out, _ = proc.communicate()
        return out.decode("utf-8", "replace")
    except Exception as exc:
        return str(exc)


def _csm_is_attached(csm_path):
    return _run_cmd_text(["ls", "-ld", csm_path]).startswith("n")


def _fix_localsearch_csm_acl():
    """Grant placesservice (uid 367) and other clients rw access to /sys/csm/localsearch/default."""
    csm_path = "/sys/csm/localsearch/default"
    for _ in range(16):
        if _csm_is_attached(csm_path):
            break
        time.sleep(0.5)
    if not _csm_is_attached(csm_path):
        return False
    places_uid, _ = _lookup_uid_gid("places", 367, 367)
    getfacl_bin = _find_bin(("/base/bin/getfacl", "/bin/getfacl", "getfacl"))
    setfacl_bin = _find_bin(("/base/bin/setfacl", "/bin/setfacl", "setfacl"))
    acl_out = _run_cmd_text([getfacl_bin, csm_path])
    has_places = ("user:places:rw-" in acl_out) or (("user:%d:rw-" % places_uid) in acl_out)
    if "other::rw-" in acl_out and has_places:
        return True
    os.system("%s -m user:%d:rw,other::rw %s >/dev/null 2>&1" % (setfacl_bin, places_uid, csm_path))
    os.system("chmod 666 " + csm_path + " >/dev/null 2>&1")
    log("LSS applied placesservice ACL on " + csm_path)
    return True


def _ensure_localsearch_service():
    """Keep localsearchservice running with our patched LD_LIBRARY_PATH override and ACL."""
    if not (os.path.isfile(LSS_PATCHED_LIB) and os.path.isfile(LSS_BIN)):
        return
    try:
        # Self-heal /var/bb10_map permissions in case an older install created it with umask 007/077
        need_restart = False
        try:
            dir_mode = os.stat("/var/bb10_map").st_mode & 0o777
            if (dir_mode & 0o005) != 0o005:
                os.chmod("/var/bb10_map", 0o755)
                need_restart = True
                log("LSS fixed /var/bb10_map mode %o -> 755" % dir_mode)
            lib_mode = os.stat(LSS_PATCHED_LIB).st_mode & 0o777
            if (lib_mode & 0o005) != 0o005:
                os.chmod(LSS_PATCHED_LIB, 0o755)
                need_restart = True
                log("LSS fixed %s mode %o -> 755" % (LSS_PATCHED_LIB, lib_mode))
        except Exception:
            pass

        pidin_bin = _find_bin(("/proc/boot/pidin", "/bin/pidin", "pidin"))
        on_bin = _find_bin(("/proc/boot/on", "/bin/on", "/base/bin/on", "on"))
        slay_bin = _find_bin(("/bin/slay", "/proc/boot/slay", "slay"))
        lss_uid, lss_gid = _lookup_uid_gid("localsearch", 384, 384)

        out = _run_cmd_text([pidin_bin, "ar"])
        if (not need_restart) and (LSS_MARKER in out):
            _fix_localsearch_csm_acl()
            return
        if "localsearchservice" in out:
            os.system(slay_bin + " -f localsearchservice >/dev/null 2>&1")
            time.sleep(0.5)
        os.system("/proc/boot/pathtrust '!" + LSS_PATCHED_LIB + "' >/dev/null 2>&1")
        via = _launch_localsearch(on_bin, pidin_bin, lss_uid, lss_gid)
        if not via:
            return
        log("LSS relaunched localsearchservice (%d:%d) via %s with patched liblocalsearchservice.so"
            % (lss_uid, lss_gid, via))
        if _fix_localsearch_csm_acl():
            # Ensure any stale placesservice reconnects to the freshly ACL'd CSM node
            os.system(slay_bin + " -f placesservice >/dev/null 2>&1")
    except Exception as exc:
        log("LSS watchdog err: %s" % exc)


def _rimlocp_pps_watchdog():
    """Keep rimlocp PPS redirected and patched localsearchservice alive across boot."""
    for delay in (0, 3, 8, 20, 45):
        if delay:
            time.sleep(delay)
        configure_rimlocp_pps(force=(delay == 0))
        if delay in (0, 3, 20):
            _ensure_localsearch_service()
    while True:
        time.sleep(20)
        configure_rimlocp_pps(force=False)
        _ensure_localsearch_service()


def _glq_cache_get(key):
    now = time.time()
    with GLQ_CACHE_LOCK:
        entry = GLQ_CACHE.get(key)
        if not entry:
            return False, None
        exp, val = entry
        if exp < now:
            try:
                del GLQ_CACHE[key]
            except KeyError:
                pass
            return False, None
        return True, val


def _glq_cache_set(key, val, ttl):
    now = time.time()
    with GLQ_CACHE_LOCK:
        if len(GLQ_CACHE) >= GLQ_MAX_CACHE:
            oldest = sorted(GLQ_CACHE.items(), key=lambda kv: kv[1][0])[:GLQ_MAX_CACHE // 4]
            for k, _ in oldest:
                try:
                    del GLQ_CACHE[k]
                except KeyError:
                    pass
        GLQ_CACHE[key] = (now + ttl, val)


def _is_hex_str(s):
    if not s:
        return False
    for ch in s:
        if ch not in "0123456789abcdefABCDEF":
            return False
    return True


def _valid_wgs84(lat, lon):
    return (
        -90.0 <= lat <= 90.0
        and -180.0 <= lon <= 180.0
        and (abs(lat) > 0.0001 or abs(lon) > 0.0001)
    )


def _parse_glquery_uid(uid):
    """Decode BB10 rimlocp UID string into ('wifi', mac), ('cell', ...), or ('cdma', ...)."""
    if not uid:
        return None, None
    s = str(uid).strip()
    n = len(s)
    if n == 17 and (
        (s[2] == ":" and s[5] == ":" and s[8] == ":" and s[11] == ":" and s[14] == ":")
        or (s[2] == "-" and s[5] == "-" and s[8] == "-" and s[11] == "-" and s[14] == "-")
    ):
        sep = s[2]
        raw = s.replace(sep, "")
        if len(raw) == 12 and _is_hex_str(raw):
            low = raw.lower()
            return "wifi", ":".join(low[i:i + 2] for i in range(0, 12, 2))
    if "-" in s or "_" in s:
        return None, None
    if n == 12 and _is_hex_str(s):
        low = s.lower()
        mac = ":".join(low[i:i + 2] for i in range(0, 12, 2))
        return "wifi", mac
    if n == 20 and _is_hex_str(s):
        # LTE serving: 4-char dec MCC + 4-char dec MNC + 4-char hex TAC + 8-char hex ECI
        try:
            mcc = int(s[0:4], 10)
            mnc = int(s[4:8], 10)
            lac = int(s[8:12], 16)
            ci = int(s[12:20], 16)
            if mcc > 0 and ci > 0:
                return "cell", (mcc, mnc, lac, ci)
        except Exception:
            return None, None
    if n == 22 and _is_hex_str(s):
        # UMTS/GSM serving: 4-char dec MCC + 4-char dec MNC + 4-char hex LAC + 2-char hex RAC + 8-char hex CI
        try:
            mcc = int(s[0:4], 10)
            mnc = int(s[4:8], 10)
            lac = int(s[8:12], 16)
            ci = int(s[14:22], 16)
            if mcc > 0 and ci > 0:
                return "cell", (mcc, mnc, lac, ci)
        except Exception:
            return None, None
    if n == 26 and _is_hex_str(s):
        # CDMA serving: 4-char dec MCC + 4-hex SID + 4-hex NID + 4-hex reg + 2-hex pkt + 4-hex BID + 4-hex PN
        try:
            mcc = int(s[0:4], 10)
            sid = int(s[4:8], 16)
            nid = int(s[8:12], 16)
            bid = int(s[18:22], 16)
            if sid > 0 and bid > 0:
                return "cdma", (mcc, sid, nid, bid)
        except Exception:
            return None, None
    return None, None


def _lookup_wifi_mac(mac):
    key = ("wifi", mac)
    hit, cached = _glq_cache_get(key)
    if hit:
        return cached
    res = None
    try:
        url = "http://api.cellocation.com:84/wifi/?mac=%s&coord=wgs84&output=json" % quote(mac)
        js = http_get_json(url, timeout=2.0, retries=1)
        if int(js.get("errcode", -1)) == 0:
            lat = float(js.get("lat"))
            lon = float(js.get("lon"))
            if _valid_wgs84(lat, lon):
                rad = int(float(js.get("radius") or 60))
                rad = max(30, min(rad, 500))
                min_u = max(20, min(rad // 2, 100))
                max_u = max(min_u + 15, rad)
                res = (lat, lon, min_u, max_u, "wifi")
    except Exception:
        pass
    _glq_cache_set(key, res, 1800 if res else 300)
    return res


def _lookup_cell_cellocation(mcc, mnc, lac, ci):
    url = (
        "http://api.cellocation.com:84/cell/"
        "?mcc=%d&mnc=%d&lac=%d&ci=%d&coord=wgs84&output=json"
    ) % (mcc, mnc, lac, ci)
    js = http_get_json(url, timeout=2.0, retries=1)
    if int(js.get("errcode", -1)) != 0:
        return None
    lat = float(js.get("lat"))
    lon = float(js.get("lon"))
    if not _valid_wgs84(lat, lon):
        return None
    rad = int(float(js.get("radius") or 1000))
    rad = max(150, min(rad, 3500))
    min_u = max(80, min(rad // 3, 500))
    max_u = max(min_u + 50, rad)
    return (lat, lon, min_u, max_u, "cell-cn")


def _lookup_cell_mylnikov(mcc, mnc, lac, ci):
    url = (
        "https://api.mylnikov.org/geolocation/cell"
        "?v=1.1&data=open&mcc=%d&mnc=%d&lac=%d&cellid=%d"
    ) % (mcc, mnc, lac, ci)
    js = http_get_json(url, timeout=2.5, retries=1)
    if int(js.get("result", 0)) != 200:
        return None
    d = js.get("data") or {}
    lat = float(d.get("lat"))
    lon = float(d.get("lon"))
    if not _valid_wgs84(lat, lon):
        return None
    rad = int(float(d.get("range") or 1200))
    rad = max(150, min(rad, 3500))
    min_u = max(80, min(rad // 3, 500))
    max_u = max(min_u + 50, rad)
    return (lat, lon, min_u, max_u, "cell-gl")


def _lookup_cell_tower(mcc, mnc, lac, ci):
    key = ("cell", mcc, mnc, lac, ci)
    hit, cached = _glq_cache_get(key)
    if hit:
        return cached
    providers = (
        (_lookup_cell_cellocation, _lookup_cell_mylnikov)
        if mcc == 460
        else (_lookup_cell_mylnikov, _lookup_cell_cellocation)
    )
    res = None
    for fn in providers:
        try:
            res = fn(mcc, mnc, lac, ci)
            if res:
                break
        except Exception:
            pass
    _glq_cache_set(key, res, 1800 if res else 300)
    return res


def _lookup_cdma_tower(mcc, sid, nid, bid):
    key = ("cdma", mcc, sid, nid, bid)
    hit, cached = _glq_cache_get(key)
    if hit:
        return cached
    res = None
    try:
        url = (
            "http://api.cellocation.com:84/cdma/"
            "?sid=%d&nid=%d&bid=%d&coord=wgs84&output=json"
        ) % (sid, nid, bid)
        js = http_get_json(url, timeout=2.5, retries=1)
        if int(js.get("errcode", -1)) == 0:
            lat = float(js.get("lat"))
            lon = float(js.get("lon"))
            if _valid_wgs84(lat, lon):
                rad = int(float(js.get("radius") or 1200))
                rad = max(150, min(rad, 3500))
                min_u = max(80, min(rad // 3, 500))
                max_u = max(min_u + 50, rad)
                res = (lat, lon, min_u, max_u, "cdma")
    except Exception:
        pass
    _glq_cache_set(key, res, 1800 if res else 300)
    return res


_MAC_RE = re.compile(r"(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}")


def _read_pps_wifi_bssids():
    """Extract connected/recently-scanned BSSIDs from BB10 Wi-Fi status PPS."""
    out = []
    if not os.path.exists(WIFI_STATUS_PPS_PATH):
        return out
    try:
        f = open(WIFI_STATUS_PPS_PATH, "rb")
        try:
            raw = f.read(65536).decode("utf-8", "ignore")
        finally:
            f.close()
    except Exception:
        return out
    seen = set()
    for line in raw.splitlines():
        if "bssid" not in line.lower():
            continue
        for m in _MAC_RE.findall(line):
            cand = m.replace("-", ":").lower()
            if cand not in seen and cand not in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"):
                seen.add(cand)
                out.append(cand)
    return out


def _lookup_connected_wifi_fallback():
    for mac in _read_pps_wifi_bssids()[:4]:
        res = _lookup_wifi_mac(mac)
        if res:
            return (res[0], res[1], res[2], res[3], "pps-wifi")
    return None


def _lookup_ip_fallback():
    key = ("ip", "self")
    hit, cached = _glq_cache_get(key)
    if hit:
        return cached
    res = None
    # 1. Direct HTTPS China domestic IP geolocation (Bilibili CDN, TLS 1.2)
    try:
        js = http_get_json(BILI_IP, timeout=3.5, retries=1)
        d = js.get("data") if isinstance(js, dict) else None
        if isinstance(d, dict) and d.get("latitude") and d.get("longitude"):
            lat = float(d.get("latitude"))
            lon = float(d.get("longitude"))
            if _valid_wgs84(lat, lon):
                res = (lat, lon, 1200, 3000, "ip-cn")
    except Exception:
        pass
    # 2. Tencent China domestic IP-to-city -> Bing CN coordinates
    if res is None:
        try:
            js = http_get_json(QQ_IP, timeout=3.5, retries=1)
            if isinstance(js, dict) and js.get("ret") == 0:
                qname = (js.get("city") or js.get("province") or "").strip()
                if qname:
                    items = _search_bing_cn(qname, None, None, limit=1, mkt="zh-CN")
                    if items:
                        wlat, wlon = items[0]["lat"], items[0]["lon"]
                        if _valid_wgs84(wlat, wlon):
                            res = (wlat, wlon, 1500, 3500, "ip-qq")
        except Exception:
            pass
    # 3. Global HTTP IP geolocation (ip-api.com, IPv4-first)
    if res is None:
        try:
            js = http_get_json("http://ip-api.com/json/?fields=status,lat,lon", timeout=3.0, retries=1)
            if isinstance(js, dict) and js.get("status") == "success":
                lat = float(js.get("lat"))
                lon = float(js.get("lon"))
                if _valid_wgs84(lat, lon):
                    res = (lat, lon, 1200, 3000, "ip-api")
        except Exception:
            pass
    _glq_cache_set(key, res, 300 if res else 60)
    return res


def _to_glq_loc_entry(uid, fix):
    lat, lon, min_u, max_u, _ = fix
    return {
        "uid": str(uid),
        "lat": int(round(lat * 100000.0)),
        "lon": int(round(lon * 100000.0)),
        "min": int(max(1, min_u)),
        "max": int(max(1, max_u)),
        "regionId": "00000000000001",
    }


def _format_glq_query_resp(locs):
    """Emit queryResp with deterministic key order (count before loc, uid first per entry)."""
    items = []
    for item in locs:
        items.append(
            '{"uid":%s,"lat":%d,"lon":%d,"min":%d,"max":%d,"regionId":%s}'
            % (
                json.dumps(item["uid"]),
                item["lat"],
                item["lon"],
                item["min"],
                item["max"],
                json.dumps(item["regionId"]),
            )
        )
    return ('{"queryResp":{"locInfo":{"count":%d,"loc":[%s]}}}' % (len(locs), ",".join(items))).encode("utf-8")


def handle_glquery_request(path, body, headers):
    """Handle BB10 rimlocp POST /glquery/query, /glquery/network, /glquery/tile."""
    global GLQ_LAST_CELL_FIX_TS
    t0 = time.time()
    raw = body
    ce = (headers.get("Content-Encoding") or "").lower()
    if raw and ("gzip" in ce or raw[:2] == b"\x1f\x8b"):
        raw = zlib.decompress(raw, 16 + zlib.MAX_WBITS)
    try:
        req = json.loads(raw.decode("utf-8", "ignore")) if raw else {}
    except Exception as exc:
        log("GLQ bad json on %s: %s" % (path, exc))
        req = {}

    if "tileReq" in req or "/tile" in path:
        return b'{"tileResp":{"count":0}}'

    # Collect requested UIDs from queryReq or networkReq
    root_req = req.get("queryReq") or req.get("networkReq") or {}
    wne_list = (root_req.get("wneInfo") or {}).get("wneList") or []
    ordered_uids = []
    seen_uids = set()
    for group in wne_list:
        if not isinstance(group, dict):
            continue
        for uid in (group.get("ids") or []):
            s = str(uid)
            if s and s not in seen_uids:
                seen_uids.add(s)
                ordered_uids.append(s)

    parsed = [(uid, _parse_glquery_uid(uid)) for uid in ordered_uids]
    wifi_items = [(uid, val) for uid, (kind, val) in parsed if kind == "wifi"]
    cell_items = [(uid, kind, val) for uid, (kind, val) in parsed if kind in ("cell", "cdma")]

    wifi_locs = []
    cell_locs = []
    sources = []
    deadline = t0 + 4.5

    # 1. Instant in-memory Wi-Fi cache hits (0 ms)
    uncached_wifi = []
    seen_uncached_mac = set()
    for uid, mac in wifi_items:
        hit, cached = _glq_cache_get(("wifi", mac))
        if hit:
            if cached:
                wifi_locs.append(_to_glq_loc_entry(uid, cached))
                sources.append(cached[4])
        elif mac not in seen_uncached_mac:
            seen_uncached_mac.add(mac)
            uncached_wifi.append((uid, mac))

    # 2. Resolve Cellular serving towers BEFORE uncached Wi-Fi queries so large Wi-Fi lists never starve cell fix
    for uid, kind, val in cell_items:
        if time.time() >= deadline:
            break
        if kind == "cell":
            fix = _lookup_cell_tower(val[0], val[1], val[2], val[3])
        else:
            fix = _lookup_cdma_tower(val[0], val[1], val[2], val[3])
        if fix:
            cell_locs.append(_to_glq_loc_entry(uid, fix))
            sources.append(fix[4])
            GLQ_LAST_CELL_FIX_TS = time.time()

    # 3. Resolve up to 4 uncached strongest WLAN APs for higher indoor accuracy
    wifi_queries = 0
    for uid, mac in uncached_wifi:
        if len(wifi_locs) >= 3 or wifi_queries >= 4 or time.time() >= deadline:
            break
        wifi_queries += 1
        fix = _lookup_wifi_mac(mac)
        if fix:
            wifi_locs.append(_to_glq_loc_entry(uid, fix))
            sources.append(fix[4])

    # Keep more accurate Wi-Fi fixes ahead of cell fixes for networkResp
    locs = wifi_locs + cell_locs

    # 4. Smart fallbacks so indoor positioning never stalls on unknown towers or Wi-Fi-only devices
    if not locs and ordered_uids:
        fallback_fix = None
        if cell_items:
            fallback_fix = _lookup_connected_wifi_fallback() or _lookup_ip_fallback()
        elif wifi_items and (time.time() - GLQ_LAST_CELL_FIX_TS > 300.0):
            # Wi-Fi-only device (no recent cell fix) whose router MAC is not in Wi-Fi DB
            fallback_fix = _lookup_ip_fallback()
        if fallback_fix:
            anchor_uid = cell_items[0][0] if cell_items else wifi_items[0][0]
            locs.append(_to_glq_loc_entry(anchor_uid, fallback_fix))
            sources.append(fallback_fix[4])

    elapsed_ms = int((time.time() - t0) * 1000)
    src_tag = ",".join(sorted(set(sources))) if sources else "miss"
    log("GLQ %s ids=%d wifi=%d cell=%d hits=%d src=%s ms=%d" % (
        path, len(ordered_uids), len(wifi_items), len(cell_items), len(locs), src_tag, elapsed_ms
    ))

    if "networkReq" in req or "/network" in path:
        if locs:
            first = locs[0]
            # Emit explicit key order so rimlocp's push(NULL) always enters "lbs" first
            resp_txt = (
                '{"networkResp":{"lbs":{"reqType":14,"status":0},'
                '"networkLoc":{"lat":%d,"lon":%d,"uncertain":%d}}}'
            ) % (first["lat"], first["lon"], first["max"])
            return resp_txt.encode("utf-8")
        return b'{"networkResp":{"lbs":{"reqType":14,"status":1}}}'

    return _format_glq_query_resp(locs)


# ---------------------------------------------------------------------------
# HTTP server
# ---------------------------------------------------------------------------

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        try:
            self.request.settimeout(20)
        except Exception:
            pass
        BaseHTTPRequestHandler.setup(self)

    def _read_post_body(self):
        max_body = 4 * 1024 * 1024
        # BaseHTTPRequestHandler already acknowledges Expect: 100-continue
        # before dispatching HTTP/1.1 requests to do_POST.
        if self.request_version == "HTTP/1.0" and self.headers.get("Expect", "").lower() == "100-continue":
            self.wfile.write(b"HTTP/1.1 100 Continue\r\n\r\n")
            self.wfile.flush()
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            out = bytearray()
            while True:
                line = self.rfile.readline(4096)
                if not line:
                    break
                sz_s = line.split(b";", 1)[0].strip()
                try:
                    sz = int(sz_s, 16)
                except Exception:
                    raise ValueError("invalid chunk size")
                if sz <= 0:
                    self.rfile.readline(4096)
                    break
                if len(out) + sz > max_body:
                    raise ValueError("chunked body too large")
                out.extend(self.rfile.read(sz))
                self.rfile.readline(4096)
            return bytes(out)
        raw_len = (self.headers.get("Content-Length", "0") or "0").strip()
        length = int(raw_len)
        if length < 0 or length > max_body:
            raise ValueError("bad Content-Length: %d" % length)
        return self.rfile.read(length) if length else b""

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_post_body()
        except Exception as exc:
            log("POST body err on %s: %s" % (path, exc), to_stderr=True)
            self.send_response(400)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            return
        if path.startswith("/glquery"):
            try:
                resp = handle_glquery_request(path, body, self.headers)
            except Exception as exc:
                log("GLQ error on %s: %s" % (path, exc), to_stderr=True)
                if "/network" in path:
                    resp = b'{"networkResp":{"lbs":{"reqType":14,"status":1}}}'
                elif "/tile" in path:
                    resp = b'{"tileResp":{"count":0}}'
                else:
                    resp = b'{"queryResp":{"locInfo":{"count":0,"loc":[]}}}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(resp)
            return

        log("POST %s len=%d replies=%s" % (self.path, len(body), self.headers.get("Replies")))
        try:
            resp = handle_tps_request(body)
        except Exception as exc:
            log("POST error: %s" % exc, to_stderr=True)
            resp = b""
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(resp)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(resp)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path.startswith("/mat/"):
            try:
                data = get_compressed_material()
                log("MAT %s comp=%d" % (path, len(data)))
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)
                return
            except Exception as exc:
                log("MAT ERR %s: %s" % (path, exc), to_stderr=True)
        if path.startswith("/tile/"):
            parts = path[6:].split("/")
            if len(parts) == 3:
                try:
                    z = int(parts[0])
                    x = int(parts[1])
                    y = int(parts[2].split(".")[0])
                    data, src = fetch_map_tile(z, x, y)
                    if not data:
                        raise RuntimeError("empty tile")
                    log("TILE z=%d x=%d y=%d src=%s bytes=%d" % (z, x, y, src, len(data)))
                    self.send_response(200)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                except Exception as exc:
                    log("TILE ERR %s: %s" % (path, exc), to_stderr=True)
                    self.send_response(502)
                    self.send_header("Content-Length", "0")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    return
        log("GET unhandled %s" % self.path)
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()

    def log_message(self, fmt, *args):
        return


def main():
    load_tpslib()
    t = threading.Thread(target=_rimlocp_pps_watchdog)
    t.daemon = True
    t.start()
    log("map_shim listening on %s:%d" % (HOST, PORT), to_stderr=True)
    ThreadedHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()

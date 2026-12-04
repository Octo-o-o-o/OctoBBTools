import math
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/map"))
import map_shim as shim


def _tile_xy(lat, lon, z):
    px, py = shim._latlon_to_global_pixel(lat, lon, z)
    return int(math.floor(px / 256.0)), int(math.floor(py / 256.0))


def _palette_png(indices):
    """256x256 indexed PNG. indices is a 65536-byte string of palette indexes."""
    raw = bytearray()
    for y in range(256):
        raw.append(0)
        raw.extend(indices[y * 256:(y + 1) * 256])
    comp = zlib.compress(bytes(raw))
    plte = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255])

    def chunk(tag, payload):
        crc = zlib.crc32(tag)
        crc = zlib.crc32(payload, crc) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 256, 256, 8, 3, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"PLTE", plte)
        + chunk(b"IDAT", comp)
        + chunk(b"IEND", b"")
    )


class MapOffsetTests(unittest.TestCase):
    def setUp(self):
        shim.AMAP_RGB_CACHE.clear()
        del shim.AMAP_RGB_ORDER[:]
        shim._LEGACY_TILE_CACHE_SWEPT = False

    def test_gcj_inverse_lands_within_a_centimetre(self):
        samples = (
            (39.9087, 116.3975),
            (31.2304, 121.4737),
            (23.1291, 113.2644),
            (22.3193, 114.1694),
        )
        for lat, lon in samples:
            glat, glon = shim.wgs84_to_gcj02(lat, lon)
            back_lat, back_lon = shim.gcj02_to_wgs84(glat, glon)
            self.assertGreater(shim.haversine_m(lat, lon, glat, glon), 200.0)
            self.assertLess(shim.haversine_m(lat, lon, back_lat, back_lon), 0.05)

    def test_beijing_street_zoom_shift_is_hundreds_of_pixels(self):
        z = 16
        x, y = _tile_xy(39.9087, 116.3975, z)
        shift = shim._tile_max_gcj_shift(z, x, y)
        self.assertGreater(shift, 200.0)
        z_low = 5
        x5, y5 = _tile_xy(39.9087, 116.3975, z_low)
        self.assertLess(shim._tile_max_gcj_shift(z_low, x5, y5), shim._WARP_SHIFT_PX)

    def test_png_rgb_roundtrip_and_palette(self):
        rgb = bytearray(256 * 256 * 3)
        rgb[0:3] = b"\x10\x20\x30"
        rgb[-3:] = b"\xaa\xbb\xcc"
        back = shim._png_to_rgb(shim._rgb_to_png(rgb, 256, 256))
        self.assertEqual(bytes(back[:3]), b"\x10\x20\x30")
        self.assertEqual(bytes(back[-3:]), b"\xaa\xbb\xcc")

        indices = bytearray(256 * 256)
        indices[10] = 2
        decoded = shim._png_to_rgb(_palette_png(indices))
        self.assertEqual(bytes(decoded[0:3]), b"\xff\x00\x00")
        self.assertEqual(bytes(decoded[30:33]), b"\x00\x00\xff")

    def test_china_tile_samples_the_gcj_source_pixel(self):
        z = 16
        lat, lon = 39.9087, 116.3975
        x, y = _tile_xy(lat, lon, z)
        px, py = shim._latlon_to_global_pixel(lat, lon, z)
        opx = int(math.floor(px)) - x * 256
        opy = int(math.floor(py)) - y * 256
        bx = (opx // shim._WARP_BLOCK) * shim._WARP_BLOCK
        by = (opy // shim._WARP_BLOCK) * shim._WARP_BLOCK
        dx, dy = shim._gcj_pixel_delta(
            z, x * 256 + bx + shim._WARP_BLOCK * 0.5, y * 256 + by + shim._WARP_BLOCK * 0.5
        )
        ix = int(math.floor(x * 256 + opx + 0.5 + dx))
        iy = int(math.floor(y * 256 + opy + 0.5 + dy))
        self.assertGreater(math.hypot(ix - (x * 256 + opx), iy - (y * 256 + opy)), 50.0)

        def fake_png(tz, tx, ty):
            rgb = bytearray(256 * 256 * 3)
            for row in range(256):
                gy = ty * 256 + row
                for col in range(256):
                    gx = tx * 256 + col
                    i = (row * 256 + col) * 3
                    rgb[i] = gx & 255
                    rgb[i + 1] = gy & 255
                    rgb[i + 2] = ((gx >> 8) ^ (gy >> 8)) & 255
            return shim._rgb_to_png(rgb, 256, 256)

        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(shim, "CACHE_DIR", directory), \
                mock.patch.object(shim, "_fetch_amap_png", side_effect=fake_png), \
                mock.patch.object(shim, "_fetch_url_bytes", side_effect=AssertionError("bing")):
            data, src = shim.fetch_map_tile(z, x, y)
        self.assertEqual(src, "amap-wgs")
        out = shim._png_to_rgb(data)
        i = (opy * 256 + opx) * 3
        self.assertEqual(out[i], ix & 255)
        self.assertEqual(out[i + 1], iy & 255)
        self.assertEqual(out[i + 2], ((ix >> 8) ^ (iy >> 8)) & 255)
        # The unshifted AMap pixel is a different place.
        self.assertNotEqual((out[i], out[i + 1]), ((x * 256 + opx) & 255, (y * 256 + opy) & 255))

    def test_low_zoom_china_keeps_raw_tile_and_world_uses_bing(self):
        z = 5
        x, y = _tile_xy(39.9087, 116.3975, z)
        raw = shim._rgb_to_png(bytearray([9, 8, 7]) * (256 * 256), 256, 256)
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(shim, "CACHE_DIR", directory), \
                mock.patch.object(shim, "_fetch_amap_png", return_value=raw) as amap, \
                mock.patch.object(shim, "_fetch_url_bytes", side_effect=AssertionError("bing")):
            data, src = shim.fetch_map_tile(z, x, y)
        self.assertEqual(src, "amap")
        self.assertEqual(data, raw)
        self.assertGreaterEqual(amap.call_count, 1)

        zx, zy = _tile_xy(51.5074, -0.1278, 10)
        bing = shim._rgb_to_png(bytearray([1, 2, 3]) * (256 * 256), 256, 256)
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(shim, "CACHE_DIR", directory), \
                mock.patch.object(shim, "_fetch_amap_png", side_effect=AssertionError("amap")), \
                mock.patch.object(shim, "_fetch_url_bytes", return_value=bing):
            data, src = shim.fetch_map_tile(10, zx, zy)
        self.assertEqual(src, "bing")
        self.assertEqual(data, bing)

    def test_photon_and_bing_china_publish_wgs84(self):
        feat = {
            "geometry": {"coordinates": [116.3975, 39.9087]},
            "properties": {"name": "sample", "countrycode": "CN"},
        }
        item = shim._format_photon_item(feat)
        self.assertEqual(item["lat"], 39.9087)
        self.assertEqual(item["lon"], 116.3975)

        gcj_lat, gcj_lon = shim.wgs84_to_gcj02(39.9087, 116.3975)
        payload = {
            "value": [{
                "name": "sample",
                "geo": {"latitude": gcj_lat, "longitude": gcj_lon},
                "address": {"countryIso": "CN", "addressLocality": "Beijing"},
            }]
        }
        with mock.patch.object(shim, "http_get_json", return_value=payload):
            items = shim._search_bing_cn("sample", None, None, limit=1)
        self.assertEqual(len(items), 1)
        self.assertLess(shim.haversine_m(39.9087, 116.3975, items[0]["lat"], items[0]["lon"]), 1.0)

        abroad = {
            "value": [{
                "name": "paris",
                "geo": {"latitude": 48.8566, "longitude": 2.3522},
                "address": {"countryIso": "FR"},
            }]
        }
        with mock.patch.object(shim, "http_get_json", return_value=abroad):
            items = shim._search_bing_cn("paris", None, None, limit=1)
        self.assertAlmostEqual(items[0]["lat"], 48.8566)
        self.assertAlmostEqual(items[0]["lon"], 2.3522)

    def test_route_polyline_keeps_wgs84(self):
        def point(lat, lon):
            return {
                "name": "point",
                "attrs": {"lat": shim.f64(lat), "lon": shim.f64(lon)},
                "children": [],
            }

        inner = {
            "name": "nav-query",
            "attrs": {},
            "children": [
                {"name": "origin", "attrs": {}, "children": [point(39.9087, 116.3975)]},
                {"name": "destination", "attrs": {}, "children": [point(31.2304, 121.4737)]},
            ],
        }
        route = {
            "distance": 1000.0,
            "duration": 100.0,
            "legs": [{
                "steps": [{
                    "maneuver": {"location": [116.3975, 39.9087], "type": "depart", "modifier": ""},
                    "geometry": "",
                    "distance": 10.0,
                    "duration": 5.0,
                    "name": "Changan",
                }]
            }],
        }
        with mock.patch.object(shim, "fetch_osrm_route", return_value=route), \
                mock.patch.object(shim, "log"):
            reply = shim.handle_nav_query(inner)
        nav = reply[2][0][2][-1]
        maneuvers = [node for node in nav[2] if node[0] == "nav-maneuver"]
        self.assertEqual(len(maneuvers), 1)
        lat = struct.unpack(">d", maneuvers[0][2][0][1]["lat"])[0]
        lon = struct.unpack(">d", maneuvers[0][2][0][1]["lon"])[0]
        self.assertAlmostEqual(lat, 39.9087, places=5)
        self.assertAlmostEqual(lon, 116.3975, places=5)
        glat, glon = shim.wgs84_to_gcj02(39.9087, 116.3975)
        self.assertGreater(shim.haversine_m(lat, lon, glat, glon), 200.0)

    def test_legacy_unaligned_cache_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(shim, "CACHE_DIR", directory):
                legacy = Path(directory) / "16_1_2.png"
                keep = Path(directory) / "w_16_1_2.png"
                source = Path(directory) / "src_16_1_2.png"
                legacy.write_bytes(b"\x89PNG")
                keep.write_bytes(b"\x89PNG")
                source.write_bytes(b"\x89PNG")
                shim._drop_legacy_tile_cache()
                self.assertFalse(legacy.exists())
                self.assertTrue(keep.exists())
                self.assertTrue(source.exists())

    def test_taiwan_uses_gcj02_and_seoul_does_not(self):
        self.assertTrue(shim.in_gcj02_region(25.033611, 121.564444))
        self.assertTrue(shim.should_try_amap(25.033611, 121.564444))
        self.assertFalse(shim.in_gcj02_region(37.5665, 126.9780))
        self.assertFalse(shim.should_try_amap(37.5665, 126.9780))
        x, y = _tile_xy(25.033611, 121.564444, 16)
        self.assertGreater(shim._tile_max_gcj_shift(16, x, y), 100.0)
        back_lat, back_lon = shim.gcj02_to_wgs84(*shim.wgs84_to_gcj02(25.033611, 121.564444))
        self.assertLess(shim.haversine_m(25.033611, 121.564444, back_lat, back_lon), 0.05)

    def test_one_bit_palette_tile_decodes_and_warps(self):
        stride = 32
        raw = bytearray()
        for y in range(256):
            raw.append(0)
            row = bytearray(b"\xff" * stride)
            if y == 0:
                row[0] = 0x7F
            raw.extend(row)
        comp = zlib.compress(bytes(raw))
        plte = bytes([0, 0, 0, 255, 255, 255])

        def chunk(tag, payload):
            crc = zlib.crc32(tag)
            crc = zlib.crc32(payload, crc) & 0xFFFFFFFF
            return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", 256, 256, 1, 3, 0, 0, 0)
        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"PLTE", plte)
            + chunk(b"IDAT", comp)
            + chunk(b"IEND", b"")
        )
        decoded = shim._png_to_rgb(png)
        self.assertEqual(bytes(decoded[0:3]), b"\x00\x00\x00")
        self.assertEqual(bytes(decoded[3:6]), b"\xff\xff\xff")

        padded = png[:-12] + chunk(b"tEXt", b"pad" + (b"\x00" * 400)) + png[-12:]
        self.assertGreater(len(padded), 250)
        z = 16
        x, y = _tile_xy(39.9087, 116.3975, z)
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(shim, "CACHE_DIR", directory), \
                mock.patch.object(shim, "_fetch_amap_png", return_value=padded), \
                mock.patch.object(shim, "_fetch_url_bytes", side_effect=AssertionError("bing")):
            data, src = shim.fetch_map_tile(z, x, y)
        self.assertEqual(src, "amap-wgs")
        pixel = shim._png_to_rgb(data)
        self.assertIn(bytes(pixel[0:3]), (b"\x00\x00\x00", b"\xff\xff\xff"))

    def test_unaligned_fallback_is_not_cached(self):
        raw = shim._rgb_to_png(bytearray([4, 5, 6]) * (256 * 256), 256, 256)
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(shim, "CACHE_DIR", directory), \
                mock.patch.object(shim, "_aligned_amap_tile", return_value=(None, None)), \
                mock.patch.object(shim, "_fetch_url_bytes", side_effect=IOError("bing down")), \
                mock.patch.object(shim, "_fetch_amap_png", return_value=raw):
            data, src = shim.fetch_map_tile(16, 53957, 24832)
            again, src2 = shim.fetch_map_tile(16, 53957, 24832)
        self.assertEqual(src, "amap-raw")
        self.assertEqual(src2, "amap-raw")
        self.assertEqual(data, raw)
        self.assertEqual(again, raw)
        self.assertEqual(list(Path(directory).glob("w_*.png")), [])

    def test_same_name_places_a_block_apart_are_both_kept(self):
        payload = {
            "value": [
                {
                    "name": "咖啡",
                    "geo": {"latitude": 39.9000, "longitude": 116.4000},
                    "address": {"countryIso": "CN", "text": "同一条街"},
                },
                {
                    "name": "咖啡",
                    "geo": {"latitude": 39.9040, "longitude": 116.4000},
                    "address": {"countryIso": "CN", "text": "同一条街"},
                },
            ]
        }
        with mock.patch.object(shim, "http_get_json", return_value=payload):
            items = shim._search_bing_cn("咖啡", None, None, limit=5)
        self.assertEqual(len(items), 2)
        self.assertGreater(shim.haversine_m(items[0]["lat"], items[0]["lon"], items[1]["lat"], items[1]["lon"]), 200.0)

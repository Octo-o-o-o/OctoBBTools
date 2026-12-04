import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/map"))
import map_shim as shim


class MapSearchTests(unittest.TestCase):
    def test_search_without_identity_uses_client_dictionary_for_reply(self):
        templates = [("query", []), ("search-query", ["language", "scheme"]), ("search-filter", []), ("pair", ["key", "value"]),
                     ("reply", []), ("search-reply", []), ("iter-result", ["state"]), ("exhausted", [])]
        lookup = {(name, tuple(attrs)): i for i, (name, attrs) in enumerate(templates)}
        query = ("query", {}, [("search-query", {"language": "zh-CN", "scheme": "single-search"}, [
            ("search-filter", {}, [("pair", {"key": "name", "value": "天长市人民政府"}, [])])])])
        request = shim.make_frame("search", 7, query, templates, lookup)
        with mock.patch.object(shim, "TEMPLATES", list(reversed(templates))), \
                mock.patch.dict(shim.TPSLIBS, {shim.LSS_TPSLIB_ID: (templates, lookup)}), \
                mock.patch.object(shim, "log"), \
                mock.patch.object(shim, "search_places_upstream", return_value=[]) as search:
            response = shim.handle_tps_request(request)
        self.assertEqual(search.call_args.args[0], "天长市人民政府")
        self.assertEqual(response[11:13], bytes([0, 7]))
        tree = shim.decode_tps(response[13:], templates=templates, exact=True)
        self.assertEqual(tree["children"][0]["name"], "search-reply")

    def test_only_one_continue_before_final_response(self):
        with shim.ThreadedHTTPServer(("127.0.0.1", 0), shim.Handler) as server, \
                mock.patch.object(shim, "handle_tps_request", return_value=b"ok"), \
                mock.patch.object(shim, "log"):
            worker = threading.Thread(target=server.handle_request)
            worker.start()
            with socket.create_connection(server.server_address, timeout=3) as sock, sock.makefile("rb") as reader:
                sock.sendall(b"POST / HTTP/1.1\r\nHost: localhost\r\nExpect: 100-continue\r\nContent-Length: 1\r\n\r\n")
                self.assertEqual(reader.readline(), b"HTTP/1.1 100 Continue\r\n")
                self.assertEqual(reader.readline(), b"\r\n")
                sock.sendall(b"x")
                self.assertEqual(reader.readline(), b"HTTP/1.1 200 OK\r\n")
                self.assertTrue(reader.read().endswith(b"\r\n\r\nok"))
            worker.join(3)

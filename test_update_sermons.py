import contextlib
import io
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock
from urllib.parse import parse_qs, urlparse

import update_sermons

PAST = int(time.time()) - 1000
FUTURE = int(time.time()) + 100000
KEY = "test-key-not-real"


def sermon(sermon_id, text="John 1:14", series=226040, published=PAST):
    return {
        "sermonID": sermon_id,
        "bibleText": text,
        "publishTimestamp": published,
        "series": {"seriesID": series} if series else None,
    }


class FakeAPI(BaseHTTPRequestHandler):
    pages, status, requests = {}, 200, []

    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        FakeAPI.requests.append((self.headers.get("X-Api-Key"), query))
        self.send_response(FakeAPI.status)
        self.end_headers()
        self.wfile.write(json.dumps(FakeAPI.pages.get(query["page"][0], {"results": []})).encode())

    def log_message(self, *args):
        pass


class UpdateTests(unittest.TestCase):
    def setUp(self):
        FakeAPI.pages, FakeAPI.status, FakeAPI.requests = {}, 200, []
        self.server = HTTPServer(("127.0.0.1", 0), FakeAPI)
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output = os.path.join(folder.name, "sermons.json")
        with open(self.output, "w") as file:
            file.write("original")

    def run_job(self, key=KEY):
        log = io.StringIO()
        with mock.patch.dict(os.environ, {"SERMONAUDIO_API_KEY": key}), \
                mock.patch.object(update_sermons, "OUTPUT", self.output), \
                contextlib.redirect_stdout(log):
            code = update_sermons.main(f"http://127.0.0.1:{self.server.server_port}/")
        with open(self.output, encoding="utf-8") as file:
            return code, file.read(), log.getvalue()

    def test_collects_every_page(self):
        FakeAPI.pages = {
            "1": {"results": [sermon("1")], "next": "/more"},
            "2": {"results": [sermon("2", "Hosea 7", None)], "next": None},
        }
        code, output, log = self.run_job()
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["sermons"], {
            "1": {"scripture": "John 1:14", "seriesID": 226040},
            "2": {"scripture": "Hosea 7"},
        })
        self.assertEqual(FakeAPI.requests[0][0], KEY)
        self.assertEqual(FakeAPI.requests[0][1]["includeDrafts"], ["false"])
        self.assertNotIn(KEY, output + log)

    def test_leaves_out_unpublished_and_empty(self):
        rows = [sermon("draft", published=None), sermon("later", published=FUTURE),
                sermon("blank", " ", None), sermon("series-only", None)]
        self.assertEqual(update_sermons.details(rows, time.time()), {"series-only": {"seriesID": 226040}})

    def test_problems_keep_the_old_list(self):
        for status, pages in ((401, {}), (500, {}), (200, {}), (200, {"1": {"oops": 1}})):
            with self.subTest(status=status, pages=pages):
                FakeAPI.status, FakeAPI.pages = status, pages
                code, output, log = self.run_job()
                self.assertEqual((code, output), (1, "original"))
                self.assertNotIn(KEY, log)

    def test_waits_quietly_without_a_key(self):
        code, output, _ = self.run_job(key="")
        self.assertEqual((code, output), (0, "original"))
        self.assertEqual(FakeAPI.requests, [])


if __name__ == "__main__":
    unittest.main()

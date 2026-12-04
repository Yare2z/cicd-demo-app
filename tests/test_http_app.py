"""Check HTTP responses using a temporary local server."""

import json
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread

from src.http_app import CalculatorHandler


class TestCalculatorHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), CalculatorHandler)
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def get_json(self, path):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            self.assertEqual(response.getheader("Content-Type"), "application/json")
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_health(self):
        self.assertEqual(self.get_json("/health"), (200, {"status": "ok"}))

    def test_add_integers(self):
        self.assertEqual(self.get_json("/add?a=2&b=3"), (200, {"result": 5}))

    def test_add_decimals(self):
        self.assertEqual(self.get_json("/add?a=-2.5&b=3.75"), (200, {"result": 1.25}))

    def test_add_rejects_bad_input(self):
        for path in (
            "/add?a=bad&b=3",
            "/add?a=2",
            "/add?a=2&a=4&b=3",
            "/add?a=NaN&b=3",
        ):
            with self.subTest(path=path):
                status, payload = self.get_json(path)
                self.assertEqual(status, 400)
                self.assertIn("error", payload)

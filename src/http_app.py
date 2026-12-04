"""HTTP endpoints for the calculator demo."""

import json
import math
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from src.calculator import add


def parse_number(value):
    """Keep integer arithmetic exact and accept finite decimal values."""
    try:
        return int(value)
    except ValueError:
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Non-finite number")
        return number


class CalculatorHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        target = urlsplit(self.path)
        if target.path == "/health":
            self.send_json(HTTPStatus.OK, {"status": "ok"})
            return

        if target.path != "/add":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
            return

        params = parse_qs(target.query, keep_blank_values=True)
        try:
            a, = params["a"]
            b, = params["b"]
            result = add(parse_number(a), parse_number(b))
            body = json.dumps({"result": result}, allow_nan=False).encode("utf-8")
        except (KeyError, ValueError, OverflowError):
            self.send_json(HTTPStatus.BAD_REQUEST, {
                "error": "Supply one finite number each for a and b",
            })
            return

        self.send_json_bytes(HTTPStatus.OK, body)

    def send_json(self, status, payload):
        self.send_json_bytes(status, json.dumps(payload).encode("utf-8"))

    def send_json_bytes(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    with ThreadingHTTPServer(("0.0.0.0", 8080), CalculatorHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()

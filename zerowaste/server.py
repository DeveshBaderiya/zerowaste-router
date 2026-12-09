"""HTTP server and modern UI for ZeroWaste Router."""

from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .engine import FoodBatch, ShelterNeed, classify_item, route_surplus_food

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"

DEFAULT_BATCHES = [
    FoodBatch("B-101", "Central Dining Hall", 21.1458, 79.0882, 34.0, 2.5, True),
    FoodBatch("B-102", "Tech Park Bakery", 21.1320, 79.0620, 22.0, 5.0, False),
    FoodBatch("B-103", "Metro Convention Catering", 21.1610, 79.0750, 40.0, 1.8, True),
]
DEFAULT_SHELTERS = [
    ShelterNeed("S-01", "Hope Community Kitchen", 21.1490, 79.0810, 45.0, True),
    ShelterNeed("S-02", "Nagpur Youth Shelter", 21.1380, 79.0710, 30.0, False),
    ShelterNeed("S-03", "Sunrise Elder Care", 21.1580, 79.0920, 35.0, True),
]


class ZeroWasteHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/routes":
            self._send_json(route_surplus_food(DEFAULT_BATCHES, DEFAULT_SHELTERS))
            return

        rel = "index.html" if path == "/" else path.lstrip("/")
        target = (WEB_DIR / rel).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        ctype, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        if path == "/api/classify":
            self._send_json(
                classify_item(str(body.get("description", "")), float(body.get("weight_kg", 0.25)))
            )
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")


def main() -> None:
    parser = argparse.ArgumentParser(description="Start ZeroWaste Router Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8770)
    args = parser.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), ZeroWasteHandler)
    print(f"ZeroWaste Router listening on http://{args.host}:{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()

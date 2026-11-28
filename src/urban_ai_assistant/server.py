"""Secure, lightweight HTTP server and REST API for Urban AI Quality Assistant."""

from __future__ import annotations

import json
import logging
import mimetypes
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib.parse import urlparse

from .aqi import analyze_pollutants
from .assistant import (
    URBAN_STATIONS,
    answer_urban_query,
    build_stations_summary,
    generate_recommendations,
    get_ranked_stations,
)
from .security import (
    MAX_REQUEST_BODY_BYTES,
    RateLimiter,
    security_headers,
    validate_json_content_type,
    validate_profile,
    validate_readings_payload,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@lru_cache(maxsize=16)
def _load_static_asset(target: Path) -> Tuple[str, bytes]:
    """Read and cache static frontend assets in memory for fast serving."""
    content_type, _ = mimetypes.guess_type(str(target))
    return f"{content_type or 'application/octet-stream'}; charset=utf-8", target.read_bytes()


class UrbanAssistantHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static UI assets and JSON API endpoints."""

    rate_limiter = RateLimiter(max_requests=120, window_seconds=60.0)

    def _send_json(self, status: HTTPStatus, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for header_name, header_val in security_headers(is_api=True).items():
            self.send_header(header_name, header_val)
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, rel_path: str) -> None:
        clean_rel = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
        target = (STATIC_DIR / clean_rel).resolve()

        if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Access denied."})
            return

        if not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Resource not found."})
            return

        content_type, data = _load_static_asset(target)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=300")
        for header_name, header_val in security_headers(is_api=False).items():
            self.send_header(header_name, header_val)
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        validate_json_content_type(self.headers.get("Content-Type"))
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ValueError("Missing Content-Length header.")
        try:
            content_length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc

        if content_length <= 0 or content_length > MAX_REQUEST_BODY_BYTES:
            raise ValueError(f"Request body must be between 1 and {MAX_REQUEST_BODY_BYTES} bytes.")

        raw_bytes = self.rfile.read(content_length)
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Request body must be valid UTF-8 JSON.") from exc

        if not isinstance(parsed, dict):
            raise ValueError("JSON body must be an object.")
        return parsed

    def _check_rate_limit(self) -> bool:
        client_ip = self.client_address[0] if self.client_address else "unknown"
        if not self.rate_limiter.allow(client_ip):
            self._send_json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": "Rate limit exceeded. Please wait before sending more requests."},
            )
            return False
        return True

    def _handle_analyze(self, body: Dict[str, Any]) -> None:
        readings = validate_readings_payload(body.get("readings"))
        profile = validate_profile(body.get("profile"))
        analysis = analyze_pollutants(readings)
        recommendations = generate_recommendations(analysis, profile=profile)
        self._send_json(HTTPStatus.OK, {"analysis": analysis, "recommendations": recommendations})

    def _handle_ask(self, body: Dict[str, Any]) -> None:
        question = body.get("question", "")
        if not isinstance(question, str):
            raise ValueError("'question' must be a string.")
        station_id = str(body.get("station_id", "downtown-metro"))
        if station_id not in URBAN_STATIONS:
            raise ValueError(f"Unknown station_id: {station_id!r}")
        profile = validate_profile(body.get("profile"))
        custom_raw = body.get("readings")
        custom_readings = validate_readings_payload(custom_raw) if custom_raw is not None else None
        reply = answer_urban_query(
            question=question,
            station_id=station_id,
            profile=profile,
            custom_readings=custom_readings,
        )
        self._send_json(HTTPStatus.OK, reply)

    def do_GET(self) -> None:  # noqa: N802
        """Handle GET requests for health, stations, comparison, and static UI."""
        if not self._check_rate_limit():
            return

        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": "urban-ai-quality-assistant"})
            return
        if path == "/api/stations":
            self._send_json(HTTPStatus.OK, {"stations": build_stations_summary()})
            return
        if path == "/api/compare":
            self._send_json(HTTPStatus.OK, {"ranked_stations": get_ranked_stations()})
            return

        self._send_static(path)

    def do_POST(self) -> None:  # noqa: N802
        """Handle POST requests for AQI analysis and AI assistant queries."""
        if not self._check_rate_limit():
            return

        path = urlparse(self.path).path
        try:
            body = self._read_json_body()
            if path == "/api/analyze":
                self._handle_analyze(body)
                return
            if path == "/api/ask":
                self._handle_ask(body)
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found."})
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance."""
    return ThreadingHTTPServer((host, port), UrbanAssistantHandler)


logger = logging.getLogger(__name__)


def run_server(host: str = "127.0.0.1", port: int = 8000) -> Tuple[str, int]:
    """Start the HTTP server and block until interrupted."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    server = create_server(host=host, port=port)
    actual_host, actual_port = server.server_address[:2]
    logger.info("Urban AI Quality Assistant running at http://%s:%s", actual_host, actual_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down Urban AI Quality Assistant...")
    finally:
        server.server_close()
    return str(actual_host), int(actual_port)

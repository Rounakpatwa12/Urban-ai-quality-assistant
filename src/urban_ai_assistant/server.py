"""Secure, lightweight HTTP server and REST API for Urban AI Quality Assistant."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from .aqi import analyze_pollutants
from .assistant import URBAN_STATIONS, answer_urban_query, forecast_pm25, generate_recommendations
from .security import (
    MAX_REQUEST_BODY_BYTES,
    RateLimiter,
    security_headers,
    validate_profile,
    validate_readings_payload,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


class UrbanAssistantHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static UI assets and JSON API endpoints."""

    rate_limiter = RateLimiter(max_requests=120, window_seconds=60.0)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Emit concise server logs without leaking sensitive payloads."""
        super().log_message(format, *args)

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

        # Prevent directory traversal outside STATIC_DIR
        if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Access denied."})
            return

        if not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Resource not found."})
            return

        content_type, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        for header_name, header_val in security_headers(is_api=False).items():
            self.send_header(header_name, header_val)
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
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

    def do_GET(self) -> None:  # noqa: N802
        """Handle GET requests for health, stations, and static frontend files."""
        if not self._check_rate_limit():
            return

        parsed_url = urlparse(self.path)
        path = parsed_url.path

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": "urban-ai-quality-assistant"})
            return

        if path == "/api/stations":
            stations_summary = []
            for station_id, info in URBAN_STATIONS.items():
                readings = dict(info["readings"])  # type: ignore[arg-type]
                analysis = analyze_pollutants(readings)
                history = list(info["hourly_pm25_history"])  # type: ignore[arg-type]
                forecast = forecast_pm25(history, steps_ahead=3)
                stations_summary.append(
                    {
                        "id": station_id,
                        "name": info["name"],
                        "zone": info["zone"],
                        "traffic_index": info["traffic_index"],
                        "green_cover_pct": info["green_cover_pct"],
                        "readings": readings,
                        "hourly_pm25_history": history,
                        "analysis": analysis,
                        "forecast": forecast,
                        "recommendations": generate_recommendations(analysis, forecast=forecast),
                    }
                )
            self._send_json(HTTPStatus.OK, {"stations": stations_summary})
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
                readings = validate_readings_payload(body.get("readings"))
                profile = validate_profile(body.get("profile"))
                analysis = analyze_pollutants(readings)
                recommendations = generate_recommendations(analysis, profile=profile)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "analysis": analysis,
                        "recommendations": recommendations,
                    },
                )
                return

            if path == "/api/ask":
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
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "API endpoint not found."})
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance."""
    return ThreadingHTTPServer((host, port), UrbanAssistantHandler)


def run_server(host: str = "127.0.0.1", port: int = 8000) -> Tuple[str, int]:
    """Start the HTTP server and block until interrupted."""
    server = create_server(host=host, port=port)
    actual_host, actual_port = server.server_address[:2]
    print(f"Urban AI Quality Assistant running at http://{actual_host}:{actual_port}")
    print("Press Ctrl+C to stop the server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Urban AI Quality Assistant...")
    finally:
        server.server_close()
    return str(actual_host), int(actual_port)

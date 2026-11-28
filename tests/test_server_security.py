"""Integration and security tests for the HTTP request handler and REST API."""

import io
import json
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urban_ai_assistant.security import RateLimiter, validate_json_content_type, validate_readings_payload
from urban_ai_assistant.server import UrbanAssistantHandler


class _DummySocket:
    """In-memory socket replacement for testing BaseHTTPRequestHandler without TCP ports."""

    def __init__(self, raw_request: bytes) -> None:
        self._rfile = io.BytesIO(raw_request)
        self._wfile = io.BytesIO()

    def makefile(self, mode: str, *args: Any, **kwargs: Any) -> io.BytesIO:
        return self._rfile if "r" in mode else self._wfile

    def sendall(self, data: bytes) -> None:
        self._wfile.write(data)

    @property
    def raw_response(self) -> bytes:
        return self._wfile.getvalue()


def _dispatch_request(
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    content_type: str = "application/json",
    client_ip: str = "127.0.0.1",
) -> Tuple[int, Dict[str, str], bytes]:
    """Dispatch an HTTP request directly through UrbanAssistantHandler."""
    payload = json.dumps(body).encode("utf-8") if body is not None else b""
    headers = [f"{method} {path} HTTP/1.1", "Host: localhost"]
    if body is not None:
        headers.append(f"Content-Type: {content_type}")
        headers.append(f"Content-Length: {len(payload)}")
    raw_http = ("\r\n".join(headers) + "\r\n\r\n").encode("utf-8") + payload

    sock = _DummySocket(raw_http)

    class _TestableHandler(UrbanAssistantHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

    _TestableHandler(sock, (client_ip, 12345), None)
    raw_resp = sock.raw_response
    head, resp_body = raw_resp.split(b"\r\n\r\n", 1)
    lines = head.decode("utf-8").split("\r\n")
    status_code = int(lines[0].split(" ")[1])
    resp_headers = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            resp_headers[k.strip()] = v.strip()
    return status_code, resp_headers, resp_body


class TestServerAndSecurity(unittest.TestCase):
    def setUp(self) -> None:
        UrbanAssistantHandler.rate_limiter = RateLimiter(max_requests=120, window_seconds=60.0)

    def test_health_endpoint_and_security_headers(self) -> None:
        status, headers, body = _dispatch_request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("Cross-Origin-Opener-Policy"), "same-origin")
        self.assertEqual(headers.get("X-Permitted-Cross-Domain-Policies"), "none")
        self.assertEqual(json.loads(body.decode("utf-8"))["status"], "ok")

    def test_stations_and_compare_endpoints(self) -> None:
        status, _, body = _dispatch_request("GET", "/api/stations")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertGreaterEqual(len(data["stations"]), 4)

        cmp_status, _, cmp_body = _dispatch_request("GET", "/api/compare")
        self.assertEqual(cmp_status, 200)
        ranked = json.loads(cmp_body.decode("utf-8"))["ranked_stations"]
        aqis = [item["analysis"]["overall_aqi"] for item in ranked]
        self.assertEqual(aqis, sorted(aqis))

    def test_static_index_served(self) -> None:
        status, headers, body = _dispatch_request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        self.assertIn(b"Urban AI Quality Assistant", body)

    def test_analyze_and_ask_endpoints(self) -> None:
        status, _, body = _dispatch_request(
            "POST",
            "/api/analyze",
            {"readings": {"pm25": 12.5, "no2": 20.0}, "profile": "commuter"},
        )
        self.assertEqual(status, 200)
        self.assertIn("overall_aqi", json.loads(body.decode("utf-8"))["analysis"])

        ask_status, _, ask_body = _dispatch_request(
            "POST",
            "/api/ask",
            {"question": "What is the forecast?", "station_id": "downtown-metro"},
        )
        self.assertEqual(ask_status, 200)
        self.assertIn("Short-Term Air Quality Forecast", json.loads(ask_body.decode("utf-8"))["headline"])

    def test_rejects_invalid_content_type_readings_and_traversal(self) -> None:
        with self.assertRaises(ValueError):
            validate_readings_payload({"pm25": -5})
        with self.assertRaises(ValueError):
            validate_json_content_type("text/plain")

        ct_status, _, _ = _dispatch_request(
            "POST",
            "/api/analyze",
            {"readings": {"pm25": 10}},
            content_type="text/plain",
        )
        self.assertEqual(ct_status, 400)

        bad_status, _, _ = _dispatch_request("POST", "/api/analyze", {"readings": {"pm25": -10}})
        self.assertEqual(bad_status, 400)

        trav_status, _, _ = _dispatch_request("GET", "/../server.py")
        self.assertEqual(trav_status, 403)

    def test_rate_limiter(self) -> None:
        limiter = RateLimiter(max_requests=2, window_seconds=60.0)
        self.assertTrue(limiter.allow("127.0.0.1"))
        self.assertTrue(limiter.allow("127.0.0.1"))
        self.assertFalse(limiter.allow("127.0.0.1"))


if __name__ == "__main__":
    unittest.main()

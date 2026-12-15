import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from broadcast.fonnte import FonnteClient, _default_transport


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text="", json_error=False, headers=None):
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self._json_error = json_error
        self.headers = headers or {}

    def json(self):
        if self._json_error:
            raise ValueError("not json")
        return self._payload


def make_client(response=None, error=None, captured=None):
    def transport(url, headers, data, timeout):
        if captured is not None:
            captured.update(url=url, headers=headers, data=data, timeout=timeout)
        if error is not None:
            raise error
        return response

    return FonnteClient("TESTTOKEN", timeout=7, transport=transport)


class FonnteClientTest(unittest.TestCase):
    def test_success_sends_token_header(self):
        captured = {}
        client = make_client(FakeResponse(200, {"id": "x", "status": True}), captured=captured)
        outcome = client.send("6281234567890", "halo")
        self.assertTrue(outcome.ok)
        self.assertEqual(captured["headers"]["Authorization"], "TESTTOKEN")
        self.assertEqual(captured["data"]["target"], "6281234567890")
        self.assertEqual(captured["timeout"], 7)

    def test_status_false_is_failure_not_retryable(self):
        client = make_client(FakeResponse(200, {"status": False, "message": "quota habis"}))
        outcome = client.send("6281234567890", "halo")
        self.assertFalse(outcome.ok)
        self.assertFalse(outcome.retryable)
        self.assertIn("quota habis", outcome.detail)

    def test_http_500_is_retryable(self):
        client = make_client(FakeResponse(500, {"status": False, "message": "boom"}))
        outcome = client.send("6281234567890", "halo")
        self.assertFalse(outcome.ok)
        self.assertTrue(outcome.retryable)

    def test_http_400_is_not_retryable(self):
        client = make_client(FakeResponse(400, {"status": False, "message": "bad"}))
        self.assertFalse(client.send("6281234567890", "halo").retryable)

    def test_network_error_is_retryable_and_hides_token(self):
        client = make_client(error=ConnectionError("refused for token TESTTOKEN"))
        outcome = client.send("6281234567890", "halo")
        self.assertFalse(outcome.ok)
        self.assertTrue(outcome.retryable)
        self.assertNotIn("TESTTOKEN", outcome.detail)
        self.assertIn("[redacted]", outcome.detail)

    def test_control_characters_stripped_from_detail(self):
        client = make_client(FakeResponse(200, {"status": True, "message": "ok\x1b[31m red"}))
        outcome = client.send("6281234567890", "halo")
        self.assertTrue(outcome.ok)
        self.assertNotIn("\x1b", outcome.detail)

    def test_detail_truncated(self):
        client = make_client(FakeResponse(500, {"status": False, "message": "x" * 5000}))
        outcome = client.send("6281234567890", "halo")
        self.assertLessEqual(len(outcome.detail), 200)

    def test_http_429_is_retryable(self):
        client = make_client(FakeResponse(429, {"status": False, "message": "slow down"}))
        self.assertTrue(client.send("6281234567890", "halo").retryable)

    def test_retry_after_header_is_parsed(self):
        response = FakeResponse(
            429, {"status": False, "message": "slow"}, headers={"Retry-After": "7"}
        )
        outcome = make_client(response).send("6281234567890", "halo")
        self.assertEqual(outcome.retry_after, 7.0)

    def test_retry_after_garbage_or_huge_is_ignored(self):
        for value in ["soon", "-5", "0", "99999"]:
            with self.subTest(value=value):
                response = FakeResponse(
                    429, {"status": False}, headers={"Retry-After": value}
                )
                self.assertIsNone(make_client(response).send("6281234567890", "halo").retry_after)

    def test_non_dict_payload_fails_safely(self):
        client = make_client(FakeResponse(200, ["unexpected"]))
        outcome = client.send("6281234567890", "halo")
        self.assertFalse(outcome.ok)

    def test_http_408_is_retryable(self):
        client = make_client(FakeResponse(408, {"status": False, "message": "timeout"}))
        self.assertTrue(client.send("6281234567890", "halo").retryable)

    def test_any_2xx_with_status_true_is_success(self):
        client = make_client(FakeResponse(201, {"status": True, "message": "queued"}))
        self.assertTrue(client.send("6281234567890", "halo").ok)

    def test_transport_returning_none_fails_safely(self):
        client = make_client(None)
        outcome = client.send("6281234567890", "halo")
        self.assertFalse(outcome.ok)

    def test_response_whose_text_raises_fails_safely(self):
        class HostileResponse:
            status_code = 500

            def json(self):
                raise ValueError("not json")

            @property
            def text(self):
                raise RuntimeError("boom")

        outcome = make_client(HostileResponse()).send("6281234567890", "halo")
        self.assertFalse(outcome.ok)
        self.assertTrue(outcome.retryable)

    def test_non_json_response_fails_safely(self):
        client = make_client(FakeResponse(200, text="<html>nope</html>", json_error=True))
        outcome = client.send("6281234567890", "halo")
        self.assertFalse(outcome.ok)
        self.assertIn("non-JSON", outcome.detail)

    def test_empty_token_rejected(self):
        with self.assertRaises(ValueError):
            FonnteClient("  ")


class LocalServerHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.server.last_request = {
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "body": self.rfile.read(length),
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status": true, "id": "abc"}')

    def log_message(self, *args):
        pass


class DefaultTransportIntegrationTest(unittest.TestCase):
    """Exercise the real requests transport against a local HTTP server."""

    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), LocalServerHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def test_posts_form_data_with_headers(self):
        url = f"http://127.0.0.1:{self.server.server_port}/send"
        response = _default_transport(
            url,
            headers={"Authorization": "T"},
            data={"target": "6281234567890", "message": "hi there"},
            timeout=5,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["status"], True)
        request = self.server.last_request
        self.assertEqual(request["path"], "/send")
        self.assertEqual(request["auth"], "T")
        self.assertEqual(request["body"], b"target=6281234567890&message=hi+there")


if __name__ == "__main__":
    unittest.main()

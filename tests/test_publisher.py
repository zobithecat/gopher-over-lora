import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from gopher_lora.publisher import publish_event
from gopher_lora.webhook import verify_request


SECRET = b"p" * 32


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        verify_request(SECRET, self.headers, body)
        event = json.loads(body)
        assert self.headers["X-Agopher-Idempotency-Key"] == event["event_id"]
        response = b'{"ok":true,"queued_frames":1}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, fmt, *args):
        pass


class PublisherTests(unittest.TestCase):
    def test_publish_signed_event(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.handle_request, daemon=True)
            thread.start()
            result = publish_event(
                f"http://127.0.0.1:{server.server_address[1]}/v1/gopher-update",
                SECRET,
                {"event_id": "evt_test", "title": "테스트"},
            )
            thread.join(timeout=2)
        self.assertEqual(result["queued_frames"], 1)


if __name__ == "__main__":
    unittest.main()


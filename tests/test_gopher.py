import socketserver
import threading
import unittest

from gopher_lora.gopher import fetch_item, parse_menu


PAYLOAD = (
    "iNews\t\texample.test\t7070\r\n"
    "0Story\t/news/topic/story\texample.test\t7070\r\n"
).encode("utf-8")


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        selector = self.rfile.readline()
        if selector == b"/news/now\r\n":
            self.wfile.write(PAYLOAD + b".\r\n")


class GopherTests(unittest.TestCase):
    def test_fetch_and_parse_menu(self):
        with socketserver.TCPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.handle_request, daemon=True)
            thread.start()
            payload = fetch_item("127.0.0.1", server.server_address[1], "/news/now")
            thread.join(timeout=2)
        self.assertEqual(payload, PAYLOAD)
        items = parse_menu(payload)
        self.assertEqual(items[1].item_type, "0")
        self.assertEqual(items[1].selector, "/news/topic/story")


if __name__ == "__main__":
    unittest.main()


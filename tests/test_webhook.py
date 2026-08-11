import unittest

from gopher_lora.webhook import canonical_json, signed_headers, verify_request


class WebhookTests(unittest.TestCase):
    def test_signature_verifies(self):
        secret = b"s" * 32
        body = canonical_json({"title": "한글", "revision": "abc"})
        headers = signed_headers(secret, "evt_1", body, timestamp=1_700_000_000)
        verify_request(secret, headers, body, now=1_700_000_001)

    def test_tamper_rejected(self):
        secret = b"s" * 32
        body = canonical_json({"ok": True})
        headers = signed_headers(secret, "evt_1", body, timestamp=1_700_000_000)
        with self.assertRaises(ValueError):
            verify_request(secret, headers, body + b"x", now=1_700_000_001)

    def test_old_timestamp_rejected(self):
        secret = b"s" * 32
        body = canonical_json({"ok": True})
        headers = signed_headers(secret, "evt_1", body, timestamp=1_700_000_000)
        with self.assertRaises(ValueError):
            verify_request(secret, headers, body, now=1_700_001_000)


if __name__ == "__main__":
    unittest.main()


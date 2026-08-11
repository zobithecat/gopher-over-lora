import tempfile
import unittest
from pathlib import Path

from gopher_lora.edge_server import Store, validate_event


REVISION = "b" * 64


def sample_event():
    return {
        "schema": "agopher.edge.v1",
        "event_id": "evt_" + REVISION,
        "event": "gopher.revision.updated",
        "generated_at": "2026-08-11T16:00:00+09:00",
        "revision": REVISION,
        "digest": "1234",
        "upstream": {
            "host": "example.test",
            "port": 7070,
            "selector": "/news/now",
            "item_type": "1",
        },
        "headlines": [
            {
                "art_id": "ABC123",
                "selector": "/news/topic/example",
                "category": "사회",
                "importance": 5,
                "ts_delta": 0,
                "title": "테스트 뉴스",
            }
        ],
    }


class EdgeStoreTests(unittest.TestCase):
    def test_enqueue_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "edge.sqlite3")
            event = validate_event(sample_event())
            duplicate, queued = store.enqueue(event)
            self.assertFalse(duplicate)
            self.assertEqual(queued, 2)
            duplicate, queued = store.enqueue(event)
            self.assertTrue(duplicate)
            self.assertEqual(queued, 0)
            pending = store.pending(10)
            self.assertEqual(len(pending), 2)
            self.assertTrue(store.ack(pending[0]["id"]))
            self.assertEqual(len(store.pending(10)), 1)


if __name__ == "__main__":
    unittest.main()


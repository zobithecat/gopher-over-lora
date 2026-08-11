import unittest

from gopher_lora.protocol import (
    MAX_INNER_BYTES,
    build_frames,
    encode_ga,
    encode_gh,
    parse_inner,
    stable_art_id,
    wrap_relay,
)


REVISION = "a91f2c3d" + "0" * 56


class ProtocolTests(unittest.TestCase):
    def test_ga_round_trip(self):
        frame = encode_ga(REVISION, 3, "7b19")
        self.assertEqual(parse_inner(frame)["count"], 3)
        self.assertLessEqual(len(frame.encode()), MAX_INNER_BYTES)

    def test_gh_is_utf8_safe_and_emoji_free(self):
        frame = encode_gh(REVISION, "A7C21F", "국제", 9, 0, "속보 📰 " + "긴제목" * 20)
        frame.encode("utf-8").decode("utf-8")
        self.assertNotIn("📰", frame)
        self.assertLessEqual(len(frame.encode("utf-8")), MAX_INNER_BYTES)
        self.assertTrue(parse_inner(frame)["title"])

    def test_stable_art_id(self):
        self.assertEqual(stable_art_id("/news/topic/a"), stable_art_id("/news/topic/a"))
        self.assertEqual(len(stable_art_id("/news/topic/a")), 6)

    def test_build_and_wrap(self):
        event = {
            "revision": REVISION,
            "digest": "7b19",
            "headlines": [
                {
                    "selector": "/news/topic/a",
                    "category": "경제",
                    "importance": 7,
                    "ts_delta": 0,
                    "title": "수출 증가",
                }
            ],
        }
        frames = build_frames(event)
        self.assertEqual(len(frames), 2)
        self.assertTrue(wrap_relay("E00", 123, 3, frames[0]).startswith("R|E00|123|3|GA|"))


if __name__ == "__main__":
    unittest.main()


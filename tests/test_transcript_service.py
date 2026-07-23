import unittest

from backend.transcript_service import get_video_id


class GetVideoIdTests(unittest.TestCase):
    def test_watch_url(self):
        self.assertEqual(
            get_video_id("https://www.youtube.com/watch?v=abc123&t=30"),
            "abc123",
        )

    def test_short_url(self):
        self.assertEqual(get_video_id("https://youtu.be/abc123?si=test"), "abc123")

    def test_shorts_url(self):
        self.assertEqual(get_video_id("https://youtube.com/shorts/abc123"), "abc123")

    def test_embed_url(self):
        self.assertEqual(get_video_id("https://youtube.com/embed/abc123"), "abc123")

    def test_bare_video_id(self):
        self.assertEqual(get_video_id("abc123"), "abc123")


if __name__ == "__main__":
    unittest.main()

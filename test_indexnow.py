"""Offline IndexNow checks. All HTTP calls are mocked."""
import json
import unittest
from unittest.mock import patch
import indexnow as ix


class Notifications(unittest.TestCase):
    pages = {"/": "global", "/en-US/": "usa", "/fr-FR/": "france"}

    def test_selection(self):
        self.assertEqual(ix.changes(self.pages, self.pages), [])
        previous = {**self.pages, "/en-US/": "before expiry"}
        self.assertEqual(ix.changes(previous, self.pages), [ix.BASE + "/en-US/"])
        with self.assertRaises(ValueError):
            ix.changes({}, {"/../outside/": "no"})

    @patch("indexnow.report")
    @patch("indexnow.urlopen")
    @patch("indexnow.read")
    def test_submission(self, read, post, report):
        read.side_effect = lambda path: json.dumps(self.pages).encode() if path == "versions.json" else ix.KEY.encode()
        ix.submit([], self.pages)
        post.assert_not_called()
        urls = [ix.BASE + "/"]
        for status in [200, 202]:
            post.return_value.__enter__.return_value.status = status
            ix.submit(urls, self.pages)
            data = json.loads(post.call_args.args[0].data)
            self.assertEqual(data["urlList"], urls)
            self.assertEqual(data["keyLocation"], ix.BASE + "/" + ix.KEY + ".txt")
        self.assertEqual(post.call_count, 2)
        for invalid in [urls * 2, ["https://example.org/"]]:
            with self.assertRaises(ValueError):
                ix.submit(invalid, self.pages)
        with patch("indexnow.time.sleep"):
            read.side_effect = lambda path: b"{}"
            with self.assertRaises(RuntimeError):
                ix.submit(urls, self.pages)
            read.side_effect = lambda path: json.dumps(self.pages).encode() if path == "versions.json" else b"bad"
            with self.assertRaises(RuntimeError):
                ix.submit(urls, self.pages)
        self.assertEqual(post.call_count, 2)


if __name__ == "__main__":
    unittest.main()

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("reader", Path(__file__).with_name("refresh-reader.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


class FeedCases(unittest.TestCase):
    def test_rss_dates_excerpt_and_deduplication(self):
        item = """
          <item><title>A &amp; B</title><link>https://example.com/post</link>
          <pubDate>Wed, 02 Dec 2026 10:00:00 +0100</pubDate>
          <description><![CDATA[<p>First</p><script>do not copy</script><p>Second</p>]]></description></item>
        """
        bad = "<item><title>Bad</title><link>javascript:alert(1)</link></item>"
        rows = reader.parse_feed(("<rss><channel>" + item * 2 + bad + "</channel></rss>").encode(), "https://example.com/feed")
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["title"], rows[0]["date"], rows[0]["summary"]), ("A & B", "2026-12-02T09:00:00+00:00", "First Second"))

    def test_atom_alternate_and_xml_base(self):
        body = b"""<feed xmlns="http://www.w3.org/2005/Atom" xml:base="/notes/"><entry>
          <title>New article</title><link rel="self" href="data.xml"/>
          <link rel="alternate" href="article"/><updated>2026-12-01T10:00:00Z</updated>
        </entry></feed>"""
        rows = reader.parse_feed(body, "https://example.com/atom.xml")
        self.assertEqual(rows[0]["url"], "https://example.com/notes/article")

    def test_rejects_non_feed_and_dtd(self):
        for body in (b"<html/>", b'<!DOCTYPE rss [<!ENTITY x "x">]><rss/>',
                     '<!DOCTYPE rss><rss/>'.encode("utf-16")):
            with self.assertRaises(ValueError):
                reader.parse_feed(body, "https://example.com/feed")

    def test_keeps_previous_entries_for_failed_source(self):
        src = {"id": "test", "name": "Test", "url": "https://example.com/feed"}
        with patch.object(reader, "build_opener", side_effect=TimeoutError):
            last = reader.refresh(src, {**src, "entries": [{"id": "saved"}]})
            missing = reader.refresh(src, None)
        self.assertEqual((last["state"], last["entries"]), ("stale", [{"id": "saved"}]))
        self.assertEqual((missing["state"], missing["entries"]), ("unavailable", []))


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Refresh the static Cocoweb reader using a trusted, repository-owned allowlist."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src/data/reader-sources.json"
SNAPSHOT = ROOT / "src/data/reader-snapshot.json"
MAX_BYTES = 2_500_000
LIMIT = 8
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"


def web_url(value, base=""):
    try:
        value = urljoin(base, value.strip())
        p = urlsplit(value)
        if p.scheme in ("https", "http") and p.hostname and not (p.username or p.password):
            return value
    except ValueError:
        pass
    return None


class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urlsplit(req.full_url)
        new = urlsplit(newurl)
        if new.scheme != "https" or new.netloc.lower() != old.netloc.lower():
            raise ValueError("redirect leaves the configured HTTPS host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.skip += 1
        elif tag in {"p", "br", "li", "div", "section", "blockquote"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template"} and self.skip:
            self.skip -= 1
        elif tag in {"p", "li", "div", "section", "blockquote"}:
            self.parts.append(" ")

    def handle_data(self, text):
        if not self.skip:
            self.parts.append(text)


def excerpt(value, maximum=280):
    parser = PlainText()
    parser.feed(value)
    parser.close()
    line = " ".join("".join(parser.parts).split())
    return line if len(line) <= maximum else line[:maximum-1].rstrip() + "…"


def local(tag):
    return tag.rsplit("}", 1)[-1]


def elements(node, tag):
    return (e for e in node if local(e.tag) == tag)


def field(node, *tags):
    for tag in tags:
        e = next(elements(node, tag), None)
        if e is not None:
            value = " ".join(part.strip() for part in e.itertext() if part.strip())
            if value:
                return value
    return ""


def iso_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(value)
        except (ValueError, TypeError, OverflowError):
            return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()


def parse_feed(body, feed_url):
    # Reject DTD/entity declarations even in UTF-16/32 before parsing untrusted XML.
    if len(body) > MAX_BYTES or re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", body.replace(b"\0", b""), re.I):
        raise ValueError("feed is too large or contains unsupported XML declarations")
    root = ET.fromstring(body)
    base = urljoin(feed_url, root.get(XML_BASE, ""))
    if local(root.tag) == "feed":
        container, tag = root, "entry"
    elif local(root.tag) == "rss":
        container, tag = next(elements(root, "channel")), "item"
    elif local(root.tag).lower() == "rdf":
        container, tag = root, "item"
    else:
        raise ValueError("expected RSS or Atom")
    if container is not root:
        base = urljoin(base, container.get(XML_BASE, ""))
    valid = {}
    for entry in elements(container, tag):
        entry_base = urljoin(base, entry.get(XML_BASE, ""))
        href = None
        for link in elements(entry, "link"):
            if link.get("rel", "alternate") != "alternate":
                continue
            href = web_url(link.get("href") or link.text or "", urljoin(entry_base, link.get(XML_BASE, "")))
            if href:
                break
        title = excerpt(field(entry, "title"), 240)
        if not title or not href:
            continue
        key = hashlib.sha256(href.encode()).hexdigest()[:24]
        date = iso_date(field(entry, "published", "pubDate", "issued", "date", "updated"))
        valid.setdefault(key, {"id": key, "title": title, "url": href, "date": date,
                               "summary": excerpt(field(entry, "summary", "description", "content", "encoded"))})
    return sorted(valid.values(), key=lambda item: item["date"] or "", reverse=True)[:LIMIT]


def refresh(source, previous):
    try:
        url = source["url"]
        if not web_url(url) or urlsplit(url).scheme != "https":
            raise ValueError("configured feed must use HTTPS")
        headers = {"User-Agent": "Cocoweb RSS Reader/1.0 (+https://cocoweb.fr)",
                   "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.1"}
        with build_opener(SameOriginRedirect()).open(Request(url, headers=headers), timeout=12) as result:
            contents = result.read(MAX_BYTES + 1)
            entries = parse_feed(contents, result.geturl())
        return {**source, "state": "ok", "entries": entries}
    except Exception as error:
        print(f'{source["id"]}: {error}', file=sys.stderr)
        keep = previous if previous and previous.get("url") == source["url"] else {}
        return {**source, "state": "stale" if keep.get("entries") else "unavailable",
                "entries": keep.get("entries", [])}


def main():
    source_list = json.loads(CONFIG.read_text(encoding="utf-8"))
    ids = [source["id"] for source in source_list]
    if not ids or len(ids) != len(set(ids)) or not all(re.fullmatch(r"[a-z0-9-]+", x) for x in ids):
        raise ValueError("reader sources must have unique slug IDs")
    previous = json.loads(SNAPSHOT.read_text(encoding="utf-8")) if SNAPSHOT.exists() else {"sources": []}
    by_id = {source["id"]: source for source in previous["sources"]}
    with ThreadPoolExecutor(max_workers=6) as pool:
        result = list(pool.map(lambda source: refresh(source, by_id.get(source["id"])), source_list))
    fresh = sum(source["state"] == "ok" for source in result)
    if not fresh:
        print("No feeds refreshed; kept the previous snapshot unchanged.", file=sys.stderr)
        return 1
    snapshot = {"generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sources": result}
    temp = SNAPSHOT.with_suffix(".tmp")
    temp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(SNAPSHOT)
    print(f"Refreshed {fresh}/{len(result)} feeds; {sum(len(s['entries']) for s in result)} entries.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

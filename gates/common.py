"""Shared helpers for build gates. Stdlib only."""
from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


class PageInfo(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.ids = set()
        self.headings = []
        self.images = []
        self.forms = []
        self.html_attrs = {}
        self.title = ""
        self.meta_descriptions = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        self.tags.append((tag, attrs_dict))
        if "id" in attrs_dict:
            self.ids.add(attrs_dict["id"])
        if tag == "html":
            self.html_attrs = attrs_dict
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append((tag, attrs_dict))
        if tag == "img":
            self.images.append(attrs_dict)
        if tag == "form":
            self.forms.append(attrs_dict)
        if tag == "title":
            self._in_title = True
        if tag == "meta" and attrs_dict.get("name", "").lower() == "description":
            self.meta_descriptions.append(attrs_dict.get("content", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse_html(path: Path) -> PageInfo:
    parser = PageInfo()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def html_files(dist: Path) -> list[Path]:
    return sorted(dist.rglob("*.html"))


def load_manifest(dist: Path) -> list[dict]:
    return json.loads((dist / "build-manifest.json").read_text(encoding="utf-8"))


def url_output_path(dist: Path, url: str) -> Path:
    clean = urlsplit(url).path
    if clean == "/":
        return dist / "index.html"
    if clean.endswith(".html") or Path(clean).suffix:
        return dist / clean.lstrip("/")
    return dist / clean.strip("/") / "index.html"


def is_internal_url(value: str) -> bool:
    return value.startswith("/") and not value.startswith("//")


def split_anchor(value: str) -> tuple[str, str]:
    if "#" in value:
        path, frag = value.split("#", 1)
    else:
        path, frag = value, ""
    path = path.split("?", 1)[0]
    if path != "/" and path.endswith("/") is False and "." not in Path(path).name:
        path += "/"
    return path or "/", frag


def attrs_href_src(tag: str, attrs: dict) -> list[str]:
    values = []
    for key in ("href", "src", "srcset"):
        value = attrs.get(key, "")
        if value:
            values.append(value.split()[0] if key == "srcset" else value)
    return values

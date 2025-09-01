from __future__ import annotations

from typing import Dict

import bleach


ALLOWED_TAGS = bleach.sanitizer.ALLOWED_TAGS.union({
    "p",
    "div",
    "span",
    "br",
    "img",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "blockquote",
})

ALLOWED_ATTRS = {
    **bleach.sanitizer.ALLOWED_ATTRIBUTES,
    "img": ["src", "alt", "title", "width", "height"],
    "a": ["href", "title", "name", "target", "rel"],
    "table": ["border", "cellpadding", "cellspacing"],
}

ALLOWED_PROTOCOLS = set(bleach.sanitizer.ALLOWED_PROTOCOLS).union({"cid"})


def sanitize_html(html: str) -> str:
    return bleach.clean(
        html or "",
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=False,
    )


def rewrite_cid_links(html: str, cid_map: Dict[str, str]) -> str:
    """Replace cid:contentId references with provided URLs (cid_map)."""
    if not html or not cid_map:
        return html or ""
    out = html
    for cid, url in cid_map.items():
        out = out.replace(f"cid:{cid}", url)
    return out


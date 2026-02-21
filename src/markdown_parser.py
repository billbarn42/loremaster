import re
from pathlib import Path


WIKILINK_RE = re.compile(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]")
MARKDOWN_LINK_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)|\[([^\]]+)\]\(([^)]+)\)")


def find_wikilinks(text: str):
    return WIKILINK_RE.findall(text)


def find_links(text: str):
    # returns list of tuples (type, alt_or_text, url)
    results = []
    for m in MARKDOWN_LINK_RE.finditer(text):
        if m.group(1) is not None:
            results.append(('image', m.group(1), m.group(2)))
        else:
            results.append(('link', m.group(3), m.group(4)))
    return results


def is_local_path(url: str):
    p = Path(url)
    return not (p.is_absolute() or url.startswith('http://') or url.startswith('https://'))

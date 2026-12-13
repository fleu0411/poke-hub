"""Tiny non-blocking update check against the latest GitHub release."""
import json, re, urllib.request
from . import VERSION

API = "https://api.github.com/repos/fleu0411/poke-hub/releases/latest"


def parse(tag):
    nums = re.findall(r"\d+", str(tag or ""))[:3]
    return tuple(int(n) for n in nums) + (0,) * (3 - len(nums)) if nums else (0, 0, 0)


def is_newer(tag, current=VERSION): return parse(tag) > parse(current)


def check(fetch=None, timeout=4, current=VERSION):
    """-> (tag, url) when a newer release exists, else None. Never raises (offline / rate-limited = None)."""
    try:
        fetch = fetch or (lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "PokeHub", "Accept": "application/vnd.github+json"}), timeout=timeout).read()))
        d = fetch(API); tag = d.get("tag_name")
        if tag and not d.get("draft") and not d.get("prerelease") and is_newer(tag, current):
            return tag, d.get("html_url") or "https://github.com/fleu0411/poke-hub/releases/latest"
    except Exception:
        pass
    return None

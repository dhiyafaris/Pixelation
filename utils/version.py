"""
Pixelation's version, author and GitHub update check.

Bump APP_VERSION for every release, and publish a GitHub Release whose tag
matches it (e.g. v2.0.0). The app compares its version with the newest
published Release to tell users when an update is available.
"""
import json
import re
import urllib.error
import urllib.request

APP_VERSION = "2.2.0"
AUTHOR = "dhiyafaris"
REPOSITORY = "dhiyafaris/Pixelation"
GITHUB_URL = f"https://github.com/{REPOSITORY}"
RELEASES_URL = f"{GITHUB_URL}/releases"
# Credit for the project Pixelation is forked from (see LICENSE).
ORIGINAL_NAME = "Weird Pixelator"
ORIGINAL_AUTHOR = "naked-on-the-bus"
ORIGINAL_URL = "https://github.com/naked-on-the-bus/Weird-Pixelator"
LATEST_RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
CHECK_INTERVAL_SECONDS = 24 * 60 * 60


class NoReleases(Exception):
    """The repository has no published release yet."""


def parse_version(text):
    """'v2.1' / '2.1.0' -> (2, 1, 0); None when there is no version number."""
    match = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(text or ""))
    if match is None:
        return None
    return tuple(int(part or 0) for part in match.groups())


def is_newer(candidate, current=APP_VERSION):
    new, old = parse_version(candidate), parse_version(current)
    return new is not None and old is not None and new > old


def is_release_url(url):
    """Only ever open release pages of this repository."""
    return isinstance(url, str) and url.startswith(RELEASES_URL)


def fetch_latest_release(timeout=6):
    """
    Return (tag, page_url) of the newest published release.
    Raises NoReleases, or OSError / ValueError when GitHub can't be reached.
    Blocking: call from a worker thread.
    """
    request = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "Pixelation-update-check"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise NoReleases() from exc
        raise
    tag = str(data.get("tag_name") or "")
    if parse_version(tag) is None:
        raise NoReleases()
    url = data.get("html_url")
    return tag, url if is_release_url(url) else RELEASES_URL

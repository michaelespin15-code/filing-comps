"""The only code that talks to SEC: a declared client, two requests a second at most, cached."""
import gzip
import json
import time
import urllib.request
from pathlib import Path

USER_AGENT = "filing-comps research client"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SECONDS_BETWEEN_REQUESTS = 0.6
_last_request = 0.0


def get_json(url, cache_dir):
    cached = Path(cache_dir) / (url.split("data.sec.gov/")[1].replace("/", "_") + ".gz")
    if not cached.exists():
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(gzip.compress(_download(url)))
    return json.loads(gzip.decompress(cached.read_bytes()))


def _download(url):
    global _last_request
    time.sleep(max(0.0, _last_request + SECONDS_BETWEEN_REQUESTS - time.monotonic()))
    _last_request = time.monotonic()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # A refusal raises and stops the run. There is deliberately no retry.
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()

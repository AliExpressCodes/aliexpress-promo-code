"""Compare published page hashes, then notify only after verifying the deployment."""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

BASE = "https://aliexpresscodes.github.io/aliexpress-promo-code"
HOST = "aliexpresscodes.github.io"
KEY = Path("indexnow-key.txt").read_text().strip()
QUEUE = Path("changed.json")
MANIFEST = Path("_site/versions.json")


def report(message):
    print(message)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
            print(message, file=out)


def read(path):
    url = f"{BASE}/{path}?check={time.time_ns()}"
    with urlopen(url, timeout=15) as response:
        return response.read()


def changes(old, current):
    urls = []
    for path, digest in current.items():
        if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*", path):
            raise ValueError("Invalid page path")
        if old.get(path) != digest:
            urls.append(BASE + path)
    return urls


def verify(current):
    for attempt in range(5):
        try:
            if (json.loads(read("versions.json")) == current
                    and read(KEY + ".txt").decode().strip() == KEY):
                return
        except (URLError, TimeoutError, ValueError):
            pass
        if attempt < 4:
            time.sleep(5)
    raise RuntimeError("Live versions.json or IndexNow key does not match the build")


def submit(urls, current):
    allowed = set(changes({}, current))
    if not set(urls) <= allowed or len(set(urls)) != len(urls):
        raise ValueError("Unexpected or repeated page URL")
    verify(current)
    report(f"Verified {len(current)} page versions and the project key.")
    if not urls:
        report("No changed pages. No IndexNow submission.")
        return
    payload = dict(host=HOST, key=KEY, keyLocation=f"{BASE}/{KEY}.txt", urlList=urls)
    req = Request("https://api.indexnow.org/indexnow", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json; charset=utf-8"})
    with urlopen(req, timeout=25) as response:
        if response.status not in (200, 202):
            raise RuntimeError(f"Unexpected HTTP {response.status}")
        result = "key validated" if response.status == 200 else "key validation pending"
        report(f"IndexNow HTTP {response.status} ({result}), {len(urls)} URLs submitted.")
        for url in urls:
            report("- " + url)


def main(command):
    if os.environ["SITE_URL"].rstrip("/").lower() != BASE:
        raise ValueError("Unexpected Pages URL")
    current = json.loads(MANIFEST.read_text())
    if command == "compare":
        old = json.loads(read("versions.json"))
        urls = changes(old, current)
        QUEUE.write_text(json.dumps(urls))
        print(len(urls), "changed pages")
    elif command == "send":
        submit(json.loads(QUEUE.read_text()), current)
    else:
        raise ValueError("Expected compare or send")


if __name__ == "__main__":
    main(sys.argv[1])

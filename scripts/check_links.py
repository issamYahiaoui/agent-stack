"""`make links`: every external playground link in site/projects.json answers 200."""

import sys
import time

import httpx

import index_page

ATTEMPTS = 3


def alive(url: str) -> bool:
    for attempt in range(ATTEMPTS):
        try:
            if httpx.get(url, follow_redirects=True, timeout=20).status_code == 200:
                return True
        except httpx.HTTPError as error:
            print(f"links: {url}: {error!r}", file=sys.stderr)
        time.sleep(2 * attempt)
    return False


if __name__ == "__main__":
    links = [link for p in index_page.load() if (link := p["try"]) and link.startswith("https://")]
    dead = [link for link in links if not alive(link)]
    print(f"links: {len(links) - len(dead)} of {len(links)} playgrounds are up")
    sys.exit("\n".join(["links: dead:", *dead]) if dead else 0)

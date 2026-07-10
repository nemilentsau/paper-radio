#!/usr/bin/env python3
"""Sample arXiv list-page ID pull for one category/date."""

import argparse
import json
from datetime import date
from html.parser import HTMLParser
from urllib.request import Request, urlopen

ARXIV_LIST_URL = "https://arxiv.org/list/{category}/recent?show={show}"
USER_AGENT = "paper-radio/0.1 (mailto:local@example.invalid)"


def arxiv_date_heading(target_date: str) -> str:
    parsed = date.fromisoformat(target_date)
    return f"{parsed:%a}, {parsed.day} {parsed:%b %Y}"


class ArxivListParser(HTMLParser):
    def __init__(self, target_date: str) -> None:
        super().__init__()
        self.target_heading = arxiv_date_heading(target_date)
        self.in_heading = False
        self.heading_text_parts: list[str] = []
        self.in_target_section = False
        self.ids: list[str] = []
        self._seen: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "h3":
            self.in_heading = True
            self.heading_text_parts = []
            self.in_target_section = False
            return

        if tag != "a" or not self.in_target_section:
            return

        attrs_by_name = dict(attrs)
        href = attrs_by_name.get("href")
        if not href or not href.startswith("/abs/"):
            return

        source_id = href.removeprefix("/abs/").split("v", 1)[0]
        if source_id not in self._seen:
            self._seen.add(source_id)
            self.ids.append(source_id)

    def handle_data(self, data: str) -> None:
        if self.in_heading:
            self.heading_text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "h3" or not self.in_heading:
            return
        heading_text = " ".join("".join(self.heading_text_parts).split())
        self.in_target_section = heading_text.startswith(self.target_heading)
        self.in_heading = False


def fetch_category_ids(category: str, target_date: str, *, show: int, timeout_seconds: float) -> list[str]:
    if show <= 0:
        raise ValueError("show must be positive")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")

    url = ARXIV_LIST_URL.format(category=category, show=show)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout_seconds) as response:
        html = response.read().decode("utf-8")

    parser = ArxivListParser(target_date)
    parser.feed(html)
    return parser.ids


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--category", default="cs.LG", help="arXiv category, e.g. cs.LG")
    parser.add_argument("--date", default="2026-05-26", help="Submitted/list date as YYYY-MM-DD")
    parser.add_argument("--show", type=int, default=1000, help="Number of recent list entries to request")
    parser.add_argument("--timeout-seconds", type=float, default=90.0, help="HTTP socket timeout")
    parser.add_argument("--json", action="store_true", help="Print only a JSON array of source IDs")
    args = parser.parse_args()

    ids = fetch_category_ids(args.category, args.date, show=args.show, timeout_seconds=args.timeout_seconds)
    if args.json:
        print(json.dumps(ids, indent=2))
        return

    print(f"category={args.category}")
    print(f"date={args.date}")
    print(f"count={len(ids)}")
    for source_id in ids:
        print(source_id)


if __name__ == "__main__":
    main()

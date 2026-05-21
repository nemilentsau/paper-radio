from collections.abc import Iterable
from pathlib import Path

from paper_radio.episodes.history import find_episode_paper_usage
from paper_radio.records.papers import PaperRecord


def previously_processed_paper_ids(root: Path) -> set[str]:
    """Return paper IDs that already appear in prior episode manifests."""
    return set(find_episode_paper_usage(root))


def filter_previously_processed_papers(root: Path, papers: Iterable[PaperRecord]) -> list[PaperRecord]:
    processed_paper_ids = previously_processed_paper_ids(root)
    if not processed_paper_ids:
        return list(papers)
    return [paper for paper in papers if paper.paper_id not in processed_paper_ids]

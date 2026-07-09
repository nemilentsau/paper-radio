import re

VENUE_NAMES: tuple[str, ...] = (
    "NeurIPS",
    "ICML",
    "ICLR",
    "NAACL",
    "EMNLP",
    "COLING",
    "AISTATS",
    "COLM",
    "TMLR",
    "JMLR",
    "TACL",
    "CVPR",
    "ICCV",
    "ECCV",
    "AAAI",
    "IJCAI",
    "SIGIR",
    "CoRL",
    "ICRA",
    "IROS",
    "KDD",
    "ACL",
    "UAI",
    "RSS",
    "CHI",
    "Nature",
    "Science",
)
_ACCEPTANCE_MARKERS: tuple[str, ...] = (
    "accepted",
    "to appear",
    "camera-ready",
    "camera ready",
    "oral",
    "spotlight",
    "poster",
    "published in",
    "published at",
)


def parse_venue_acceptance(comment: str) -> str:
    text = " ".join(comment.split())
    if not text:
        return ""
    lowered = text.casefold()
    if not any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in _ACCEPTANCE_MARKERS):
        return ""
    for venue in VENUE_NAMES:
        match = re.search(rf"\b{re.escape(venue)}\b(?:[ '’]*(\d{{4}}))?", text)
        if match:
            year = match.group(1)
            return f"{venue} {year}" if year else venue
    return ""

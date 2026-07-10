import json
from dataclasses import dataclass, replace
from pathlib import Path

from paper_radio.records.papers import PaperRecord


@dataclass(frozen=True)
class TrustedOrg:
    name: str
    aliases: tuple[str, ...]
    email_domains: tuple[str, ...] = ()
    topic_groups: tuple[str, ...] = ()


def load_trusted_org_registry(
    root: Path,
    config_path: Path = Path("config/trusted-orgs.json"),
) -> tuple[str, tuple[TrustedOrg, ...]]:
    resolved_config_path = config_path if config_path.is_absolute() else root / config_path
    if not resolved_config_path.exists():
        return "", ()
    data = json.loads(resolved_config_path.read_text(encoding="utf-8"))
    default_topic_groups = tuple(str(group) for group in data.get("default_topic_groups", []))
    orgs = tuple(
        TrustedOrg(
            name=str(org["name"]),
            aliases=tuple(str(alias) for alias in org.get("aliases", [org["name"]])),
            email_domains=tuple(str(domain) for domain in org.get("email_domains", [])),
            topic_groups=tuple(str(group) for group in org.get("topic_groups", default_topic_groups)),
        )
        for org in data.get("trusted_orgs", [])
    )
    return str(data.get("registry_version", "")), orgs


def load_trusted_orgs(
    root: Path,
    config_path: Path = Path("config/trusted-orgs.json"),
) -> tuple[TrustedOrg, ...]:
    return load_trusted_org_registry(root, config_path)[1]


def match_trusted_orgs(
    affiliations: list[str] | tuple[str, ...],
    orgs: list[TrustedOrg] | tuple[TrustedOrg, ...],
) -> tuple[str, ...]:
    normalized_affiliations = [affiliation.casefold() for affiliation in affiliations]
    matches: list[str] = []
    for org in orgs:
        aliases = tuple(alias.casefold() for alias in org.aliases)
        if any(alias in affiliation for affiliation in normalized_affiliations for alias in aliases):
            matches.append(org.name)
    return tuple(dict.fromkeys(matches))


def _domain_matches(domain: str, org_domain: str) -> bool:
    return domain == org_domain or domain.endswith("." + org_domain)


def match_trusted_org_domains(
    email_domains: list[str] | tuple[str, ...],
    orgs: list[TrustedOrg] | tuple[TrustedOrg, ...],
) -> tuple[str, ...]:
    normalized_domains = [domain.casefold().strip() for domain in email_domains if domain.strip()]
    matches: list[str] = []
    for org in orgs:
        org_domains = tuple(domain.casefold() for domain in org.email_domains)
        if any(
            _domain_matches(domain, org_domain)
            for domain in normalized_domains
            for org_domain in org_domains
        ):
            matches.append(org.name)
    return tuple(dict.fromkeys(matches))


def annotate_trusted_orgs(
    paper: PaperRecord,
    orgs: list[TrustedOrg] | tuple[TrustedOrg, ...],
) -> PaperRecord:
    trusted_orgs = match_trusted_orgs(paper.author_affiliations, orgs)
    return replace(paper, trusted_orgs=trusted_orgs)

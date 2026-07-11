import logging
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class IsolatedCodexEnvironment:
    home: Path
    codex_home: Path
    environment: dict[str, str]


def _source_codex_home(environment: Mapping[str, str]) -> Path:
    explicit_codex_home = environment.get("CODEX_HOME")
    if explicit_codex_home:
        return Path(explicit_codex_home).expanduser()
    source_home = environment.get("HOME")
    if not source_home:
        raise RuntimeError("Cannot isolate Codex because HOME and CODEX_HOME are both unset")
    return Path(source_home).expanduser() / ".codex"


@contextmanager
def isolated_codex_environment(
    environ: Mapping[str, str] | None = None,
) -> Iterator[IsolatedCodexEnvironment]:
    source_environment = dict(os.environ if environ is None else environ)
    source_auth_path = _source_codex_home(source_environment) / "auth.json"
    try:
        resolved_source_auth = source_auth_path.resolve(strict=True)
    except OSError as error:
        raise RuntimeError(f"Codex authentication file is missing: {source_auth_path}") from error
    if not resolved_source_auth.is_file():
        raise RuntimeError(f"Codex authentication file is missing: {source_auth_path}")

    temporary_home = Path(tempfile.mkdtemp(prefix="paper-radio-codex-home-"))
    try:
        os.chmod(temporary_home, 0o700)
        temporary_codex_home = temporary_home / ".codex"
        temporary_codex_home.mkdir(mode=0o700)
        (temporary_codex_home / "auth.json").symlink_to(resolved_source_auth)
        isolated_environment = dict(source_environment)
        isolated_environment["HOME"] = str(temporary_home)
        isolated_environment["CODEX_HOME"] = str(temporary_codex_home)
        yield IsolatedCodexEnvironment(
            home=temporary_home,
            codex_home=temporary_codex_home,
            environment=isolated_environment,
        )
    finally:
        try:
            shutil.rmtree(temporary_home)
        except OSError as error:
            LOGGER.warning("Failed to remove isolated Codex home %s: %s", temporary_home, error)

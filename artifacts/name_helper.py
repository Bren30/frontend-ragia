from typing import Iterable, List, Optional


def make_name(
    project: str,
    environment: str,
    resource: str,
    parts: Optional[Iterable[str]] = None,
) -> str:
    """
    Build a consistent name using the pattern:
    {project}-{environment}-{resource}-{part1}-{part2}-...
    Empty/None parts are ignored.
    """

    suffix_parts: List[str] = []
    if parts:
        suffix_parts = [p for p in parts if p]

    tokens = [project, environment, resource] + suffix_parts
    normalized = [t.strip().lower() for t in tokens if t and t.strip()]
    return "-".join(normalized)

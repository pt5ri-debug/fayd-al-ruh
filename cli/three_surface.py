"""CLI for the three-surface concurrent runtime acceptance."""

from __future__ import annotations

from collections.abc import Sequence

from core.three_surface_acceptance import main as acceptance_main


def main(argv: Sequence[str] = ()) -> int:
    return acceptance_main(list(argv))


if __name__ == "__main__":
    raise SystemExit(main())

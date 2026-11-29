"""Nightly data health check (last step of .github/workflows/site.yml).

Exits with an error when results have stopped arriving, so the scheduled run turns
red and GitHub emails the repository owner. Prints what is wrong in Greek and English.

    python scripts/check_health.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src import config as cfg  # noqa: E402
from src.predict import override_problems  # noqa: E402
from src.web.build import overdue_fixtures  # noqa: E402


def main() -> int:
    overdue = overdue_fixtures()
    problems = override_problems()
    if problems:
        print(
            "ΠΡΟΣΟΧΗ: απουσίες/διορθώσεις με όνομα ομάδας που δεν υπάρχει, άρα δεν μετράνε.\n"
            "WARNING: overrides with an unknown team name are ignored:"
        )
        for problem in problems:
            print(f"  - {problem}")
    if not overdue:
        print("OK: no overdue results.")
        return 1 if problems else 0
    days = cfg.RESULTS_OVERDUE_DAYS
    print(
        f"ΠΡΟΣΟΧΗ: {len(overdue)} αγώνες έχουν παιχτεί πριν από πάνω από {days} μέρες "
        "και δεν έχει έρθει το αποτέλεσμά τους. Πιθανή αιτία: έληξε το κλειδί του "
        "RapidAPI ή άλλαξε το API. Ζητήστε από το Claude να το ελέγξει.\n"
        f"WARNING: {len(overdue)} games are more than {days} days old with no result "
        "(expired RapidAPI key or an API change?):"
    )
    for game in overdue:
        print(f"  - {game}")
    return 1


if __name__ == "__main__":
    sys.exit(main())

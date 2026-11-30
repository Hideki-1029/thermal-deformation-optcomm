"""Extract the current models, or build a new bus from the spec.

    python -m src.spacecraft_model extract-td --attach-only
    python -m src.spacecraft_model extract-femap
    python -m src.spacecraft_model extract-mapper --case 04
    python -m src.spacecraft_model build-structural
    python -m src.spacecraft_model import-structural
    python -m src.spacecraft_model build-thermal
"""

from __future__ import annotations

import argparse
import sys

from .femap.build_structural import main as structural_main
from .femap.import_structural import main as import_structural_main
from .femap.extract_femap import main as femap_main
from .femap.extract_mapper import main as mapper_main
from .td.build_thermal import main as thermal_main
from .td.extract_td import main as td_main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "extract-td",
            "extract-femap",
            "extract-mapper",
            "build-structural",
            "import-structural",
            "build-thermal",
        ),
    )
    args, rest = parser.parse_known_args(argv)
    if args.command == "extract-td":
        return td_main(rest)
    if args.command == "extract-femap":
        return femap_main(rest)
    if args.command == "extract-mapper":
        return mapper_main(rest)
    if args.command == "build-structural":
        return structural_main(rest)
    if args.command == "import-structural":
        return import_structural_main(rest)
    return thermal_main(rest)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

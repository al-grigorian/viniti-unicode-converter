from __future__ import annotations

import csv
import logging
from pathlib import Path

from viniti_unicode_converter.mapping import derive_diacritics_from_mapping, load_mapping

ROOT = Path(__file__).resolve().parents[1]
SRC_CSV = ROOT / "data" / "raw" / "ABC_CONVERT_UNICODE_VIEW1_normalized.csv"
DST_CSV = ROOT / "data" / "raw" / "ABC_DIACRITS.csv"

def main() -> None:
    logger = logging.getLogger("build_diacritics_csv")
    logger.addHandler(logging.NullHandler())

    mapping = load_mapping(SRC_CSV, logger=logger)
    diacritics = derive_diacritics_from_mapping(mapping, logger=logger)

    DST_CSV.parent.mkdir(parents=True, exist_ok=True)
    with DST_CSV.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["overlay_code", "fixed_code"], delimiter=";")
        writer.writeheader()
        for overlay_code in sorted(diacritics.overlay_to_fixed):
            writer.writerow(
                {
                    "overlay_code": overlay_code,
                    "fixed_code": diacritics.overlay_to_fixed[overlay_code],
                }
            )

    print(f"Written diacritics CSV to: {DST_CSV}")
    print(f"Entries: {len(diacritics.overlay_to_fixed)}")


if __name__ == "__main__":
    main()

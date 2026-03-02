from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from pathlib import Path

_DIACRITICS_SECOND_CHARS = frozenset({":", "-", ".", "3", "0", "4", "7", "6", "1", "2", "8", "E"})


@dataclass(slots=True, frozen=True)
class MappingTable:
    map: dict[str, str]
    max_key_len: int


@dataclass(slots=True, frozen=True)
class DiacriticsTable:
    """Таблица диакритов overlay_code → fixed_code и обратное отображение."""

    overlay_to_fixed: dict[str, str]
    fixed_to_overlay: dict[str, str]


def load_mapping(csv_path: Path, logger: logging.Logger) -> MappingTable:
    if not csv_path.exists():
        raise FileNotFoundError(f"Mapping CSV not found: {csv_path}")

    text = _read_text(csv_path)
    delimiter = _detect_delimiter(text)
    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)

    if reader.fieldnames is None:
        raise ValueError(f"Mapping CSV has no header: {csv_path}")

    required = {"symbol_str", "uni_code"}
    missing = required.difference(reader.fieldnames)
    if missing:
        raise ValueError(
            f"Mapping CSV must contain columns {sorted(required)}. Missing: {sorted(missing)}"
        )

    mapping: dict[str, str] = {}
    skipped_empty = 0
    skipped_invalid = 0
    invalid_row_examples: list[int] = []
    duplicate_count = 0
    duplicate_examples: list[str] = []
    for index, row in enumerate(reader, start=2):
        symbol = (row.get("symbol_str") or "").strip()
        uni_code = (row.get("uni_code") or "").strip()

        if not symbol or not uni_code:
            skipped_empty += 1
            continue

        if len(symbol) > 64 or ";" in symbol:
            skipped_invalid += 1
            if len(invalid_row_examples) < 5:
                invalid_row_examples.append(index)
            continue

        if symbol in mapping:
            duplicate_count += 1
            if len(duplicate_examples) < 5:
                duplicate_examples.append(symbol)
        mapping[symbol] = uni_code

    if not mapping:
        raise ValueError(f"Mapping table is empty after load: {csv_path}")

    if skipped_empty:
        logger.warning("Skipped mapping rows with empty symbol_str/uni_code: %s", skipped_empty)
    if duplicate_count:
        logger.warning(
            "Duplicate symbol_str rows: %s (examples: %s). Latest value kept.",
            duplicate_count,
            ", ".join(repr(item) for item in duplicate_examples),
        )
    if skipped_invalid:
        logger.warning(
            "Skipped malformed mapping rows: %s (example rows: %s)",
            skipped_invalid,
            ", ".join(str(item) for item in invalid_row_examples),
        )

    logger.info(
        "Loaded mapping entries: %s (skipped empty: %s, skipped malformed: %s), max key length: %s",
        len(mapping),
        skipped_empty,
        skipped_invalid,
        max(len(key) for key in mapping),
    )
    return MappingTable(map=mapping, max_key_len=max(len(key) for key in mapping))


def load_diacritics(csv_path: Path, logger: logging.Logger) -> DiacriticsTable:
    """Загрузка таблицы диакритов overlay_code → fixed_code из CSV.

    Ожидаются колонки: overlay_code, fixed_code.
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"Diacritics CSV not found: {csv_path}")

    text = _read_text(csv_path)
    delimiter = _detect_delimiter(text)
    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)

    if reader.fieldnames is None:
        raise ValueError(f"Diacritics CSV has no header: {csv_path}")

    required = {"overlay_code", "fixed_code"}
    missing = required.difference(reader.fieldnames)
    if missing:
        raise ValueError(
            f"Diacritics CSV must contain columns {sorted(required)}. Missing: {sorted(missing)}"
        )

    overlay_to_fixed: dict[str, str] = {}
    fixed_to_overlay: dict[str, str] = {}
    skipped_empty = 0
    duplicate_overlay = 0
    duplicate_fixed = 0

    for index, row in enumerate(reader, start=2):
        overlay = (row.get("overlay_code") or "").strip()
        fixed = (row.get("fixed_code") or "").strip()

        if not overlay or not fixed:
            skipped_empty += 1
            continue

        if overlay in overlay_to_fixed:
            duplicate_overlay += 1
        overlay_to_fixed[overlay] = fixed

        # Если одно и то же fixed_code встречается несколько раз,
        # оставляем первое значение, а остальные считаем дубликатами.
        if fixed in fixed_to_overlay:
            duplicate_fixed += 1
        else:
            fixed_to_overlay[fixed] = overlay

    if not overlay_to_fixed:
        raise ValueError(f"Diacritics table is empty after load: {csv_path}")

    logger.info(
        "Loaded diacritics entries: %s (skipped empty: %s, duplicate overlay: %s, duplicate fixed: %s)",
        len(overlay_to_fixed),
        skipped_empty,
        duplicate_overlay,
        duplicate_fixed,
    )
    return DiacriticsTable(overlay_to_fixed=overlay_to_fixed, fixed_to_overlay=fixed_to_overlay)


def derive_diacritics_from_mapping(mapping: MappingTable, logger: logging.Logger) -> DiacriticsTable:
    """Строит таблицу диакритов из основной mapping-таблицы.

    Логика повторяет серверную процедуру fill_ABC_DIACRITS:
    fixed_code вида "~:u" -> overlay_code вида "u~J:".
    """
    overlay_to_fixed: dict[str, str] = {}
    fixed_to_overlay: dict[str, str] = {}

    duplicate_overlay = 0
    duplicate_fixed = 0

    for fixed_code in mapping.map:
        if not _is_fixed_diacritic_code(fixed_code):
            continue

        overlay_code = _to_overlay_code(fixed_code)

        if overlay_code in overlay_to_fixed:
            duplicate_overlay += 1
        overlay_to_fixed[overlay_code] = fixed_code

        if fixed_code in fixed_to_overlay:
            duplicate_fixed += 1
        else:
            fixed_to_overlay[fixed_code] = overlay_code

    logger.info(
        "Derived diacritics entries from mapping: %s (duplicate overlay: %s, duplicate fixed: %s)",
        len(overlay_to_fixed),
        duplicate_overlay,
        duplicate_fixed,
    )
    return DiacriticsTable(overlay_to_fixed=overlay_to_fixed, fixed_to_overlay=fixed_to_overlay)


def resolve_diacritics_table(
    mapping: MappingTable,
    csv_path: Path | None,
    logger: logging.Logger,
) -> DiacriticsTable | None:
    """Возвращает таблицу диакритов из CSV или, при отсутствии файла, строит её из mapping."""
    if csv_path is not None:
        if csv_path.exists():
            return load_diacritics(csv_path, logger)
        logger.warning(
            "Diacritics CSV is configured but missing: %s. Falling back to derive from mapping.",
            csv_path,
        )

    derived = derive_diacritics_from_mapping(mapping, logger)
    if not derived.overlay_to_fixed:
        logger.info("No derived diacritics found in mapping; canonization will be skipped.")
        return None
    return derived


def _read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def _detect_delimiter(text: str) -> str:
    sample = text[:8192]
    try:
        return csv.Sniffer().sniff(sample, delimiters=";,").delimiter
    except csv.Error:
        return ";"


def _is_fixed_diacritic_code(value: str) -> bool:
    return len(value) == 3 and value[0] == "~" and value[1] in _DIACRITICS_SECOND_CHARS


def _to_overlay_code(fixed_code: str) -> str:
    return f"{fixed_code[2]}~J{fixed_code[1]}"


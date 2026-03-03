from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

ConverterMode = Literal["normal", "legacy"]


@dataclass(slots=True, frozen=True)
class ConverterConfig:
    mode: ConverterMode
    skip_ris_fields: tuple[str, ...]
    mapping_csv_path: Path
    diacritics_csv_path: Path | None
    failed_output_path: Path
    log_path: Path
    unresolved_marker: str

    @staticmethod
    def default() -> "ConverterConfig":
        return ConverterConfig(
            mode="normal",
            skip_ris_fields=("UR", "DO"),
            mapping_csv_path=Path("data/raw/ABC_CONVERT_UNICODE_VIEW1.csv"),
            diacritics_csv_path=Path("data/raw/ABC_DIACRITS.csv"),
            failed_output_path=Path("data/converter/failed_conversions.jsonl"),
            log_path=Path("data/converter/converter.log"),
            unresolved_marker="[[UNRESOLVED: {fragment}]]",
        )


@dataclass(slots=True, frozen=True)
class FailedConversion:
    source_text: str
    fragment: str
    position: int
    reason: str
    ris_field: str | None = None
    ris_line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_text": self.source_text,
            "fragment": self.fragment,
            "position": self.position,
            "reason": self.reason,
            "ris_field": self.ris_field,
            "ris_line": self.ris_line,
        }


def load_config(config_path: str | Path) -> ConverterConfig:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file) or {}

    base_dir = path.parent.parent if path.parent.name == "config" else path.parent
    return _config_from_dict(raw, base_dir=base_dir)


def _config_from_dict(raw: dict[str, Any], base_dir: Path) -> ConverterConfig:
    defaults = ConverterConfig.default()

    mode_raw = raw.get("mode", defaults.mode)
    if mode_raw not in ("normal", "legacy"):
        raise ValueError("Invalid config value 'mode'. Expected: 'normal' or 'legacy'.")
    mode: ConverterMode = mode_raw

    skip_ris_fields_raw = raw.get("skip_ris_fields", list(defaults.skip_ris_fields))
    if not isinstance(skip_ris_fields_raw, list) or not all(
        isinstance(item, str) for item in skip_ris_fields_raw
    ):
        raise ValueError("Invalid config value 'skip_ris_fields'. Expected: list[str].")
    skip_ris_fields = tuple(item.strip() for item in skip_ris_fields_raw if item.strip())

    mapping_csv_raw = raw.get("mapping_csv_path", str(defaults.mapping_csv_path))
    failed_output_raw = raw.get("failed_output_path", str(defaults.failed_output_path))
    log_path_raw = raw.get("log_path", str(defaults.log_path))
    if (
        not isinstance(mapping_csv_raw, str)
        or not isinstance(failed_output_raw, str)
        or not isinstance(log_path_raw, str)
    ):
        raise ValueError(
            "Invalid path values in config. Expected string paths for mapping_csv_path, failed_output_path and log_path."
        )

    mapping_csv_path = _resolve_path(base_dir, mapping_csv_raw)
    failed_output_path = _resolve_path(base_dir, failed_output_raw)
    log_path = _resolve_path(base_dir, log_path_raw)

    diacritics_csv_raw = raw.get("diacritics_csv_path", None)
    default_diacritics_path = _resolve_path(base_dir, str(defaults.diacritics_csv_path))
    diacritics_csv_path: Path | None
    if diacritics_csv_raw is None or diacritics_csv_raw == "":
        # Автоматически подхватываем таблицу диакритов из стандартного пути, если файл существует.
        diacritics_csv_path = default_diacritics_path if default_diacritics_path.exists() else None
    elif isinstance(diacritics_csv_raw, str):
        diacritics_csv_path = _resolve_path(base_dir, diacritics_csv_raw.strip())
    else:
        raise ValueError(
            "Invalid config value 'diacritics_csv_path'. Expected: string path or empty."
        )

    unresolved_marker_raw = raw.get("unresolved_marker", defaults.unresolved_marker)
    if not isinstance(unresolved_marker_raw, str) or not unresolved_marker_raw.strip():
        raise ValueError(
            "Invalid config value 'unresolved_marker'. Expected: non-empty string."
        )
    unresolved_marker = unresolved_marker_raw.strip()

    if not mapping_csv_path.exists():
        raise FileNotFoundError(f"Mapping CSV file not found: {mapping_csv_path}")

    return ConverterConfig(
        mode=mode,
        skip_ris_fields=skip_ris_fields,
        mapping_csv_path=mapping_csv_path,
        diacritics_csv_path=diacritics_csv_path,
        failed_output_path=failed_output_path,
        log_path=log_path,
        unresolved_marker=unresolved_marker,
    )


def _resolve_path(base_dir: Path, raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()

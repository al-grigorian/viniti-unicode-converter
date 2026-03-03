from __future__ import annotations

import logging
import re
from pathlib import Path

from viniti_unicode_converter.converter import convert_text
from viniti_unicode_converter.logging_setup import FailedConversionWriter
from viniti_unicode_converter.mapping import DiacriticsTable, load_diacritics, load_mapping
from viniti_unicode_converter.models import ConverterConfig

_RIS_TAG_RE = re.compile(r"^([A-Z0-9]{2})  - ?(.*)$")


def convert_ris_file(
    input_path: Path,
    output_path: Path,
    config: ConverterConfig,
    logger: logging.Logger,
) -> dict[str, int]:
    if not input_path.exists():
        raise FileNotFoundError(f"Input RIS file not found: {input_path}")

    mapping = load_mapping(config.mapping_csv_path, logger)
    diacritics: DiacriticsTable | None = None
    if config.diacritics_csv_path is not None and config.diacritics_csv_path.exists():
        diacritics = load_diacritics(config.diacritics_csv_path, logger)
    fail_writer = FailedConversionWriter(config.failed_output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = input_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    result_lines: list[str] = []
    current_tag: str | None = None
    converted_fields = 0
    skipped_fields = 0

    for line_no, line in enumerate(lines, start=1):
        body, line_ending = _split_line_ending(line)

        if not body:
            current_tag = None
            result_lines.append(line)
            continue

        tag_match = _RIS_TAG_RE.match(body)
        if tag_match:
            current_tag = tag_match.group(1)
            raw_value = tag_match.group(2)
            if config.mode == "legacy" or current_tag in config.skip_ris_fields:
                if current_tag in config.skip_ris_fields:
                    skipped_fields += 1
                result_lines.append(line)
                continue

            converted_value = convert_text(
                raw_value,
                mapping=mapping,
                logger=logger,
                fail_writer=fail_writer,
                ris_tag=current_tag,
                ris_line=line_no,
                mode=config.mode,
                unresolved_marker=config.unresolved_marker,
                diacritics=diacritics,
            )
            if converted_value != raw_value:
                converted_fields += 1
            result_lines.append(f"{current_tag}  - {converted_value}{line_ending}")
            continue

        if current_tag is None:
            result_lines.append(line)
            continue

        if config.mode == "legacy" or current_tag in config.skip_ris_fields:
            result_lines.append(line)
            continue

        converted_continuation = convert_text(
            body,
            mapping=mapping,
            logger=logger,
            fail_writer=fail_writer,
            ris_tag=current_tag,
            ris_line=line_no,
            mode=config.mode,
            unresolved_marker=config.unresolved_marker,
            diacritics=diacritics,
        )
        if converted_continuation != body:
            converted_fields += 1
        result_lines.append(f"{converted_continuation}{line_ending}")

    output_path.write_text("".join(result_lines), encoding="utf-8")
    logger.info("RIS conversion finished for file: %s", input_path)
    return {
        "total_lines": len(lines),
        "converted_fields": converted_fields,
        "skipped_fields": skipped_fields,
        "failed_events": fail_writer.count,
    }


def _split_line_ending(line: str) -> tuple[str, str]:
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n"):
        return line[:-1], "\n"
    if line.endswith("\r"):
        return line[:-1], "\r"
    return line, ""

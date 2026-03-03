from __future__ import annotations

import html
import logging
import re

from viniti_unicode_converter.logging_setup import FailedConversionWriter
from viniti_unicode_converter.mapping import DiacriticsTable, MappingTable
from viniti_unicode_converter.models import ConverterMode, FailedConversion

FREE_TEXT_MARKER = "_\u0401"
_CYRILLIC_OVERLAY_TO_FIXED = {
    "е~J:": "ё",
    "Е~J:": "Ё",
}
_HEX_ENTITY_RE = re.compile(r"^(?:#x|&#x)([0-9a-fA-F]+);?$")
_DEC_ENTITY_RE = re.compile(r"^&#([0-9]+);?$")
_NAMED_ENTITY_RE = re.compile(r"^&[A-Za-z][A-Za-z0-9]+;$")
_NAMED_ENTITY_NO_SEMI_RE = re.compile(r"^&[A-Za-z][A-Za-z0-9]+$")


def convert_text(
    text: str,
    mapping: MappingTable,
    logger: logging.Logger,
    fail_writer: FailedConversionWriter,
    ris_tag: str | None = None,
    ris_line: int | None = None,
    mode: ConverterMode = "normal",
    unresolved_marker: str = "[[UNRESOLVED: {fragment}]]",
    diacritics: DiacriticsTable | None = None,
) -> str:
    if mode == "legacy":
        return text

    if diacritics is not None:
        text = _canonize_diacritics(text, diacritics)

    output: list[str] = []
    open_indexes: list[tuple[str, int, int]] = []
    cursor = 0

    while cursor < len(text):
        if text.startswith(FREE_TEXT_MARKER, cursor):
            cursor += len(FREE_TEXT_MARKER)
            output.append(text[cursor:])
            break

        char = text[cursor]
        if char == "[":
            if len(open_indexes) >= 2:
                _log_with_context(
                    logger,
                    "Index depth > 2 at position %s",
                    cursor,
                    ris_tag=ris_tag,
                    ris_line=ris_line,
                )
                output.append(char)
            else:
                open_indexes.append(("sub", len(output), cursor))
                output.append("<sub>")
            cursor += 1
            continue
        if char == "{":
            if len(open_indexes) >= 2:
                _log_with_context(
                    logger,
                    "Index depth > 2 at position %s",
                    cursor,
                    ris_tag=ris_tag,
                    ris_line=ris_line,
                )
                output.append(char)
            else:
                open_indexes.append(("sup", len(output), cursor))
                output.append("<sup>")
            cursor += 1
            continue
        if char == "]":
            if open_indexes and open_indexes[-1][0] == "sub":
                open_indexes.pop()
                output.append("</sub>")
            else:
                _log_with_context(
                    logger,
                    "Unbalanced closing bracket ']' at position %s",
                    cursor,
                    ris_tag=ris_tag,
                    ris_line=ris_line,
                )
                output.append(char)
            cursor += 1
            continue
        if char == "}":
            if open_indexes and open_indexes[-1][0] == "sup":
                open_indexes.pop()
                output.append("</sup>")
            else:
                _log_with_context(
                    logger,
                    "Unbalanced closing bracket '}' at position %s",
                    cursor,
                    ris_tag=ris_tag,
                    ris_line=ris_line,
                )
                output.append(char)
            cursor += 1
            continue

        if char.isalnum() or char.isspace():
            output.append(char)
            cursor += 1
            continue

        matched = False
        max_window = min(mapping.max_key_len, len(text) - cursor)
        for size in range(max_window, 0, -1):
            candidate = text[cursor : cursor + size]
            if candidate not in mapping.map:
                continue
            output.append(decode_uni_code(mapping.map[candidate]))
            cursor += size
            matched = True
            break

        if matched:
            continue

        if _is_plain_passthrough(char):
            output.append(char)
            cursor += 1
            continue

        fail_writer.write(
            FailedConversion(
                source_text=text,
                fragment=char,
                position=cursor,
                reason="unknown_sequence",
                ris_field=ris_tag,
                ris_line=ris_line,
            )
        )
        _log_with_context(
            logger,
            "Unknown sequence at position %s: %r",
            cursor,
            char,
            ris_tag=ris_tag,
            ris_line=ris_line,
        )
        marked = unresolved_marker.replace("{fragment}", char)
        output.append(marked)
        cursor += 1

    while open_indexes:
        kind, output_pos, input_pos = open_indexes.pop()
        output[output_pos] = "[" if kind == "sub" else "{"
        _log_with_context(
            logger,
            "Unbalanced opening index at position %s; preserving original bracket",
            input_pos,
            ris_tag=ris_tag,
            ris_line=ris_line,
        )
    return "".join(output)


def _log_with_context(
    logger: logging.Logger,
    message: str,
    *args: object,
    ris_tag: str | None,
    ris_line: int | None,
) -> None:
    if ris_tag is None and ris_line is None:
        logger.warning(message, *args)
        return
    if ris_tag is None:
        logger.warning(f"{message} in RIS line %s", *args, ris_line)
        return
    if ris_line is None:
        logger.warning(f"{message} in RIS tag %s", *args, ris_tag)
        return
    logger.warning(f"{message} in RIS tag %s at line %s", *args, ris_tag, ris_line)


def _canonize_diacritics(text: str, diacritics: DiacriticsTable) -> str:
    """Заменяет наезжающие диакриты на фиксированные коды.

    Канонизация выполняется только в части текста ДО маркера свободного текста,
    чтобы не затрагивать фрагменты, которые должны копироваться как есть.
    """
    if not diacritics.overlay_to_fixed and not _CYRILLIC_OVERLAY_TO_FIXED:
        return text

    marker_pos = text.find(FREE_TEXT_MARKER)
    if marker_pos == -1:
        head = text
        tail = ""
    else:
        head = text[:marker_pos]
        tail = text[marker_pos:]

    overlay_to_fixed = dict(diacritics.overlay_to_fixed)
    # Explicitly support Cyrillic e+diaeresis case from RIS records: е~J: -> ё.
    overlay_to_fixed.update(_CYRILLIC_OVERLAY_TO_FIXED)

    max_len = max(len(key) for key in overlay_to_fixed)
    result: list[str] = []
    cursor = 0

    while cursor < len(head):
        max_window = min(max_len, len(head) - cursor)
        replaced = False

        for size in range(max_window, 0, -1):
            candidate = head[cursor : cursor + size]
            fixed = overlay_to_fixed.get(candidate)
            if fixed is None:
                continue
            result.append(fixed)
            cursor += size
            replaced = True
            break

        if replaced:
            continue

        result.append(head[cursor])
        cursor += 1

    return "".join(result) + tail


def decode_uni_code(raw: str) -> str:
    value = raw.strip()
    if not value:
        return value

    hex_match = _HEX_ENTITY_RE.match(value)
    if hex_match:
        return html.unescape(f"&#x{hex_match.group(1)};")

    dec_match = _DEC_ENTITY_RE.match(value)
    if dec_match:
        return html.unescape(f"&#{dec_match.group(1)};")

    if _NAMED_ENTITY_RE.match(value):
        return html.unescape(value)
    if _NAMED_ENTITY_NO_SEMI_RE.match(value):
        return html.unescape(value + ";")

    if value.startswith("&#") and not value.endswith(";"):
        return html.unescape(value + ";")

    if value.startswith("#x"):
        return html.unescape("&#" + value + ";")

    if value.startswith("&"):
        return html.unescape(value)

    return value


def _is_plain_passthrough(char: str) -> bool:
    # ASCII printable symbols are preserved as-is when no mapping is found.
    return len(char) == 1 and char.isascii() and char.isprintable()


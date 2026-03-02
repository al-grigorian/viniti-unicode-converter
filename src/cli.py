import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import cast

from viniti_unicode_converter.converter import convert_text
from viniti_unicode_converter.logging_setup import FailedConversionWriter, setup_logger
from viniti_unicode_converter.mapping import DiacriticsTable, load_diacritics, load_mapping
from viniti_unicode_converter.models import ConverterMode, load_config
from viniti_unicode_converter.ris_integration import convert_ris_file


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="viniti-unicode-converter",
        description="Convert VINITI encoded sequences to UTF-8 + HTML.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    convert_ris_parser = subparsers.add_parser(
        "convert-ris",
        help="Convert a full RIS file.",
    )
    convert_ris_parser.add_argument("--input", required=True, help="Input RIS file path.")
    convert_ris_parser.add_argument("--output", required=True, help="Output RIS file path.")
    convert_ris_parser.add_argument(
        "--config",
        default="config/default.yaml",
        help="Path to YAML config file.",
    )
    convert_ris_parser.add_argument(
        "--mode",
        choices=("normal", "legacy"),
        default=None,
        help="Override converter mode from config.",
    )

    convert_text_parser = subparsers.add_parser(
        "convert-text",
        help="Convert a single text fragment.",
    )
    convert_text_parser.add_argument("--text", required=True, help="Input text to convert.")
    convert_text_parser.add_argument(
        "--tag",
        default=None,
        help="Optional RIS tag name for logging context.",
    )
    convert_text_parser.add_argument(
        "--config",
        default="config/default.yaml",
        help="Path to YAML config file.",
    )
    convert_text_parser.add_argument(
        "--mode",
        choices=("normal", "legacy"),
        default=None,
        help="Override converter mode from config.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    config = load_config(args.config)
    if args.mode is not None:
        config = replace(config, mode=cast(ConverterMode, args.mode))
    logger = setup_logger(config.log_path)

    if args.command == "convert-ris":
        stats = convert_ris_file(
            input_path=Path(args.input),
            output_path=Path(args.output),
            config=config,
            logger=logger,
        )
        _safe_print(json.dumps(stats, ensure_ascii=False))
        return 0

    if args.command == "convert-text":
        mapping = load_mapping(config.mapping_csv_path, logger)
        fail_writer = FailedConversionWriter(config.failed_output_path)
        diacritics: DiacriticsTable | None = None
        if config.diacritics_csv_path is not None and config.diacritics_csv_path.exists():
            diacritics = load_diacritics(config.diacritics_csv_path, logger)
        result = convert_text(
            text=args.text,
            mapping=mapping,
            logger=logger,
            fail_writer=fail_writer,
            ris_tag=args.tag,
            mode=config.mode,
            unresolved_marker=config.unresolved_marker,
            diacritics=diacritics,
        )
        _safe_print(result)
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


def _safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))


if __name__ == "__main__":
    raise SystemExit(main())

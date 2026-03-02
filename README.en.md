# VINITI Unicode Converter

[Русская версия](README.md)

Python CLI utility for converting VINITI alphabet codes into `UTF-8` with HTML index markup (`<sub>`, `<sup>`), designed for bibliographic data processing in `RIS` format.

## Project Overview

This project addresses a practical migration task: transforming legacy VINITI-encoded records into modern Unicode output while preserving scientific notation semantics.

Core capabilities include:

- greedy longest-match conversion using a mapping table;
- support for both fixed and overlay diacritics;
- diacritic canonization before conversion;
- index conversion into HTML tags;
- unresolved fragment marking in output text;
- batch processing for RIS files and single-fragment conversion for debugging.

## Key Features

- `convert-ris`: convert a full `.ris` file.
- `convert-text`: convert a single text fragment.
- `mode=normal`: perform full conversion.
- `mode=legacy`: return source text unchanged.
- configurable list of RIS fields excluded from conversion.
- runtime logging to `converter.log`.
- JSONL log for failed/unresolved conversion events.
- YAML-based configuration.

## Tech Stack

- Python `>=3.13`
- Poetry
- PyYAML

## Quick Start

### 1. Install dependencies

```bash
poetry install
```

### 2. Convert an RIS file

```bash
poetry run python src/cli.py convert-ris \
  --input data/converter/input.ris \
  --output data/converter/output.ris \
  --config config/default.yaml
```

The command returns JSON stats with processed lines/fields and failed event count.

### 3. Convert a single text sample

```bash
poetry run python src/cli.py convert-text \
  --text "H[2]O _a~:o" \
  --config config/default.yaml
```

Expected output:

```text
H<sub>2</sub>O αö
```

## Configuration

Default config file: [`config/default.yaml`](config/default.yaml)

Main options:

- `mode`: `normal` | `legacy`
- `skip_ris_fields`: list of RIS tags to skip
- `mapping_csv_path`: path to CSV mapping (`symbol_str -> uni_code`)
- `diacritics_csv_path`: optional diacritics table path
- `failed_output_path`: JSONL output for failed events
- `log_path`: main log path
- `unresolved_marker`: output marker template for unresolved fragments

## Diacritics and Offline Mode

If a dedicated diacritics table is unavailable, the converter derives it automatically from the main mapping table (`fixed_code -> overlay_code`), following logic compatible with the server-side `ABC_DIACRITS` fill procedure.

Generate a standalone diacritics CSV:

```bash
PYTHONPATH=src poetry run python scripts/build_diacritics_csv.py
```

Utility script for `uni_code` normalization:

```bash
poetry run python scripts/normalize_uni_code.py
```

## Architecture

```text
src/
  cli.py
  viniti_unicode_converter/
    converter/        # conversion core
    mapping/          # mapping/diacritics loaders
    ris_integration.py
    models.py         # config and domain models
    logging_setup.py
config/
  default.yaml
scripts/
  normalize_uni_code.py
  build_diacritics_csv.py
data/
  raw/
  converter/
```

## Input Format

`convert-ris` expects standard RIS records with tags in this format:

```text
XX  - value
```

Multiline field values are supported.

## Error Handling

- unresolved symbols are written to JSONL.
- unresolved fragments in output are marked, e.g. `[[UNRESOLVED: ?]]`.
- unbalanced index brackets do not break conversion and are logged as warnings.

## Roadmap

- unit and integration test coverage;
- CI pipeline hardening;
- release stabilization for `release/v1.0-tz-v5`.

## License

MIT

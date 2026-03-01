# VINITI Unicode Converter (MVP)

CLI utility for converting VINITI sequences to UTF-8 text with HTML index tags.

## Config

Default file: `config/default.yaml`.

Required fields:
- `mode`: `normal` or `legacy`
- `skip_ris_fields`: RIS tags that must not be converted
- `mapping_csv_path`: path to CSV with columns `symbol_str`, `uni_code`
- `failed_output_path`: JSONL path for unknown fragments
- `log_path`: log file path

## CLI

Convert a full RIS file:

```bash
python src/cli.py convert-ris --input input.ris --output output.ris --config config/default.yaml
```

Convert one text fragment:

```bash
python src/cli.py convert-text --text "H[2]O _a~:o" --config config/default.yaml
```

## MVP behavior

- Greedy longest-match conversion by mapping table.
- Index conversion: `[` `]` -> `<sub>` `</sub>`, `{` `}` -> `<sup>` `</sup>`, up to 2 levels.
- Free-text marker: after `_\\u0401` (`_Ё`), text is copied as-is in the current RIS field.
- Unknown sequences are preserved and written to JSONL and log.

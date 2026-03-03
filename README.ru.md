# VINITI Unicode Converter

Python CLI-модуль для преобразования кодов алфавита ВИНИТИ в `UTF-8` с HTML-разметкой индексов (`<sub>`, `<sup>`), ориентированный на обработку библиографических данных в формате `RIS`.

## О проекте

Проект решает прикладную задачу миграции исторически закодированных данных ВИНИТИ в современное Unicode-представление, сохраняя семантику научных записей:

- жадная перекодировка последовательностей ВИНИТИ по таблице соответствий;
- поддержка фиксированных и наезжающих диакритов;
- канонизация диакритов в единый формат перед конвертацией;
- преобразование индексных конструкций в HTML-теги;
- маркировка нераспознанных фрагментов в выходном тексте;
- пакетная обработка RIS-файлов и точечная обработка текстовых фрагментов.

## Ключевые возможности

- `convert-ris`: конвертация полного `.ris` файла.
- `convert-text`: отладочная конвертация отдельной строки/фрагмента.
- Переключение режима через CLI: `--mode normal|legacy`.
- `mode=normal`: выполняется перекодировка.
- `mode=legacy`: данные возвращаются без изменений.
- Настраиваемый список RIS-полей, исключённых из конвертации.
- Логирование в `converter.log`.
- JSONL-лог неуспешных преобразований.
- Гибкая конфигурация через YAML.

## Технологический стек

- Python `>=3.13`
- pip + `requirements.txt`
- PyYAML

## Быстрый старт

### 1. Создайте виртуальное окружение

```bash
python3 -m venv .venv
```

### 2. Активируйте виртуальное окружение

macOS / Linux:

```bash
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
.venv\Scripts\Activate.ps1
```

Windows (cmd):

```bat
.venv\Scripts\activate.bat
```

Выход из виртуального окружения:

```bash
deactivate
```

### 3. Установите зависимости

```bash
python -m pip install -r requirements.txt
```

Если `python` не найден, используйте:

```powershell
py -m pip install -r requirements.txt
```

### 4. Базовая конвертация RIS

```bash
python src/cli.py convert-ris \
  --input data/converter/input.ris \
  --output data/converter/output.ris \
  --mode normal
```

Команда возвращает JSON-статистику (количество обработанных строк/полей и число ошибок конвертации).

При необходимости можно явно передать конфиг:
`--config config/default.yaml`.

### 5. Конвертация отдельного текста

```bash
python src/cli.py convert-text \
  --text "H[2]O _a~:o" \
  --mode normal
```

Ожидаемый результат:

```text
H<sub>2</sub>O αö
```

Пример legacy-режима:

```bash
python src/cli.py convert-text \
  --text "H[2]O _a~:o" \
  --mode legacy
```

## Конфигурация

Файл по умолчанию: [`config/default.yaml`](config/default.yaml)

Основные параметры:

- `mode`: `normal` | `legacy`
- `skip_ris_fields`: список RIS-тегов, которые не конвертируются
- `mapping_csv_path`: путь к CSV-таблице `symbol_str -> uni_code`
- `diacritics_csv_path`: путь к таблице диакритов (по умолчанию: `data/raw/ABC_DIACRITS.csv`)
- `failed_output_path`: JSONL-файл с ошибками конвертации
- `log_path`: путь к общему логу
- `unresolved_marker`: шаблон маркера нераспознанных фрагментов

Важно:
- Значение `mode` в CLI (`--mode`) имеет приоритет над `mode` из YAML.
- Если `diacritics_csv_path` в YAML пустой, конфиг пытается автоматически подхватить `data/raw/ABC_DIACRITS.csv`.

## Диакриты и офлайн-режим

Если отдельная таблица диакритов недоступна, модуль автоматически строит её из основной mapping-таблицы (по логике `fixed_code -> overlay_code`, совместимой с серверной процедурой заполнения `ABC_DIACRITS`).

Для генерации отдельного CSV-файла диакритов:

```bash
PYTHONPATH=src python scripts/build_diacritics_csv.py
```

## Архитектура

```text
src/
  cli.py
  viniti_unicode_converter/
    converter/        # ядро конвертации
    mapping/          # загрузка mapping/diacritics
    ris_integration.py
    models.py         # конфиг и доменные модели
    logging_setup.py
config/
  default.yaml
scripts/
  build_diacritics_csv.py
data/
  raw/
  converter/
```

## Формат входных данных

Для команды `convert-ris` ожидается корректный RIS-формат с тегами вида:

```text
XX  - value
```

Продолжения строк в полях поддерживаются.

## Обработка ошибок

- Нераспознанные символы фиксируются в JSONL-логе.
- В результирующем тексте такие фрагменты помечаются маркером, например `[[UNRESOLVED: ?]]`.
- Несбалансированные индексные скобки не ломают конвертацию и логируются предупреждением.

## Планы развития

- unit- и integration-тесты;
- расширение CI-проверок;
- финализация релизного контура `release/v1.0-tz-v5`.

## Лицензия

MIT

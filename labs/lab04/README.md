# Лабораторна робота №4: Взаємодія з NVD API та аналіз даних CVE (Варіант 3)

CLI-утиліта на Python для отримання інформації про вразливості з NVD API (або з локального JSON-файлу), валідації структури даних та автоматизованого прийняття рішення за метриками CVSS v3.1.

## Структура проєкту

```text
labs/lab04/
├── api_client.py          # HTTP-клієнт для запитів до NVD API
├── analysis.py            # Валідація JSON-відповіді та логіка аналізу (Варіант 3)
├── main.py                # Точка входу CLI (обробка аргументів, вивід JSON, коди завершення)
├── data/
│   └── nvd_sample.json    # Синтетичний зразок відповіді NVD для офлайн-тестування
└── tests/
    ├── conftest.py        # Ізоляція середовища (видалення NVD_API_KEY, блокування мережі)
    ├── test_analysis.py   # Модульні тести аналізу та валідації (20 тестів)
    ├── test_api_client.py # Тести HTTP-клієнта з підміною requests.get (6 тестів)
    └── test_cli.py        # Тести CLI в локальному режимі --input (3 тести)
```

## Логіка аналізу (Варіант 3)
Пріоритет визначення поля decision:
not_found → rejected → insufficient_data → review → other

Правило для варіанта 3:

Поріг оцінки: baseScore >= 7.0

Поле CVSS v3.1: privilegesRequired (допустимі значення: NONE, LOW, HIGH)

Умова review: baseScore >= 7.0 і privilegesRequired == "NONE"

В усіх інших коректних випадках повертається other.

За наявності кількох метрик CVSS v3.1 пріоритет має перша метрика типу Primary; якщо її немає — береться перша метрика у списку.

## Запуск утиліти
Локальний режим (офлайн, із файлу)
```text
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```
Онлайн-режим (запит до NVD API)
```text
python -m labs.lab04.main --cve CVE-2021-44228
```
За потреби можна передати API-ключ через змінну середовища NVD_API_KEY (ключ не зберігається в коді):

```text
$env:NVD_API_KEY="your-api-key"
python -m labs.lab04.main --cve CVE-2021-44228
```
Приклад виводу (локальний запуск)
```JSON
{
  "cve_id": "CVE-2099-10001",
  "variant": 3,
  "description": "Synthetic vulnerability for offline API testing.",
  "vuln_status": "Analyzed",
  "cvss_version": "3.1",
  "score": 9.8,
  "score_source": "nvd@nist.gov",
  "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
  "rule": {
    "threshold": 7.0,
    "field": "privilegesRequired",
    "expected": "NONE"
  },
  "observed": "NONE",
  "decision": "review"
}
```
## Тестування та перевірка коду
Усі тести працюють повністю офлайн без реальних мережевих запитів (забезпечено фікстурою isolated_environment у conftest.py).

Запуск усіх 29 тестів:

```text
python -m pytest labs/lab04/tests -q
```

Перевірка стилю коду (ruff):
```text
ruff check labs/lab04
```
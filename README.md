## Стек

- FastAPI
- SQLAlchemy 2.0 + aiosqlite
- Docker

## Структура проекта

- `main.py` эндпоинты FastAPI
- `database.py` подключение к БД (SQLAlchemy engine, сессии)
- `models.py` ORM-модели
- `schemas.py` Pydantic-схемы

---

## Запуск через Docker (Рекомендуемый способ)

```bash
docker compose up --build
```

Сервис будет доступен `http://localhost:8000`, swagger `http://localhost:8000/docs`.

## Запуск локально

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

## Тесты и Allure-отчёт

Пакет `allure-pytest` уже в `requirements.txt` — он пишет результаты прогона
в формате, который понимает Allure. Сам генератор HTML-отчёта (`allure`) —
это отдельная консольная утилита (на Java), её нужно установить отдельно.

```bash
pip install -r requirements.txt
pytest
```

Благодаря `addopts` в `pytest.ini` результаты автоматически попадут в
`allure-results/` (папка переcоздаётся при каждом запуске).

Установка самой утилиты `allure`:

```bash
# macOS
brew install allure

# Linux (через npm) или любой другой способ, см. https://allurereport.org/docs/install/
npm install -g allure-commandline --save-dev
```

Генерация и просмотр отчёта:

```bash
allure generate allure-results --clean -o allure-report
allure open allure-report
# или быстрый просмотр без сборки статики:
allure serve allure-results
```

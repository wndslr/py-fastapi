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

Сервис будет доступен `http://localhost:8000`, документация `http://localhost:8000/docs`.

## Запуск локально

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

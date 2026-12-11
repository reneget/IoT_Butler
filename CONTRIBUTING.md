# Как участвовать в разработке

Спасибо за интерес к проекту. Ниже — то, что нужно, чтобы изменение приняли с первого
раза.

## Требования

| Инструмент | Версия | Зачем |
|---|---|---|
| Python | 3.12 | `ruff` target-version и образы `python:3.12-slim` |
| Docker Engine + Compose | 24+ | сборка и запуск стека |
| `ruff` | 0.13.3 | линт и форматирование (в CI та же версия) |
| `pytest` / `pytest-asyncio` | 8.4.2 / 1.1.0 | тесты |

## Настройка окружения

```bash
git clone https://github.com/reneget/IoT_Butler.git
cd IoT_Butler

python3.12 -m venv .venv && . .venv/bin/activate
pip install -r DataBase/requirements-dev.txt \
            -r Bot/requirements.txt \
            -r AdminPanel/requirements.txt
pip install ruff==0.13.3 pytest==8.4.2 pytest-asyncio==1.1.0

cp .env.example .env    # заполните значения, если запускаете стек
```

`shared/` лежит в корне, поэтому тесты запускаются из каталога сервиса с
`PYTHONPATH`, включающим `..` — это уже прописано в `pytest.ini` каждого сервиса.

## Ветки и коммиты

- ветка от `main`: `feat/<кратко>`, `fix/<кратко>`, `docs/<кратко>`, `chore/<кратко>`;
- сообщения — [Conventional Commits 1.0.0](https://www.conventionalcommits.org/ru/v1.0.0/):
  `feat(bot): escape device titles before HTML rendering`;
- допустимые типы: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`,
  `ci`, `chore`, `revert`;
- ломающее изменение — `!` в заголовке или секция `BREAKING CHANGE:` в теле;
- один коммит — одно логическое изменение; сообщение отвечает на «почему», а не
  пересказывает diff.

## Стиль кода

Единая конфигурация — [`pyproject.toml`](pyproject.toml): `line-length = 120`,
набор правил `E,W,F,I,B,C4,UP,S,ASYNC,RUF`.

```bash
ruff check .
ruff format --check .     # или `ruff format .`, чтобы применить
```

- типы в публичных функциях обязательны (`from __future__ import annotations`);
- `async def` — только там, где действительно ждём I/O: обработчики FastAPI с блокирующей
  сессией SQLAlchemy объявляются как `def` и уходят в threadpool;
- ввод пользователя, попадающий в HTML бота, экранируется `html.escape`; в шаблонах
  панели экранирует Jinja2 — не экранируйте данные при записи в БД;
- никаких секретов и значений по умолчанию для паролей;
- ошибки не глушатся: `except Exception: pass` и `except Exception:` с одним `log`
  не пройдут ревью — нужен `rollback`/проброс или явное решение.

## Тесты

```bash
cd DataBase   && python -m pytest
cd Bot        && python -m pytest
cd AdminPanel && python -m pytest
```

Правила:

- новый эндпоинт, обработчик или ветка с ошибкой — с тестом;
- тест должен падать, если сломать логику: не проверяйте, что мок вызван, проверяйте
  наблюдаемый результат (код ответа, текст сообщения, состояние в БД);
- сетевое взаимодействие — через `httpx.MockTransport` или фейковый клиент, без
  реальных запросов;
- `DataBase` использует SQLite в памяти, поэтому новые колонки должны оставаться
  переносимыми (см. `DataBase/DataBase/models/types.py`);
- тестовые зависимости, которых нет в рантайме (например, `httpx` для
  `TestClient`), кладите в `<сервис>/requirements-dev.txt` — CI ставит этот файл,
  если он есть, а образ собирается только из `requirements.txt`.

## Миграции

Изменение модели требует миграции:

```bash
cd DataBase
DATABASE_URL=postgresql://iotbutler:...@localhost:5432/iotbutler \
    alembic revision --autogenerate -m "add column"
# проверьте сгенерированный файл глазами: autogenerate не видит всё
DATABASE_URL=... alembic upgrade head
```

Миграция должна быть совместима с существующими данными: `NOT NULL` — сначала
`server_default` или backfill, затем ограничение.

## Pull request

- [ ] `ruff check .` и `ruff format --check .` проходят;
- [ ] тесты всех трёх сервисов зелёные локально;
- [ ] `docker compose build` собирает три образа;
- [ ] обновлён `CHANGELOG.md` (секция `Unreleased`);
- [ ] документация (README сервиса, таблица переменных) не разошлась с кодом;
- [ ] в diff нет `.env`, ключей, логов и `__pycache__`.

CI повторит линт, тесты и сборку; PR с красным CI не ревьюится.

## Сообщения об уязвимостях

Не открывайте публичный issue — см. [SECURITY.md](SECURITY.md).

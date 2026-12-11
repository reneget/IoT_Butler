# IoT Butler

<img src="docs/branding/banner.png" alt="IoT Butler — Telegram bot, REST API and admin panel for a smart home" width="100%">

<div align="center">

[![CI](https://github.com/reneget/IoT_Butler/actions/workflows/ci.yml/badge.svg)](https://github.com/reneget/IoT_Butler/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/docker-compose-2496ED.svg)](docker-compose.yml)

**Три сервиса для управления умным домом: Telegram-бот для жильцов, REST API для данных и веб-панель для администратора.**

[Быстрый старт](#быстрый-старт) · [Архитектура](#архитектура) · [Переменные окружения](#переменные-окружения) · [Разработка](#разработка)

</div>

---

## Что это

`IoT Butler` — учебно-практический проект: микросервисный стек, в котором

- **Bot** (`aiogram 3`) регистрирует пользователя по Telegram-аккаунту, позволяет добавлять,
  включать и удалять устройства и передаёт состояние во внешний контроллер;
- **DataBase** (`FastAPI` + `SQLAlchemy 2`) хранит пользователей и устройства в PostgreSQL
  и отдаёт их по REST;
- **AdminPanel** (`FastAPI` + `Jinja2`) даёт администратору список пользователей и бан/разбан.

Сервисы не знают друг о друге ничего, кроме HTTP-контракта: Bot и AdminPanel ходят в
DataBase через общий клиент [`shared/api_client.py`](shared/api_client.py).

## Возможности

**Пользователь (Telegram-бот)**

- автоматическая регистрация при `/start`, отказ забаненному пользователю;
- добавление устройства через диалог (`/add_device`), пропуск описания командой `/skip`;
- список устройств с кнопками, включение/выключение, удаление;
- проверка владения: чужое устройство недоступно по callback-данным;
- корректная обработка не-текстовых сообщений и «сломанных» callback'ов.

**Администратор (веб-панель)**

- вход по логину и паролю, серверный TTL сессии, защита от фиксации сессии;
- CSRF-токен на каждой форме, ограничение частоты попыток входа;
- CSP и остальные security-заголовки, шаблоны без inline-JS;
- явное сообщение, когда API данных недоступен (502), вместо пустой таблицы.

**Эксплуатация**

- миграции Alembic, включая «усыновление» схемы, созданной старым `create_all`;
- healthcheck'и на `python -c urllib` (в `python:*-slim` нет `curl`);
- запуск контейнеров не от root, `depends_on: condition: service_healthy`;
- конфигурация только из окружения, без паролей в репозитории.

## Архитектура

```mermaid
flowchart LR
    U([Пользователь]) -->|Telegram| BOT[Bot<br/>aiogram 3]
    A([Администратор]) -->|HTTPS| ADMIN[AdminPanel<br/>FastAPI + Jinja2]
    BOT -->|REST| API[DataBase API<br/>FastAPI]
    ADMIN -->|REST| API
    API -->|SQLAlchemy| PG[(PostgreSQL 16)]
    BOT -.->|HTTP, опционально| CTRL[Контроллер устройств]

    subgraph shared
        C[shared/api_client.py]
    end
    BOT --- C
    ADMIN --- C
```

| Сервис | Порт | Назначение | Документация |
|---|---|---|---|
| `database` | 8000 (loopback) | REST API, PostgreSQL | [DataBase/README.md](DataBase/README.md) · `/docs` |
| `adminpanel` | 8001 (loopback) | Веб-панель | [AdminPanel/README.md](AdminPanel/README.md) |
| `bot` | — | Telegram long polling | [Bot/README.md](Bot/README.md) |
| `postgres` | — | Хранилище | — |

### Модель данных

```mermaid
erDiagram
    Users {
        int id PK
        bigint user_id UK "Telegram ID"
        varchar tag "до 64 символов, nullable"
        int[] devices "id устройств"
        int device_counter
        bool active
        timestamptz create_time
    }
    Devices {
        int device_id PK
        varchar title
        text description
        varchar address
        bool active
        timestamptz create_time
    }
```

Связь «пользователь → устройства» хранится списком id в `Users.devices`; API сам фильтрует
устройства по владельцу (`GET /user/get/devices/{user_id}`), поэтому клиенту не нужно
загружать всю таблицу.

## Быстрый старт

Требования: Docker Engine 24+ с плагином Compose, git.

```bash
git clone https://github.com/reneget/IoT_Butler.git
cd IoT_Butler

cp .env.example .env          # заполните пароли и BOT_TOKEN
docker compose up --build -d
docker compose ps             # все сервисы healthy
```

Проверка:

```bash
curl -fsS http://127.0.0.1:8000/health          # {"status":"ok","database":"up"}
curl -fsS http://127.0.0.1:8001/health          # {"status":"ok"}
curl -fsS http://127.0.0.1:8001/ready           # {"status":"ok","api":"up"}
```

- REST API и Swagger: <http://127.0.0.1:8000/docs>
- Панель администратора: <http://127.0.0.1:8001/login>
- Бот: напишите ему `/start` в Telegram

Остановка и очистка:

```bash
docker compose down          # остановить
docker compose down -v       # остановить и удалить данные PostgreSQL
```

> Схема создаётся миграциями при старте контейнера `database` (`DataBase/entrypoint.sh`).
> `RUN_MIGRATIONS=0` отключает этот шаг, если база обслуживается отдельно.

## Переменные окружения

Все значения читаются из окружения; отсутствие обязательного — ошибка запуска с именем
переменной, а не сервис, который отвечает 500. Шаблон — [`.env.example`](.env.example).

| Переменная | Обязательна | По умолчанию | Где используется | Описание |
|---|---|---|---|---|
| `POSTGRES_DB` | да | — | postgres, database | Имя базы |
| `POSTGRES_USER` | да | — | postgres, database | Пользователь БД |
| `POSTGRES_PASSWORD` | да | — | postgres, database | Пароль БД |
| `DATABASE_URL` | да | — | database | DSN; в compose собирается из трёх переменных выше |
| `DB_POOL_SIZE` | нет | `5` | database | Соединений в пуле на процесс |
| `DB_POOL_RECYCLE_S` | нет | `300` | database | Время жизни соединения, с |
| `BOT_TOKEN` | да | — | bot | Токен из `@BotFather` |
| `API_BASE_URL` | нет | `http://database:8000` | bot, adminpanel | Адрес REST API |
| `API_TIMEOUT_S` | нет | `10` | bot, adminpanel | Таймаут запроса, с |
| `API_RETRIES` | нет | `2` | bot, adminpanel | Повторы для идемпотентных запросов |
| `DEVICE_CONTROL_URL` | нет | — | bot | Куда отправлять состояние устройства |
| `ADMIN_USERNAME` | да | — | adminpanel | Логин администратора |
| `ADMIN_PASSWORD` | да | — | adminpanel | Пароль, минимум 8 символов, не «admin» |
| `SECRET_KEY` | да | — | adminpanel | Подпись cookie, минимум 32 символа |
| `SESSION_MAX_AGE_S` | нет | `3600` | adminpanel | Время жизни сессии |
| `SESSION_COOKIE_SECURE` | нет | `false` | adminpanel | `true` при работе по HTTPS |
| `MAX_LOGIN_ATTEMPTS` | нет | `10` | adminpanel | Попыток входа в окне |
| `LOGIN_WINDOW_S` | нет | `300` | adminpanel | Окно ограничения, с |
| `APP_UID` / `APP_GID` | нет | `1000` | все | uid/gid контейнеров (доступ к `./logs`) |
| `LOG_LEVEL` | нет | `INFO` | все | Уровень логов |
| `LOG_FILE` | нет | — | все | Файл лога; без него — только stdout |
| `LOG_DIAGNOSE` | нет | `0` | все | `1` добавляет локальные переменные в трейсбеки (только для разработки) |
| `SQL_ECHO` | нет | `false` | database | Печать SQL (в лог попадают данные строк) |

## API

| Метод | Путь | Назначение |
|---|---|---|
| `GET` | `/health` | Готовность: проверяет соединение с БД |
| `POST` | `/user/create/user` | Создать пользователя (`201`, `409` при повторе) |
| `GET` | `/user/get/user/{user_id}` | Пользователь по Telegram id |
| `GET` | `/user/get/all/users?limit=&offset=` | Страница пользователей |
| `GET` | `/user/get/devices/{user_id}` | Устройства пользователя |
| `PUT` | `/user/update/user/{user_id}` | Частичное обновление |
| `DELETE` | `/user/delete/user/{user_id}` | Удалить пользователя |
| `POST` | `/device/create/device` | Создать устройство |
| `GET` | `/device/get/device/{device_id}` | Устройство по id |
| `GET` | `/device/get/all/devices?limit=&offset=` | Страница устройств |
| `PUT` | `/device/update/device/{device_id}` | Частичное обновление |
| `DELETE` | `/device/delete/device/{device_id}` | Удалить устройство |

Ошибки отдаются единым конвертом `{"detail": "..."}`; недоступная база — `503`, а не
`500` с текстом драйвера. Полная схема — в Swagger (`/docs`).

## Разработка

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r DataBase/requirements.txt -r Bot/requirements.txt -r AdminPanel/requirements.txt
pip install ruff==0.13.3 pytest==8.4.2 pytest-asyncio==1.1.0
```

Линт и форматирование (одна конфигурация `pyproject.toml` на все сервисы):

```bash
ruff check .
ruff format --check .
```

Тесты — отдельно по сервисам; `shared` находится в корне, поэтому `PYTHONPATH`
включает `..` (это прописано в `pytest.ini` каждого сервиса, а в Docker — в `PYTHONPATH=/app`):

```bash
cd DataBase   && python -m pytest      # 42 теста, SQLite в памяти
cd Bot        && python -m pytest      # 34 теста, фейковый API и aiogram-моки
cd AdminPanel && python -m pytest      # 32 теста, TestClient
```

Запуск сервиса без Docker (нужен PostgreSQL и `DATABASE_URL`):

```bash
cd DataBase && DATABASE_URL=postgresql://iotbutler:...@localhost:5432/iotbutler \
    PYTHONPATH=.. uvicorn main:app --port 8000
```

Миграции:

```bash
cd DataBase
DATABASE_URL=... alembic upgrade head
DATABASE_URL=... alembic revision --autogenerate -m "add something"
```

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) прогоняет `ruff check`,
`ruff format --check`, три набора тестов и сборку трёх образов.

## Структура проекта

```
IoT_Butler/
├── shared/                 # общий HTTP-клиент и настройка логов
├── DataBase/               # REST API: модели, репозитории, миграции, тесты
│   ├── API/routs/          # маршруты и pydantic-схемы
│   ├── DataBase/           # ORM-модели, репозитории, движок
│   ├── migrations/         # Alembic
│   └── tests/
├── Bot/                    # aiogram-бот: handlers, clients, тесты
├── AdminPanel/             # панель: routes, templates, static, тесты
├── docs/branding/          # логотип и баннер (SVG + PNG)
├── .github/workflows/      # CI
├── docker-compose.yml
└── .env.example
```

## Безопасность

- секреты только в `.env` (в `.gitignore`), в репозитории — лишь `.env.example`;
- пароль панели и `SECRET_KEY` проверяются на длину и на типовые заглушки при старте;
- CSRF-токен обязателен для входа и для смены бана, сравнение — `secrets.compare_digest`;
- ограничение попыток входа по IP с `Retry-After`;
- cookie: `HttpOnly`, `SameSite=Lax`, `Secure` при `SESSION_COOKIE_SECURE=true`;
- HTML-вывод экранируется Jinja2, текст устройств в боте — `html.escape`;
- ответы API не содержат текста исключений драйвера.

Порядок сообщения об уязвимости — [SECURITY.md](SECURITY.md).

## Участие в проекте

Правила и стиль коммитов — [CONTRIBUTING.md](CONTRIBUTING.md). История изменений —
[CHANGELOG.md](CHANGELOG.md).

## Лицензия

Apache License 2.0 — см. [LICENSE](LICENSE). Графика в `docs/branding` входит в проект и
распространяется по той же лицензии.

## Автор

**[reneget](https://github.com/reneget)**

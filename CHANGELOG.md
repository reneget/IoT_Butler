# Changelog

Все заметные изменения проекта. Формат — [Keep a Changelog 1.1.0](https://keepachangelog.com/ru/1.1.0/),
версии — [Semantic Versioning 2.0.0](https://semver.org/lang/ru/).

## [Unreleased]

## [1.0.0] — 2026-12-11

Первый релиз с тестами, CI и закрытыми дефектами, найденными при аудите кода.

### Added

- **Тесты**: 108 pytest-тестов (`DataBase` — 42, `Bot` — 34, `AdminPanel` — 32).
  Bot и AdminPanel проверяются через `TestClient` и фейковый API, `shared/api_client`
  — через `httpx.MockTransport` (повторы, таймауты, маппинг ошибок).
- **CI** (`.github/workflows/ci.yml`): `ruff check`, `ruff format --check`, три набора
  тестов и сборка трёх образов; actions закреплены по SHA.
- **Миграции**: Alembic (`DataBase/migrations`) и `DataBase/entrypoint.sh` вместо
  `create_all()` при импорте. Схема, созданная старой версией, «усыновляется»
  (`scripts/migrate.py`): недостающие колонки и NOT NULL приводятся к модели, ревизия
  проставляется, затем выполняется `upgrade head`.
- **Общий клиент API** `shared/api_client.py`: таймауты, повторы с jitter для
  идемпотентных методов, единый `APIError` без тела ответа в тексте.
- **Общая настройка логов** `shared/logging_setup.py`: один формат, отключение файлового
  вывода при недоступном каталоге, `LOG_DIAGNOSE` для локальных переменных в трейсбеках.
- **Health/readiness**: `GET /health` в API проверяет соединение с БД,
  `GET /ready` в панели — доступность API; healthcheck бота читает heartbeat-файл.
- **SecOps панели**: CSRF-токен на форме входа и на переключателе бана, ограничение
  частоты входа с `Retry-After`, TTL сессии, ротация сессии при входе,
  security-заголовки (CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`).
- **Документация**: README с архитектурой, таблицей переменных окружения и быстрым
  стартом, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, логотип и баннер в
  `docs/branding` (SVG + PNG).
- **Гигиена репозитория**: `.gitignore`, `.dockerignore`, `.editorconfig`,
  `pyproject.toml` с конфигурацией ruff, `pytest.ini` в каждом сервисе.

### Changed

- `aiogram` 3.4.1 → 3.34.0: старый пин требовал `pydantic<2.6` и не мог работать с
  `pydantic 2.11`, из-за чего три сервиса не собирались в одно окружение.
- `httpx` выровнен до 0.28.1 во всех сервисах (было 0.27.0 и 0.27.2).
- `postgres:13` → `postgres:16-alpine` (13 — EOL). **Внимание:** существующий том
  `postgres_data`, созданный PostgreSQL 13, нужно пересоздать (`docker compose down -v`)
  или обновить через `pg_upgrade`; данные не мигрируются автоматически.
- Порты хоста настраиваются (`DATABASE_PORT`, `ADMINPANEL_PORT`) и по умолчанию
  публикуются только на `127.0.0.1`.
- Контейнеры приложений запускаются не от root, с uid хоста (`APP_UID`/`APP_GID`),
  `depends_on: condition: service_healthy`, `init: true`, `restart: unless-stopped`.
- Список устройств бот получает через `GET /user/get/devices/{user_id}` — фильтрация
  на сервере вместо выгрузки всех устройств и фильтра на клиенте.

### Fixed

- `Bot/Dockerfile` не собирался: `pip install -r requirements.txt` выполнялся до
  `COPY requirements.txt`.
- Healthcheck использовал `curl`, которого нет в `python:*-slim`, поэтому контейнер
  всегда был `unhealthy`.
- `DeviceUpdate` объявлял поля `Optional` без значения по умолчанию — PATCH с одним
  `active` отклонялся с 422.
- `User.tag` был объявлен как `str`, хотя колонка nullable: пользователь без тега
  отдавал 500 при валидации ответа.
- Репозитории глушили исключения (`except Exception: log`) и возвращали `None`; теперь
  ошибка пробрасывается после `rollback`, а API отвечает `503`, а не «не найдено».
- Обновление принимало любые поля через `**kwargs` (mass assignment): теперь белый
  список (`MUTABLE_USER_FIELDS`, `MUTABLE_DEVICE_FIELDS`).
- `ARRAY(Integer)` не работал на SQLite — добавлен переносимый тип
  `DataBase/models/types.py` (`ARRAY` на PostgreSQL, `JSON` на SQLite).
- Текст устройств вставлялся в HTML-сообщение бота без экранирования: заголовок с
  `<a href=…>` превращался в живую ссылку. Теперь `html.escape`.
- `message.text.strip()` на не-текстовом сообщении (стикер, фото) ронял диалог
  `AttributeError`; `callback.data` не проверялся.
- Вход в панель сравнивал логин через `and` (ранний выход) и `==`; пароль обрезался
  `.strip()`, а в логах появлялся текст ответа upstream (`e.response.text`).
- Пароль и `SECRET_KEY` панели имели значения по умолчанию `admin`/`secret_key2112` —
  любой клон репозитория мог подделать сессию.

### Security

- Пароли и `SECRET_KEY` только из окружения; при старте проверяются длина и типовые
  заглушки. Секретов в репозитории и в логах нет.
- `secrets.compare_digest` для логина и пароля, оба сравнения выполняются всегда.
- CSRF обязателен для `POST /login` и `POST /users/update/{user_id}`.
- Ограничение попыток входа по IP (окно и лимит настраиваются).
- Ответы API не содержат текста исключений драйвера; `repr()` моделей не печатает
  персональные данные.

### Removed

- `Bot/api_client.py` и `AdminPanel/api_client.py` — заменены на `shared/api_client.py`.
- `AdminPanel/validation.py`: ~110 строк валидаторов чужого проекта (бренды, модели,
  ссылки Avito), которые нигде не вызывались.
- `DataBase/API/utils/api_functions.py` — дублировал работу репозиториев.
- Каталог `.idea/` удалён из индекса git.

[Unreleased]: https://github.com/reneget/IoT_Butler/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/reneget/IoT_Butler/releases/tag/v1.0.0

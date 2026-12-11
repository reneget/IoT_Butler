# 👨‍💼 AdminPanel Service - Веб-панель администратора

<div align="center">

![Python](https://img.shields.io/badge/python-3.12-3776AB.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-teal.svg)
![Status](https://img.shields.io/badge/status-active-success.svg)

**Веб-интерфейс для управления пользователями и системой**

[📖 Документация](#содержание) • [🚀 Быстрый старт](#быстрый-старт) • [🔐 Аутентификация](#аутентификация)

</div>

---

## 📋 Содержание

- [Описание](#описание)
- [Архитектура](#архитектура)
- [Функциональность](#функциональность)
- [Быстрый старт](#быстрый-старт)
- [API Endpoints](#api-endpoints)
- [Конфигурация](#конфигурация)
- [Разработка](#разработка)

---

## 🎯 Описание

AdminPanel Service — это веб-приложение на базе **FastAPI** с использованием **Jinja2** шаблонов. Сервис предоставляет администраторам системы удобный интерфейс для управления пользователями и мониторинга системы.

### Основные возможности

- ✅ Безопасная аутентификация с сессиями
- ✅ Управление пользователями (просмотр, блокировка/разблокировка)
- ✅ Современный веб-интерфейс
- ✅ Интеграция с Database API
- ✅ Валидация данных
- ✅ Обработка ошибок

---

## 🏗️ Архитектура

### Схема работы панели

```mermaid
graph TB
    A[Admin User] -->|HTTP Request| B[FastAPI App]
    B --> C{Authentication}
    C -->|Not Authenticated| D[Login Page]
    C -->|Authenticated| E[Protected Routes]
    E --> F[User Routes]
    E --> G[Index Routes]
    F --> H[API Client]
    G --> H
    H -->|HTTP| I[Database API]
    I -->|Response| H
    H -->|Process| J[Jinja2 Templates]
    J -->|HTML Response| A
    
    style A fill:#0088cc,color:#fff
    style B fill:#009688,color:#fff
    style E fill:#4ecdc4,color:#fff
    style H fill:#45b7d1,color:#fff
    style I fill:#96ceb4,color:#fff
```

### Поток аутентификации

```mermaid
sequenceDiagram
    participant Admin as 👨‍💼 Администратор
    participant Panel as 🌐 Admin Panel
    participant Auth as 🔐 Auth Module
    participant API as 📡 Database API
    
    Admin->>Panel: GET /login
    Panel-->>Admin: Login Form
    
    Admin->>Panel: POST /login (credentials)
    Panel->>Auth: verify_credentials()
    Auth-->>Panel: Success/Failure
    
    alt Success
        Panel->>Panel: Set session["authenticated"] = True
        Panel-->>Admin: Redirect to /
    else Failure
        Panel-->>Admin: Error message
    end
    
    Admin->>Panel: GET /users (authenticated)
    Panel->>API: GET /user/get/all/users
    API-->>Panel: List[User]
    Panel-->>Admin: Users page with data
```

### Структура модулей

```mermaid
graph TD
    A[main.py] --> B[routes/]
    A --> C[templates/]
    A --> D[configurations/]
    A --> E[auth.py]
    A --> F[api_client.py]
    
    B --> G[auth_routes.py<br/>Логин/Логаут]
    B --> H[user_routes.py<br/>Управление пользователями]
    B --> I[index_routes.py<br/>Главная страница]
    
    C --> J[base.html<br/>Базовый шаблон]
    C --> K[login.html<br/>Страница входа]
    C --> L[users.html<br/>Список пользователей]
    C --> M[index.html<br/>Главная страница]
    
    style A fill:#ff6b6b,color:#fff
    style B fill:#4ecdc4,color:#fff
    style C fill:#45b7d1,color:#fff
    style E fill:#96ceb4,color:#fff
```

---

## ⚙️ Функциональность

### Основные страницы

| Страница | URL | Описание | Требуется авторизация |
|----------|-----|----------|----------------------|
| Главная | `/` | Дашборд системы | ✅ Да |
| Вход | `/login` | Страница аутентификации | ❌ Нет |
| Пользователи | `/users` | Управление пользователями | ✅ Да |
| Выход | `/logout` | Выход из системы | ✅ Да |

### Функции управления пользователями

- **Просмотр списка** — таблица со всеми пользователями
- **Блокировка/разблокировка** — изменение статуса `active`
- **Информация о пользователе:**
  - Telegram User ID
  - Username (tag)
  - Количество устройств
  - Статус (активен/заблокирован)
  - Дата регистрации

---

## 🚀 Быстрый старт

### Предварительные требования

- Python 3.12
- Запущенный Database API Service
- Учетные данные администратора

### Установка

1. **Установите зависимости:**
```bash
cd AdminPanel
pip install -r requirements.txt
```

2. **Настройте переменные окружения:**

Скопируйте шаблон и заполните значения:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # для SECRET_KEY
```

```env
API_BASE_URL=http://localhost:8000
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change-me-panel-password
SECRET_KEY=replace-with-48-random-characters-minimum-32
```

Сервис **не стартует** без `ADMIN_USERNAME`, `ADMIN_PASSWORD` и `SECRET_KEY`, а также
отказывается принимать пароль короче 8 символов или типовую заглушку (`admin`,
`password`, `changeme`…).

3. **Запустите сервис:**
```bash
python main.py
```

Сервис будет доступен по адресу: http://localhost:8001

### Запуск через Docker

```bash
# Из корневой директории проекта
docker compose up adminpanel -d
```

---

## 🔐 Аутентификация

### Механизм аутентификации

AdminPanel использует **сессионную аутентификацию** на основе подписанных cookies
(`itsdangerous`, `HttpOnly`, `SameSite=Lax`). Дополнительно:

- серверный TTL сессии (`SESSION_MAX_AGE_S`, по умолчанию 3600 с) — просроченная
  сессия отклоняется, даже если cookie ещё валидна;
- сессия пересоздаётся при входе (защита от фиксации сессии), CSRF-токен ротируется;
- каждая форма несёт CSRF-токен, сравнение — `secrets.compare_digest`;
- попытки входа ограничены (`MAX_LOGIN_ATTEMPTS` за `LOGIN_WINDOW_S`), ответ `429`
  содержит `Retry-After`;
- ответ на неверные данные всегда один и тот же, без указания, что именно неверно.

### Настройка учетных данных

Учетные данные администратора настраиваются через переменные окружения:

```env
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change-me-panel-password
```

⚠️ **Важно:** пароль короче 8 символов и типовые заглушки (`admin`, `password`,
`changeme`, `secret`, `12345678`) отклоняются при старте. Для продакшена задайте
длинный случайный пароль и не храните `.env` в репозитории.

### Защита маршрутов

Маршруты защищены декоратором `@require_auth`:

```python
@router.get("/users")
@require_auth
async def users_page(request: Request):
    # Защищенный код
    pass
```

### Процесс входа

1. Пользователь переходит на `/login`
2. Вводит username и password
3. Система проверяет учетные данные
4. При успехе создается сессия
5. Пользователь перенаправляется на главную страницу

---

## 📡 API Endpoints

### Внутренние маршруты (FastAPI)

| Метод | Путь | Описание | Авторизация |
|-------|------|----------|-------------|
| GET | `/` | Главная страница | ✅ |
| GET | `/login` | Страница входа | ❌ |
| POST | `/login` | Обработка входа | ❌ |
| GET | `/logout` | Выход из системы | ✅ |
| GET | `/users` | Список пользователей | ✅ |
| POST | `/users/update/{user_id}` | Обновление пользователя | ✅ |

### Интеграция с Database API

AdminPanel использует `APIClient` для взаимодействия с Database API:

```python
async with APIClient() as client:
    users = await client.get_all_users()
    await client.update_user(user_id, user_data)
```

**Используемые endpoints Database API:**
- `GET /user/get/all/users` — получение всех пользователей
- `PUT /user/update/user/{user_id}` — обновление пользователя

---

## ⚙️ Конфигурация

### Структура конфигурации

```python
class AuthConfig:
    username: str
    password: str
    secret_key: str

class Config:
    api: APIConfig
    auth: AuthConfig
```

### Переменные окружения

| Переменная | Описание | Обязательная | По умолчанию |
|------------|----------|--------------|--------------|
| `API_BASE_URL` | Адрес Database API | ❌ Нет | `http://database:8000` |
| `API_TIMEOUT_S` | Таймаут запроса к API, с | ❌ Нет | `10` |
| `API_RETRIES` | Повторы для идемпотентных запросов | ❌ Нет | `2` |
| `ADMIN_USERNAME` | Имя пользователя администратора | ✅ Да | - |
| `ADMIN_PASSWORD` | Пароль администратора (≥ 8 символов) | ✅ Да | - |
| `SECRET_KEY` | Ключ подписи cookie (≥ 32 символов) | ✅ Да | - |
| `SESSION_MAX_AGE_S` | Время жизни сессии, с | ❌ Нет | `3600` |
| `SESSION_COOKIE_SECURE` | `true` при работе по HTTPS | ❌ Нет | `false` |
| `MAX_LOGIN_ATTEMPTS` | Попыток входа в окне | ❌ Нет | `10` |
| `LOGIN_WINDOW_S` | Окно ограничения, с | ❌ Нет | `300` |
| `LOG_LEVEL` | Уровень логирования | ❌ Нет | `INFO` |
| `LOG_FILE` | Путь к файлу логов | ❌ Нет | `/app/logs/adminpanel.log` |

---

## 🔧 Разработка

### Структура проекта

```
AdminPanel/
├── routes/              # Маршруты FastAPI
│   ├── __init__.py
│   ├── auth_routes.py   # Аутентификация
│   ├── user_routes.py   # Управление пользователями
│   └── index_routes.py  # Главная страница
├── templates/           # Jinja2 шаблоны
│   ├── base.html        # Базовый шаблон
│   ├── login.html       # Страница входа
│   ├── users.html       # Список пользователей
│   └── index.html       # Главная страница
├── configurations/      # Конфигурация
│   ├── __init__.py
│   ├── config.py        # Основная конфигурация
│   └── env_conf.py      # Загрузка переменных окружения
├── log/                 # Логирование
│   ├── __init__.py
│   └── config.py        # Настройка логирования
├── api_client.py        # HTTP клиент для Database API
├── auth.py              # Модуль аутентификации
├── validation.py        # Валидация данных
├── main.py             # Точка входа
├── requirements.txt    # Зависимости
└── Dockerfile          # Docker образ
```

### Добавление нового маршрута

1. **Создайте обработчик в routes/:**
```python
# routes/new_routes.py
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from auth import require_auth

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/new-page", response_class=HTMLResponse)
@require_auth
async def new_page(request: Request):
    return templates.TemplateResponse(
        "new_page.html",
        {"request": request}
    )
```

2. **Подключите роутер в main.py:**
```python
from routes import new_routes

app.include_router(new_routes.router)
```

3. **Создайте шаблон в templates/:**
```html
<!-- templates/new_page.html -->
{% extends "base.html" %}

{% block content %}
<h1>Новая страница</h1>
{% endblock %}
```

### Логирование

Логи сохраняются в:
- `logs/adminpanel.log` — общие логи
- `logs/adminpanel_errors.log` — ошибки

### Тестирование

Для тестирования локально:

1. Запустите Database API Service
2. Установите переменные окружения
3. Запустите сервис: `python main.py`
4. Откройте браузер: http://localhost:8001

---

## 📊 Статистика

```mermaid
pie title Распределение функциональности
    "Управление пользователями" : 50
    "Аутентификация" : 25
    "Веб-интерфейс" : 20
    "API интеграция" : 5
```

---

## 🎨 Интерфейс

### Главная страница

Главная страница предоставляет обзор системы и навигацию.

### Страница пользователей

Таблица со всеми пользователями включает:
- Telegram User ID
- Username
- Количество устройств
- Статус (активен/заблокирован)
- Дата регистрации
- Действия (блокировка/разблокировка)

### Страница входа

Простая форма входа с полями:
- Username
- Password

---

## 🔒 Безопасность

### Рекомендации

1. **Используйте сильные пароли** для учетных записей администратора
2. **Храните секретные ключи** в переменных окружения, не в коде
3. **Используйте HTTPS** в продакшене
4. **Регулярно обновляйте** зависимости
5. **Ограничьте доступ** к панели администратора по IP (при необходимости)

### Защита от атак

- Валидация входных данных
- Защита от SQL-инъекций (через SQLAlchemy)
- Сессионная аутентификация
- Обработка ошибок без раскрытия внутренней информации

---

## 🐛 Отладка

### Частые проблемы

1. **Не могу войти:**
   - Проверьте учетные данные в переменных окружения
   - Убедитесь, что `SECRET_KEY` установлен
   - Проверьте логи в `logs/adminpanel_errors.log`
   - При частых попытках сервис отвечает `429` с заголовком `Retry-After` — подождите

2. **Ошибки при загрузке пользователей:**
   - Убедитесь, что Database API запущен
   - Проверьте `API_BASE_URL`
   - Проверьте логи API клиента

3. **Сессия не сохраняется:**
   - Проверьте `SECRET_KEY`
   - Убедитесь, что cookies разрешены в браузере

---

## 📚 Дополнительные ресурсы

- [FastAPI документация](https://fastapi.tiangolo.com/)
- [Jinja2 документация](https://jinja.palletsprojects.com/)
- [Основной README проекта](../README.md)

---

<div align="center">

**Сделано с ❤️ для эффективного управления системой**

</div>


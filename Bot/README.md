# 🤖 Bot Service - Telegram Bot для управления умным домом

<div align="center">

![Python](https://img.shields.io/badge/python-3.12-3776AB.svg)
![aiogram](https://img.shields.io/badge/aiogram-3.x-blue.svg)
![Status](https://img.shields.io/badge/status-active-success.svg)

**Асинхронный Telegram-бот для управления IoT-устройствами**

[📖 Документация](#содержание) • [🚀 Быстрый старт](#быстрый-старт) • [📋 Команды](#команды)

</div>

---

## 📋 Содержание

- [Описание](#описание)
- [Архитектура](#архитектура)
- [Функциональность](#функциональность)
- [Быстрый старт](#быстрый-старт)
- [Команды](#команды)
- [Конфигурация](#конфигурация)
- [Разработка](#разработка)

---

## 🎯 Описание

Bot Service — это асинхронный Telegram-бот, построенный на базе фреймворка **aiogram 3.x**. Сервис предоставляет пользователям удобный интерфейс для управления IoT-устройствами через Telegram.

### Основные возможности

- ✅ Автоматическая регистрация новых пользователей
- ✅ Управление устройствами (добавление, просмотр, удаление)
- ✅ Управление состоянием устройств (включение/выключение)
- ✅ Интерактивное меню с кнопками
- ✅ Валидация данных пользователя
- ✅ Обработка ошибок и логирование

---

## 🏗️ Архитектура

### Схема работы бота

```mermaid
graph LR
    A[Telegram User] -->|Message/Command| B[aiogram Dispatcher]
    B --> C{Handler Type}
    C -->|Command| D[Command Handler]
    C -->|Callback| E[Callback Handler]
    C -->|State| F[FSM Handler]
    D --> G[API Client]
    E --> G
    F --> G
    G -->|HTTP Request| H[Database API]
    H -->|Response| G
    G -->|Process| I[Response Formatter]
    I -->|Send Message| A
    
    style A fill:#0088cc,color:#fff
    style B fill:#4ecdc4,color:#fff
    style G fill:#45b7d1,color:#fff
    style H fill:#96ceb4,color:#fff
```

### Поток обработки команды

```mermaid
sequenceDiagram
    participant User as 👤 Пользователь
    participant Bot as 🤖 Bot Service
    participant Handler as 📝 Handler
    participant API as 📡 API Client
    participant DB_API as 🗄️ Database API
    
    User->>Bot: /devices
    Bot->>Handler: cmd_devices()
    Handler->>API: get_all_devices(user_id)
    API->>DB_API: GET /device/get/all/devices
    DB_API-->>API: List[Device]
    API-->>Handler: Processed devices
    Handler->>Handler: Format message
    Handler->>Bot: Send formatted message
    Bot-->>User: 📱 Список устройств
```

### Структура модулей

```mermaid
graph TD
    A[main.py] --> B[handlers/]
    A --> C[configurations/]
    A --> D[api_client.py]
    A --> E[lexicon.py]
    
    B --> F[common.py<br/>Базовые команды]
    B --> G[device.py<br/>Управление устройствами]
    
    C --> H[config.py<br/>Конфигурация]
    C --> I[env_conf.py<br/>Переменные окружения]
    
    D --> J[APIClient<br/>HTTP клиент]
    
    style A fill:#ff6b6b,color:#fff
    style B fill:#4ecdc4,color:#fff
    style C fill:#45b7d1,color:#fff
    style D fill:#96ceb4,color:#fff
```

---

## ⚙️ Функциональность

### Команды бота

| Команда | Описание | Пример |
|---------|----------|--------|
| `/start` | Начать работу с ботом, регистрация | `/start` |
| `/help` | Показать справку по командам | `/help` |
| `/devices` | Показать все устройства пользователя | `/devices` |
| `/add_device` | Добавить новое устройство | `/add_device` |
| `/menu` | Показать главное меню | `/menu` |

### Интерактивные функции

- **Главное меню** — быстрый доступ к основным функциям
- **Список устройств** — просмотр всех устройств с кнопками управления
- **Добавление устройства** — пошаговый процесс через FSM (Finite State Machine)
- **Управление устройством** — включение/выключение, удаление

### Процесс добавления устройства

```mermaid
stateDiagram-v2
    [*] --> WaitingForTitle: /add_device
    WaitingForTitle --> WaitingForDescription: Ввод названия
    WaitingForDescription --> WaitingForAddress: Ввод описания
    WaitingForAddress --> DeviceCreated: Ввод адреса
    DeviceCreated --> [*]: Устройство создано
    
    WaitingForTitle --> [*]: Отмена
    WaitingForDescription --> [*]: Отмена
    WaitingForAddress --> [*]: Отмена
```

---

## 🚀 Быстрый старт

### Предварительные требования

- Python 3.12
- Telegram Bot Token (получить у [@BotFather](https://t.me/BotFather))
- Запущенный Database API Service

### Установка

1. **Установите зависимости:**
```bash
cd Bot
pip install -r requirements.txt
```

2. **Настройте переменные окружения:**

Скопируйте шаблон и заполните значения:

```bash
cp .env.example .env
```

```env
BOT_TOKEN=123456789:replace-with-your-token
API_BASE_URL=http://localhost:8000
```

3. **Запустите бота:**
```bash
python main.py
```

### Запуск через Docker

```bash
# Из корневой директории проекта
docker compose up bot -d
```

---

## 📋 Команды

### `/start`

Регистрация нового пользователя или приветствие существующего.

**Поведение:**
- Новый пользователь → автоматическая регистрация
- Существующий активный пользователь → приветствие
- Заблокированный пользователь → сообщение о блокировке

### `/devices`

Показывает список всех устройств пользователя.

**Формат вывода:**
```
📱 Ваши устройства

Название устройства
ID: 1
Описание: Описание устройства
Статус: ✅ Включено
Адрес: 192.168.1.100
────────────────────
```

### `/add_device`

Запускает процесс добавления нового устройства через FSM.

**Шаги:**
1. Ввод названия устройства
2. Ввод описания (опционально)
3. Ввод адреса устройства

### `/help`

Показывает справку по всем доступным командам.

### `/menu`

Отображает главное меню с кнопками для быстрого доступа.

---

## ⚙️ Конфигурация

### Структура конфигурации

```python
class BotConfig:
    token: str                    # Telegram Bot Token
    device_control_url: str       # URL для управления устройствами (опционально)

class Config:
    bot: BotConfig
```

### Переменные окружения

| Переменная | Описание | Обязательная |
|------------|----------|--------------|
| `BOT_TOKEN` | Токен Telegram-бота | ✅ Да |
| `API_BASE_URL` | Адрес Database API | ❌ Нет (`http://database:8000`) |
| `API_TIMEOUT_S` | Таймаут запроса к API, с | ❌ Нет (`10`) |
| `API_RETRIES` | Повторы для идемпотентных запросов | ❌ Нет (`2`) |
| `DEVICE_CONTROL_URL` | Куда отправлять состояние устройства | ❌ Нет |
| `LOG_LEVEL` / `LOG_FILE` | Логирование | ❌ Нет (`INFO`, stdout) |

---

## 🔧 Разработка

### Структура проекта

```
Bot/
├── handlers/              # Обработчики команд и callback'ов
│   ├── __init__.py       # Регистрация всех handlers
│   ├── common.py         # Базовые команды (/start, /help, /menu)
│   └── device.py         # Управление устройствами
├── configurations/        # Конфигурация
│   ├── __init__.py
│   ├── config.py         # Основная конфигурация
│   └── env_conf.py       # Загрузка переменных окружения
├── log/                  # Логирование
│   ├── __init__.py
│   └── config.py         # Настройка логирования
├── api_client.py         # HTTP клиент для Database API
├── lexicon.py            # Все текстовые сообщения бота
├── main.py              # Точка входа
├── requirements.txt     # Зависимости
└── Dockerfile           # Docker образ
```

### Добавление новой команды

1. **Создайте обработчик в соответствующем файле:**
```python
# handlers/common.py
async def cmd_new_command(message: Message):
    await message.answer("Новая команда!")
```

2. **Зарегистрируйте обработчик:**
```python
# handlers/__init__.py
def register_handlers(dp: Dispatcher):
    # ...
    dp.message.register(cmd_new_command, Command("new_command"))
```

3. **Добавьте описание в lexicon.py:**
```python
LEXICON: Final[dict[str, str]] = {
    # ...
    "new_command_text": "Описание новой команды"
}
```

### Логирование

Бот использует **Loguru** для логирования. Логи сохраняются в:
- `logs/app.log` — общие логи
- `logs/app_errors.log` — ошибки

### Тестирование

Для тестирования бота локально:

1. Запустите Database API Service
2. Используйте ngrok или локальный туннель для webhook (если используется)
3. Или используйте polling режим (по умолчанию)

---

## 📊 Статистика

```mermaid
pie title Распределение функциональности
    "Управление устройствами" : 45
    "Базовые команды" : 25
    "FSM обработка" : 20
    "API интеграция" : 10
```

---

## 🔍 Примеры использования

### Пример: Добавление устройства

```
Пользователь: /add_device
Бот: ➕ Добавление нового устройства
     Введите название устройства:

Пользователь: Умная лампа
Бот: Введите описание устройства:

Пользователь: Лампа в гостиной
Бот: Введите адрес устройства:

Пользователь: 192.168.1.50
Бот: ✅ Устройство "Умная лампа" успешно добавлено!
     ID: 1
     Адрес: 192.168.1.50
```

### Пример: Просмотр устройств

```
Пользователь: /devices
Бот: 📱 Ваши устройства

     Умная лампа
     ID: 1
     Описание: Лампа в гостиной
     Статус: ✅ Включено
     Адрес: 192.168.1.50
     ────────────────────
     
     [Кнопки управления]
```

---

## 🐛 Отладка

### Частые проблемы

1. **Бот не отвечает:**
   - Проверьте токен бота
   - Убедитесь, что Database API запущен
   - Проверьте логи в `logs/app_errors.log`

2. **Ошибки при создании устройства:**
   - Проверьте формат адреса
   - Убедитесь, что пользователь зарегистрирован
   - Проверьте подключение к Database API

3. **Проблемы с FSM:**
   - Убедитесь, что состояние очищается после завершения
   - Проверьте обработку отмены операций

---

## 📚 Дополнительные ресурсы

- [aiogram документация](https://docs.aiogram.dev/)
- [Telegram Bot API](https://core.telegram.org/bots/api)
- [Основной README проекта](../README.md)

---

<div align="center">

**Сделано с ❤️ для удобного управления умным домом**

</div>


[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-WebhookAdapter" />

# ErisPulse-WebhookAdapter

**Адаптер ErisPulse Webhook — low-code HTTP-мост к любой системе**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

**Универсальный мостовой адаптер Webhook** для ErisPulse (low-code универсальный мост). Это двунаправленный мостовой адаптер: он принимает сообщения из любой внешней системы в ErisPulse по HTTP и одновременно пересылает сообщения модулей ErisPulse в любую целевую систему по HTTP.

## Назначение адаптера

Каждый «аккаунт» — это независимая **конфигурация моста webhook**:

| Направление | Описание |
|------|------|
| **Входящее (внешняя система → ErisPulse)** | Внешние системы отправляют события по HTTP POST на маршрут webhook, зарегистрированный адаптером; адаптер преобразует их в стандартные события OneBot12 и рассылает |
| **Исходящее (ErisPulse → внешняя система)** | Когда модуль вызывает `adapter.Send.To(...).Text(...)`, адаптер отправляет POST с сообщением на `outgoing_url`, настроенный для аккаунта (т. е. «пользователь подписывает webhook на другую систему, предоставляя API отправки») |

Один аккаунт = один входящий путь + один исходящий URL + один секрет аутентификации.

## Установка

```bash
epsdk install

# Выберите `Adapter`, чтобы установить адаптер `Webhook`
```

## Настройка

Настройка находится в секции `[WebhookAdapter]` файла `config.toml` либо задаётся через конфигурацию адаптеров в Dashboard:

```toml
[WebhookAdapter.accounts.default]
bot_id = "webhook_bot"
callback_path = "/webhook/default"
outgoing_url = "https://example.com/api/receive"   # Сообщения модулей будут отправляться POST сюда
secret = "my-secret-key"                            # Секрет аутентификации (обязателен; пустой запрещает запуск)
detail_type = "private"                             # Тип сессии по умолчанию
enabled = true

# Можно настроить несколько мостовых аккаунтов
[WebhookAdapter.accounts.discord_bridge]
bot_id = "discord_bot_123"
callback_path = "/webhook/discord"
outgoing_url = "https://my-discord-relay.example.com/send"
secret = "another-secret"
detail_type = "group"
enabled = true
```

### Описание полей

| Поле | По умолчанию | Описание |
|------|--------|------|
| `bot_id` | `webhook_bot` | ID идентичности бота, который представляет этот мост (записывается в `self.user_id` события) |
| `callback_path` | `/webhook/{account}` | Входящий путь; поддерживает плейсхолдер `{account}` (автоматически заменяется именем аккаунта) |
| `outgoing_url` | `""` | Исходящий целевой URL; пустой означает только приём без отправки |
| `secret` | `""` | Секрет аутентификации (обязателен): включённые аккаунты с пустым секретом запрещают запуск |
| `detail_type` | `private` | Тип сессии по умолчанию, используется, если во входящем body не указан `detail_type` |

## Входящий протокол (внешняя система → ErisPulse)

### HTTP-запрос

Внешние системы отправляют POST на `{callback_path}/{account}` с JSON body:

```json
{
  "user_id": "xxx",
  "user_nickname": "имя пользователя",
  "group_id": "опционально, ID группы/канала",
  "detail_type": "private или group",
  "message": [{"type": "text", "data": {"text": "содержимое"}}],
  "raw": {}
}
```

- Если `detail_type` не указан, используется значение по умолчанию из настроек аккаунта
- `group_id` предоставляется только для групповых сессий
- `message` — массив стандартных сегментов сообщений OneBot12
- `raw` опционален и сохраняется как есть в `webhook_raw.raw`

### Аутентификация

Входящие запросы должны нести `secret` аккаунта (один из вариантов):

- Header: `X-Webhook-Secret: {secret}`
- Query: `?secret={secret}`

`secret` обязателен: включённый аккаунт с пустым секретом запрещает запуск (ValueError).

### Проверка работоспособности (GET)

При GET-запросе возвращается `{"status":"ok","account":"имя аккаунта"}`; можно использовать для health check.

### Пример входящего запроса

```bash
curl -X POST http://localhost:8000/webhook/default \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: my-secret-key" \
  -d '{
    "user_id": "u123",
    "user_nickname": "тестовый пользователь",
    "detail_type": "private",
    "message": [{"type": "text", "data": {"text": "привет"}}]
  }'
```

Ответ:

```json
{"status": "ok"}
```

### Преобразованное событие OneBot12

```json
{
  "id": "генерируется автоматически",
  "time": 1700000000,
  "type": "message",
  "detail_type": "private",
  "platform": "webhook",
  "self": {"platform": "webhook", "user_id": "webhook_bot"},
  "user_id": "u123",
  "user_nickname": "тестовый пользователь",
  "message": [{"type": "text", "data": {"text": "привет"}}],
  "webhook_raw": {},
  "webhook_account": "default",
  "webhook_raw_type": "message"
}
```

## Исходящий протокол (ErisPulse → внешняя система)

Когда модуль вызывает `Send`, адаптер отправляет POST с сообщением на `outgoing_url` аккаунта:

```json
{
  "target_type": "private|group|user",
  "target_id": "xxx",
  "account": "имя аккаунта",
  "message": [{"type": "text", "data": {"text": "содержимое"}}],
  "timestamp": 1234567890
}
```

Заголовок запроса (если настроен `secret`):

```
X-Webhook-Secret: {secret}
```

Адаптер нормализует ответ исходящей цели в стандартный формат ответа: извлекает поле `message_id` из JSON ответа.

### Пример отправки

```python
from ErisPulse import sdk

# Отправка текста (аккаунт по умолчанию)
await sdk.adapter.webhook.Send.To("user", "target_user_id").Text("привет")

# Отправка через указанный аккаунт
await sdk.adapter.webhook.Send.To("group", "group_123").Using("discord_bridge").Text("групповое сообщение")

# Проброс сырого JSON
await sdk.adapter.webhook.Send.To("user", "u1").Json({"custom": "data"})

# Сырые сегменты сообщений OneBot12
await sdk.adapter.webhook.Send.To("user", "u1").Raw_ob12([
    {"type": "text", "data": {"text": "hello"}}
])
```

## Сценарии использования

### Сценарий 1: интеграция собственной системы

Ваша бизнес-система отправляет пользовательские сообщения в ErisPulse через webhook для обработки и получает ответы обратно:

1. Настройте аккаунт: `callback_path` указывает на ваш входящий путь, `outgoing_url` — на ваш принимающий API
2. Бизнес-система отправляет пользовательские сообщения POST на `callback_path`
3. После обработки модулями ErisPulse ответы отправляются POST на `outgoing_url`

### Сценарий 2: мост для платформ без нативной поддержки

Через промежуточный скрипт-ретранслятор подключите другие платформы (например, собственные IM-системы или внутренние корпоративные системы) к ErisPulse без разработки полноценного адаптера.

### Сценарий 3: ретрансляция webhook

Выступайте ретранслятором сообщений: агрегируйте несколько источников webhook в ErisPulse для единой обработки, затем рассылайте по нескольким целям.

## Документация

- [Возможности платформы](platform-features.ru.md) — детали входящего/исходящего протоколов и сопоставление полей

## Лицензия

MIT
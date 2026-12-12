[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-WebhookAdapter" />

# ErisPulse-WebhookAdapter

**ErisPulse Webhook adapter — a low-code HTTP bridge to any system**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

ErisPulse's **Webhook universal bridge adapter** (a low-code universal bridge). It is a bidirectional bridge adapter: it ingests messages from any external system into ErisPulse via HTTP, while forwarding messages emitted by ErisPulse modules to any target system via HTTP.

## Adapter Positioning

Each "account" is an independent **webhook bridge configuration**:

| Direction | Description |
|-----------|-------------|
| **Inbound (External → ErisPulse)** | External systems POST events to the webhook route registered by the adapter via HTTP; the adapter converts them into standard OneBot12 events and dispatches them |
| **Outbound (ErisPulse → External)** | When a module calls `adapter.Send.To(...).Text(...)`, the adapter POSTs the message to the account's configured `outgoing_url` (i.e., "the user subscribes a webhook to another system, providing a send API") |

One account = one inbound path + one outbound URL + one authentication secret.

## Installation

```bash
epsdk install

# Select `Adapter` to install the `Webhook` adapter
```

## Configuration

Configuration is located in the `[WebhookAdapter]` section of `config.toml`, or via the Dashboard's adapter configuration:

```toml
[WebhookAdapter.accounts.default]
bot_id = "webhook_bot"
callback_path = "/webhook/default"
outgoing_url = "https://example.com/api/receive"   # Module messages will be POSTed here
secret = "my-secret-key"                            # Authentication secret (required; empty refuses startup)
detail_type = "private"                             # Default session type
enabled = true

# Multiple bridge accounts can be configured
[WebhookAdapter.accounts.discord_bridge]
bot_id = "discord_bot_123"
callback_path = "/webhook/discord"
outgoing_url = "https://my-discord-relay.example.com/send"
secret = "another-secret"
detail_type = "group"
enabled = true
```

### Field Description

| Field | Default | Description |
|-------|---------|-------------|
| `bot_id` | `webhook_bot` | The bot identity ID represented by this bridge (written into the event's `self.user_id`) |
| `callback_path` | `/webhook/{account}` | Inbound path; supports the `{account}` placeholder (auto-replaced with the account name) |
| `outgoing_url` | `""` | Outbound target URL; empty means inbound only, no sending |
| `secret` | `""` | Authentication secret (required); enabled accounts with empty secret refuse startup |
| `detail_type` | `private` | Default session type, used when the inbound body does not specify `detail_type` |

## Inbound Protocol (External → ErisPulse)

### HTTP Request

External systems POST to `{callback_path}/{account}` with a JSON body:

```json
{
  "user_id": "xxx",
  "user_nickname": "username",
  "group_id": "optional, group/channel ID",
  "detail_type": "private or group",
  "message": [{"type": "text", "data": {"text": "content"}}],
  "raw": {}
}
```

- When `detail_type` is not provided, the account's configured default is used
- `group_id` is only provided for group sessions
- `message` is an array of standard OneBot12 message segments
- `raw` is optional and stored as-is in `webhook_raw.raw`

### Authentication

Inbound requests must carry the account `secret` (one of the following):

- Header: `X-Webhook-Secret: {secret}`
- Query: `?secret={secret}`

`secret` is required: an enabled account with an empty secret refuses startup (ValueError).

### Health Check (GET)

On receiving a GET request, returns `{"status":"ok","account":"account_name"}`, which can be used for health checks.

### Inbound Example

```bash
curl -X POST http://localhost:8000/webhook/default \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: my-secret-key" \
  -d '{
    "user_id": "u123",
    "user_nickname": "test_user",
    "detail_type": "private",
    "message": [{"type": "text", "data": {"text": "hello"}}]
  }'
```

Response:

```json
{"status": "ok"}
```

### Converted OneBot12 Event

```json
{
  "id": "auto-generated",
  "time": 1700000000,
  "type": "message",
  "detail_type": "private",
  "platform": "webhook",
  "self": {"platform": "webhook", "user_id": "webhook_bot"},
  "user_id": "u123",
  "user_nickname": "test_user",
  "message": [{"type": "text", "data": {"text": "hello"}}],
  "webhook_raw": {},
  "webhook_account": "default",
  "webhook_raw_type": "message"
}
```

## Outbound Protocol (ErisPulse → External)

When a module calls `Send`, the adapter POSTs the message to the account's `outgoing_url`:

```json
{
  "target_type": "private|group|user",
  "target_id": "xxx",
  "account": "account_name",
  "message": [{"type": "text", "data": {"text": "content"}}],
  "timestamp": 1234567890
}
```

Request header (if `secret` is configured):

```
X-Webhook-Secret: {secret}
```

The adapter normalizes the response returned by the outbound target into a standard response format: it extracts the `message_id` field from the response JSON.

### Send Example

```python
from ErisPulse import sdk

# Send text (using the default account)
await sdk.adapter.webhook.Send.To("user", "target_user_id").Text("hello")

# Send via a specific account
await sdk.adapter.webhook.Send.To("group", "group_123").Using("discord_bridge").Text("group message")

# Raw JSON passthrough
await sdk.adapter.webhook.Send.To("user", "u1").Json({"custom": "data"})

# OneBot12 raw message segments
await sdk.adapter.webhook.Send.To("user", "u1").Raw_ob12([
    {"type": "text", "data": {"text": "hello"}}
])
```

## Use Cases

### Scenario 1: Integrating Your Own System

Your business system pushes user messages to ErisPulse via webhook for processing, then receives them back:

1. Configure an account with `callback_path` pointing to your inbound path, and `outgoing_url` pointing to your receiving API
2. The business system POSTs user messages to `callback_path`
3. After ErisPulse modules process them, reply messages are POSTed to `outgoing_url`

### Scenario 2: Bridging Non-Natively Supported Platforms

Through an intermediate relay script, connect other platforms (such as self-built IM or enterprise internal systems) to ErisPulse without developing a full adapter.

### Scenario 3: Webhook Relay

Act as a message relay: aggregate multiple webhook sources into ErisPulse for unified processing, then dispatch to multiple targets.

## Documentation

- [Platform Features](platform-features.en.md) — Inbound/outbound protocol details and field mappings

## License

MIT
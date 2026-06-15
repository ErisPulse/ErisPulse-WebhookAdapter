[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Webhook Universal Bridge Adapter Platform Features

WebhookAdapter is a protocol-level bidirectional bridge adapter, not bound to any specific platform: inbound converts JSON POSTed by external systems into OneBot12 events; outbound converts module Send calls into POSTs to external systems.

---

## Document Info

- Module version: 4.3.2
- Maintainer: ErisPulse
- Last updated: 2026-11-10

## Basic Info

- Platform overview: any system capable of making HTTP requests can connect to ErisPulse through this adapter
- Adapter name: WebhookAdapter
- Platform identifier: `webhook`
- Multi-account support: each account is an independent bridge configuration (bot_id / callback_path / outgoing_url / secret)
- Framework requirement: soft dependency `ErisPulse>=2.7.1` (runtime detection notice, not enforced)

## Integrated Platform Capabilities

- **Inbound**: external system POSTs to callback_path → converted into OneBot12 events (json/text segments passed through)
- **Outbound**: module Send → POST to outgoing_url (dual bridge)
- **API**: bridge identity info and running status (minimal set)

## v5 Paradigm Update (4.2.0)

- **Minimal Api DSL set**: get_self_info/get_status/get_version/get_supported_actions
- **Framework soft dependency**: runtime detection of ErisPulse>=2.7.1 with a notice; version log printed at startup
- Import paths updated to Core.Bases

## Standardization Alignment (4.3.2)

Response structures and error codes follow the API response specification.

### Event fields

- **Message events now carry a top-level `message_id`**: the inbound body's `message_id` is passed through first, with a uuid fallback when missing (avoids downstream dedup/reply by message_id seeing empty values)
- **`self.account_id` injected into events** (account name): in multi-account scenarios `event.reply()` automatically routes to the account that accepted the event
- **`alt_message` empty-string fallback**: an empty string is filled in when not provided inbound, keeping standard fields complete
- **JSON segment renamed to `webhook_json`**: bare `json` segments without a platform prefix are uniformly normalized to `webhook_json` (following the platform extension segment naming rule)
- The Converter reuses the framework `BaseConverter` (common fields are built uniformly by `build_base_event`)
- `get_self_info` now includes standard fields: `user_id` (account bot_id) / `user_name` / `user_displayname` (`webhook:{account name}`)

### Error code specification

| retcode | Meaning | Description |
|---------|------|------|
| 0 | Success | — |
| 33001 | Network error | Outbound POST to the target failed (connection/timeout, etc.) |
| 10003 | Parameter error | Outbound URL not configured, missing parameters, etc. |

### Accounts and multi-account

- `call_api` supports dual-compatible account fields: `account_id` (standard name) / `_account_id` (legacy name); the framework ApiDSL (`Api.Using(...)`) adapts automatically
- `Send` reads `send_context` (event account fallback): when `Send` is called from an event context, it defaults to the originating account

## Overview

The Webhook adapter is a **protocol-level bridge**, not bound to any specific platform. It sends and receives messages over HTTP, so any system capable of making HTTP requests can connect to ErisPulse.

```
Inbound direction                       Outbound direction
─────────────────                       ──────────────────
External system                         ErisPulse module
   │                                       │
   │ POST JSON                             │ Send.Text(...)
   ▼                                       ▼
┌──────────────────────────────────────────────────┐
│              WebhookAdapter                       │
│  ┌──────────────────┐   ┌──────────────────┐    │
│  │ Inbound route    │   │ Outbound forward │    │
│  │ GET  (health)    │   │ client.post()    │    │
│  │ POST (events)    │   │ → outgoing_url   │    │
│  └────────┬─────────┘   └────────▲─────────┘    │
│           │                      │               │
│           ▼                      │               │
│  ┌──────────────────┐   ┌──────────────────┐    │
│  │ WebhookConverter │   │ Send class       │    │
│  │ JSON → OneBot12  │   │ segments → JSON  │    │
│  └────────┬─────────┘   └────────▲─────────┘    │
└───────────┼──────────────────────┼───────────────┘
            ▼                      │
     adapter.emit(event)    call_api("send_message")
            │                      │
            ▼                      │
       ErisPulse event system ◄────┘
```

## Multi-Account Model

Each account is an independent bridge configuration; they do not interfere with each other:

| Account | bot_id | callback_path | outgoing_url | secret |
|------|--------|---------------|--------------|--------|
| `default` | `webhook_bot` | `/webhook/default` | `https://a.com/recv` | `key1` |
| `discord` | `discord_bot` | `/webhook/discord` | `https://b.com/send` | `key2` |

At startup each account registers its route independently and emits connect independently.

### Account configuration fields

| Field | Required | Description |
|------|------|------|
| `bot_id` | No | Bot identity ID (represented by this bridge) |
| `callback_path` | No | Inbound callback path (supports the `{account}` placeholder) |
| `outgoing_url` | No | Outbound target URL (module messages are POSTed to this address) |
| `secret` | Yes | Authentication secret (required; enabled accounts with an empty secret refuse startup; stored encrypted in the configuration panel) |

## Inbound Protocol

### 1. Health check (GET)

- **Path**: `{callback_path}`
- **Method**: `GET`
- **Authentication**: none
- **Response**:

```json
{"status": "ok", "account": "default"}
```

### 2. Receive events (POST)

- **Path**: `{callback_path}`
- **Method**: `POST`
- **Content-Type**: `application/json`
- **Authentication** (secret required): Header `X-Webhook-Secret` or Query `?secret=`

#### Request body

```json
{
  "user_id": "u123",
  "user_nickname": "username",
  "group_id": "group ID (group sessions only)",
  "detail_type": "private",
  "message_id": "optional, passed through as the event message_id (uuid generated when missing)",
  "alt_message": "optional, plain-text fallback",
  "message": [
    {"type": "text", "data": {"text": "message content"}}
  ],
  "raw": {}
}
```

| Field | Required | Description |
|------|------|------|
| `user_id` | Yes | Sender ID |
| `user_nickname` | No | Sender nickname |
| `group_id` | No | Group/channel ID (provided for group sessions) |
| `detail_type` | No | Session type (`private`/`group`); account default when omitted |
| `message_id` | No | Message ID, passed through as the event's top-level `message_id` (uuid fallback when missing) |
| `alt_message` | No | Plain-text fallback; empty-string fallback when missing |
| `message` | Yes | OneBot12 message segment array |
| `raw` | No | Raw data, stored as-is in `webhook_raw` |

#### Response

```json
{"status": "ok"}
```

Error responses carry HTTP status codes:

| Status code | Meaning |
|--------|------|
| 400 | Invalid JSON / body is not an object |
| 401 | Authentication failed |
| 404 | Unknown account |
| 500 | Event dispatch failed |

### 3. Field mapping (inbound JSON → OneBot12 event)

| Inbound JSON | OneBot12 event field | Description |
|-----------|-------------------|------|
| — | `id` | Auto-generated |
| — | `time` | Current Unix timestamp (seconds) |
| — | `type` | Fixed `message` |
| `detail_type` | `detail_type` | Account default when omitted |
| — | `platform` | Fixed `webhook` |
| — | `self.platform` | Fixed `webhook` |
| — | `self.user_id` | Account `bot_id` |
| — | `self.account_id` | Account name (injected in 4.3.2, multi-account routing) |
| `user_id` | `user_id` | Passed through |
| `user_nickname` | `user_nickname` | Passed through (optional) |
| `group_id` | `group_id` | Passed through (optional) |
| `message_id` | `message_id` | Passed through, uuid fallback when missing (4.3.2) |
| `alt_message` | `alt_message` | Passed through, empty-string fallback when missing (4.3.2) |
| `message` | `message` | Passed through |
| Full body | `webhook_raw` | Original request |
| Account name | `webhook_account` | Name of the account that produced the event |
| `type` or `message` | `webhook_raw_type` | Original event type |

> Bare `json` segments (`{"type": "json", ...}`) are normalized to `webhook_json` segments on both inbound and outbound sides.

## Outbound Protocol

### 1. Send messages

When a module calls `Send.To(...).Text(...)` or similar methods, the adapter POSTs to `outgoing_url`:

- **Method**: `POST`
- **Content-Type**: `application/json`
- **Authentication header** (secret required): `X-Webhook-Secret: {secret}`

#### Request body

```json
{
  "target_type": "private",
  "target_id": "target_user_id",
  "account": "default",
  "message": [
    {"type": "text", "data": {"text": "message content"}}
  ],
  "timestamp": 1700000000
}
```

| Field | Description |
|------|------|
| `target_type` | Target type (from `Send.To(type, id)`); account default when omitted |
| `target_id` | Target ID (from `Send.To`) |
| `account` | Sending account name |
| `message` | OneBot12 message segment array |
| `timestamp` | Send timestamp (seconds) |

### 2. Response normalization

The adapter normalizes the response returned by the outbound target into the ErisPulse standard response format:

```json
{
  "status": "ok",
  "retcode": 0,
  "data": {"message_id": "...", ...},
  "message_id": "...",
  "message": "",
  "webhook_raw": {}
}
```

The message ID is extracted from the `message_id` field of the target response JSON. If the target does not return `message_id`, it is an empty string.

On request failure an error response is returned (`status: "failed"`, `retcode: 33001`).

## Send Methods

| Method | Description |
|------|------|
| `Text(text)` | Send text, wrapped as `[{"type":"text","data":{"text":text}}]` |
| `Image(file)` | Send an image, wrapped as `[{"type":"image","data":{"file":file}}]` |
| `Raw_ob12(message)` | Send raw OneBot12 message segments |
| `Json(data)` | Raw JSON passthrough, wrapped as `[{"type":"webhook_json","data":{"raw":data}}]` |

The `At` / `AtAll` / `Reply` modifiers are provided by the framework base class and merged into message segments via `_apply_modifiers`.

## Event Extension Methods (WebhookEventMixin)

| Method | Description |
|------|------|
| `get_raw_data()` | Get the original request body (`webhook_raw`) |
| `get_detail_type()` | Get the session type |
| `get_webhook_account()` | Get the name of the account that produced the event |

## Feature Matrix

| Feature | Support |
|------|----------|
| Multi-account | Yes — Independent bridge per account |
| Inbound authentication | Yes — Header / Query dual mode |
| Health check | Yes — GET returns status |
| Outbound authentication | Yes — Header carries secret |
| OneBot12 standard events | Yes — Complete standard fields |
| Meta events | Yes — connect / disconnect |
| Route discovery | Yes — Registered under the `webhook` namespace |
| WebSocket | No — HTTP only |
| Media upload | No — Passed through via URL; binary is not proxied |

## Notes

1. **One-way outbound**: if `outgoing_url` is empty, the account only receives inbound; send operations return an error (`retcode: 10003`)
2. **Secret security**: `secret` is stored encrypted in the configuration (metadata secret); HTTPS is recommended for transport
3. **Unique paths**: the `callback_path` of multiple accounts must differ from each other to avoid route conflicts
4. **Idempotency**: the adapter does not guarantee inbound event deduplication; external systems should handle retries themselves
5. **Timeouts**: outbound requests use the ErisPulse built-in `client` and inherit the global timeout configuration
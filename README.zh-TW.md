[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-WebhookAdapter" />

# ErisPulse-WebhookAdapter

**ErisPulse Webhook 適配器 — 低代碼 HTTP 萬能橋，接入任意系統**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

ErisPulse 的 **Webhook 通用橋接適配器**（低代碼萬能橋）。它是一個雙向橋接適配器：把任意外部系統的訊息透過 HTTP 接入 ErisPulse，同時把 ErisPulse 模組發出的訊息透過 HTTP 轉發給任意目標系統。

## 適配器定位

每個「帳戶」即一個獨立的 **webhook 橋接配置**：

| 方向 | 說明 |
|------|------|
| **入站（外部 → ErisPulse）** | 外部系統透過 HTTP POST 把事件發到適配器註冊的 webhook 路由，適配器轉換為 OneBot12 標準事件並分發 |
| **出站（ErisPulse → 外部）** | 模組呼叫 `adapter.Send.To(...).Text(...)` 時，適配器把訊息 POST 到帳戶配置的 `outgoing_url`（即"用戶訂閱 webhook 到其他系統，提供發送 api"） |

一個帳戶 = 一個入站路徑 + 一個出站 URL + 一個鑑權金鑰。

## 安裝

```bash
epsdk install

# 選擇 `適配器` 安裝 `Webhook` 適配器
```

## 配置

配置位於 `config.toml` 的 `[WebhookAdapter]` 段，或透過 Dashboard 的適配器配置進行配置：

```toml
[WebhookAdapter.accounts.default]
bot_id = "webhook_bot"
callback_path = "/webhook/default"
outgoing_url = "https://example.com/api/receive"   # 模組發訊息會 POST 到這裡
secret = "my-secret-key"                            # 鑑權金鑰（必填，留空拒絕啟動）
detail_type = "private"                             # 預設會話類型
enabled = true

# 可以配置多個橋接帳戶
[WebhookAdapter.accounts.discord_bridge]
bot_id = "discord_bot_123"
callback_path = "/webhook/discord"
outgoing_url = "https://my-discord-relay.example.com/send"
secret = "another-secret"
detail_type = "group"
enabled = true
```

### 欄位說明

| 欄位 | 預設值 | 說明 |
|------|--------|------|
| `bot_id` | `webhook_bot` | 該橋接代表的機器人身分 ID（寫入事件的 `self.user_id`） |
| `callback_path` | `/webhook/{account}` | 入站路徑，支援 `{account}` 佔位符（自動替換為帳戶名） |
| `outgoing_url` | `""` | 出站目標 URL，留空則僅入站不發送 |
| `secret` | `""` | 鑑權金鑰（必填）：留空的啟用帳戶拒絕啟動 |
| `detail_type` | `private` | 預設會話類型，入站 body 未指定 `detail_type` 時使用 |

## 入站協定（外部 → ErisPulse）

### HTTP 請求

外部系統 POST 到 `{callback_path}/{account}`，body 為 JSON：

```json
{
  "user_id": "xxx",
  "user_nickname": "用戶名",
  "group_id": "可選，群組/頻道ID",
  "detail_type": "private 或 group",
  "message": [{"type": "text", "data": {"text": "內容"}}],
  "raw": {}
}
```

- `detail_type` 未提供時使用帳戶配置的預設值
- `group_id` 僅在群組會話時提供
- `message` 為 OneBot12 標準訊息段數組
- `raw` 可選，原樣存入 `webhook_raw.raw`

### 鑑權

入站請求需攜帶帳戶 `secret`（二選一）：

- Header：`X-Webhook-Secret: {secret}`
- Query：`?secret={secret}`

`secret` 為必填項：啟用帳戶留空時適配器拒絕啟動（ValueError）。

### 健康檢查（GET）

收到 GET 請求時返回 `{"status":"ok","account":"帳戶名"}`，可用於健康檢查。

### 入站範例

```bash
curl -X POST http://localhost:8000/webhook/default \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: my-secret-key" \
  -d '{
    "user_id": "u123",
    "user_nickname": "測試用戶",
    "detail_type": "private",
    "message": [{"type": "text", "data": {"text": "你好"}}]
  }'
```

響應：

```json
{"status": "ok"}
```

### 轉換後的 OneBot12 事件

```json
{
  "id": "自動生成",
  "time": 1700000000,
  "type": "message",
  "detail_type": "private",
  "platform": "webhook",
  "self": {"platform": "webhook", "user_id": "webhook_bot"},
  "user_id": "u123",
  "user_nickname": "測試用戶",
  "message": [{"type": "text", "data": {"text": "你好"}}],
  "webhook_raw": {},
  "webhook_account": "default",
  "webhook_raw_type": "message"
}
```

## 出站協定（ErisPulse → 外部）

模組呼叫 `Send` 時，適配器把訊息 POST 到帳戶的 `outgoing_url`：

```json
{
  "target_type": "private|group|user",
  "target_id": "xxx",
  "account": "帳戶名",
  "message": [{"type": "text", "data": {"text": "內容"}}],
  "timestamp": 1234567890
}
```

請求頭（若配置了 `secret`）：

```
X-Webhook-Secret: {secret}
```

適配器會把出站目標返回的響應標準化為標準響應格式：從響應 JSON 中提取 `message_id` 欄位。

### 發送範例

```python
from ErisPulse import sdk

# 發送文本（使用預設帳戶）
await sdk.adapter.webhook.Send.To("user", "target_user_id").Text("你好")

# 指定帳戶發送
await sdk.adapter.webhook.Send.To("group", "group_123").Using("discord_bridge").Text("群訊息")

# 原始 JSON 透傳
await sdk.adapter.webhook.Send.To("user", "u1").Json({"custom": "data"})

# OneBot12 原始訊息段
await sdk.adapter.webhook.Send.To("user", "u1").Raw_ob12([
    {"type": "text", "data": {"text": "hello"}}
])
```

## 使用場景

### 場景一：接入自有系統

你的業務系統透過 webhook 把用戶訊息推給 ErisPulse 處理，處理後再回傳：

1. 配置一個帳戶，`callback_path` 指向你的入站路徑，`outgoing_url` 指向你的接收 API
2. 業務系統把用戶訊息 POST 到 `callback_path`
3. ErisPulse 模組處理後，回覆訊息會 POST 到 `outgoing_url`

### 場景二：橋接非原生支援的平台

透過中間轉發腳本，把其他平台（如自建 IM、企業內部系統）接入 ErisPulse，無需開發完整適配器。

### 場景三：Webhook 中繼

作為訊息中繼，把多個 webhook 源匯聚到 ErisPulse 統一處理，再分發給多個目標。

## 文件

- [平台特性說明](platform-features.md) — 入站/出站協定詳解與欄位映射

## 許可證

MIT
[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-WebhookAdapter" />

# ErisPulse-WebhookAdapter

**ErisPulse Webhook アダプター — あらゆるシステムをつなぐローコード HTTP ブリッジ**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

ErisPulse の **Webhook 汎用ブリッジアダプター**（ローコード汎用ブリッジ）。双方向ブリッジアダプターであり、任意の外部システムのメッセージを HTTP で ErisPulse に取り込みつつ、ErisPulse モジュールが発したメッセージを HTTP で任意のターゲットシステムに転送する。

## アダプターの位置づけ

各「アカウント」は独立した **webhook ブリッジ設定**である：

| 方向 | 説明 |
|------|------|
| **インバウンド（外部 → ErisPulse）** | 外部システムがアダプターの登録した webhook ルートに HTTP POST でイベントを送信し、アダプターが OneBot12 標準イベントに変換して配信する |
| **アウトバウンド（ErisPulse → 外部）** | モジュールが `adapter.Send.To(...).Text(...)` を呼び出すと、アダプターはアカウント設定の `outgoing_url` にメッセージを POST する（いわゆる「ユーザーが他システムに webhook をサブスクライブし、送信 API を提供する」形） |

1 アカウント = 1 インバウンドパス + 1 アウトバウンド URL + 1 認証シークレット。

## インストール

```bash
epsdk install

# `Adapter` を選択して `Webhook` アダプターをインストール
```

## 設定

設定は `config.toml` の `[WebhookAdapter]` セクション、または Dashboard のアダプター設定から行う：

```toml
[WebhookAdapter.accounts.default]
bot_id = "webhook_bot"
callback_path = "/webhook/default"
outgoing_url = "https://example.com/api/receive"   # モジュールのメッセージはここに POST される
secret = "my-secret-key"                            # 認証シークレット（必須。空なら起動を拒否）
detail_type = "private"                             # デフォルトセッションタイプ
enabled = true

# 複数のブリッジアカウントを設定可能
[WebhookAdapter.accounts.discord_bridge]
bot_id = "discord_bot_123"
callback_path = "/webhook/discord"
outgoing_url = "https://my-discord-relay.example.com/send"
secret = "another-secret"
detail_type = "group"
enabled = true
```

### フィールド説明

| フィールド | デフォルト | 説明 |
|------|--------|------|
| `bot_id` | `webhook_bot` | このブリッジが表すボット識別 ID（イベントの `self.user_id` に書き込まれる） |
| `callback_path` | `/webhook/{account}` | インバウンドパス。`{account}` プレースホルダー対応（アカウント名に自動置換） |
| `outgoing_url` | `""` | アウトバウンドターゲット URL。空ならインバウンドのみで送信しない |
| `secret` | `""` | 認証シークレット（必須）：空の有効アカウントは起動を拒否 |
| `detail_type` | `private` | デフォルトセッションタイプ。インバウンド body に `detail_type` がない場合に使用 |

## インバウンドプロトコル（外部 → ErisPulse）

### HTTP リクエスト

外部システムは `{callback_path}/{account}` に JSON body で POST する：

```json
{
  "user_id": "xxx",
  "user_nickname": "ユーザー名",
  "group_id": "任意、グループ/チャンネルID",
  "detail_type": "private または group",
  "message": [{"type": "text", "data": {"text": "内容"}}],
  "raw": {}
}
```

- `detail_type` 未指定時はアカウント設定のデフォルト値を使用
- `group_id` はグループセッション時のみ提供
- `message` は OneBot12 標準メッセージセグメントの配列
- `raw` は任意で、そのまま `webhook_raw.raw` に格納

### 認証

インバウンドリクエストにはアカウントの `secret` が必要（いずれか一方）：

- Header：`X-Webhook-Secret: {secret}`
- Query：`?secret={secret}`

`secret` は必須：有効アカウントで空の場合、アダプターは起動を拒否する（ValueError）。

### ヘルスチェック（GET）

GET リクエストを受けると `{"status":"ok","account":"アカウント名"}` を返す。ヘルスチェックに利用可能。

### インバウンド例

```bash
curl -X POST http://localhost:8000/webhook/default \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: my-secret-key" \
  -d '{
    "user_id": "u123",
    "user_nickname": "テストユーザー",
    "detail_type": "private",
    "message": [{"type": "text", "data": {"text": "こんにちは"}}]
  }'
```

レスポンス：

```json
{"status": "ok"}
```

### 変換後の OneBot12 イベント

```json
{
  "id": "自動生成",
  "time": 1700000000,
  "type": "message",
  "detail_type": "private",
  "platform": "webhook",
  "self": {"platform": "webhook", "user_id": "webhook_bot"},
  "user_id": "u123",
  "user_nickname": "テストユーザー",
  "message": [{"type": "text", "data": {"text": "こんにちは"}}],
  "webhook_raw": {},
  "webhook_account": "default",
  "webhook_raw_type": "message"
}
```

## アウトバウンドプロトコル（ErisPulse → 外部）

モジュールが `Send` を呼び出すと、アダプターはアカウントの `outgoing_url` にメッセージを POST する：

```json
{
  "target_type": "private|group|user",
  "target_id": "xxx",
  "account": "アカウント名",
  "message": [{"type": "text", "data": {"text": "内容"}}],
  "timestamp": 1234567890
}
```

リクエストヘッダー（`secret` 設定時）：

```
X-Webhook-Secret: {secret}
```

アダプターはアウトバウンドターゲットのレスポンスを標準レスポンス形式に正規化する：レスポンス JSON から `message_id` フィールドを抽出する。

### 送信例

```python
from ErisPulse import sdk

# テキスト送信（デフォルトアカウント使用）
await sdk.adapter.webhook.Send.To("user", "target_user_id").Text("こんにちは")

# アカウントを指定して送信
await sdk.adapter.webhook.Send.To("group", "group_123").Using("discord_bridge").Text("グループメッセージ")

# 生 JSON のパススルー
await sdk.adapter.webhook.Send.To("user", "u1").Json({"custom": "data"})

# OneBot12 生メッセージセグメント
await sdk.adapter.webhook.Send.To("user", "u1").Raw_ob12([
    {"type": "text", "data": {"text": "hello"}}
])
```

## ユースケース

### シナリオ 1：自社システムの統合

業務システムが webhook でユーザーメッセージを ErisPulse に送って処理し、処理結果を受け取る：

1. アカウントを設定し、`callback_path` をインバウンドパスに、`outgoing_url` を受信 API に向ける
2. 業務システムがユーザーメッセージを `callback_path` に POST する
3. ErisPulse モジュールの処理後、返信メッセージが `outgoing_url` に POST される

### シナリオ 2：ネイティブ非対応プラットフォームのブリッジ

中間中継スクリプトを介して、他プラットフォーム（自社構築 IM や企業内システムなど）を完全なアダプター開発なしに ErisPulse へ接続する。

### シナリオ 3：Webhook リレー

メッセージリレーとして、複数の webhook ソースを ErisPulse に集約して統一処理し、複数のターゲットに配信する。

## ドキュメント

- [プラットフォーム機能](platform-features.ja.md) — インバウンド/アウトバウンドプロトコルの詳細とフィールドマッピング

## ライセンス

MIT
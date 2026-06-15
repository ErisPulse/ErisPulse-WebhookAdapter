[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Webhook 汎用ブリッジアダプター プラットフォーム機能ドキュメント

WebhookAdapter はプロトコルレベルの双方向ブリッジアダプターで、特定のプラットフォームに縛られない：インバウンドは外部システムが POST した JSON を OneBot12 イベントに変換し、アウトバウンドはモジュールの Send を外部システムへの POST に変換する。

---

## ドキュメント情報

- 対応モジュールバージョン: 4.3.2
- メンテナー: ErisPulse
- 最終更新: 2026-11-10

## 基本情報

- プラットフォーム概要：HTTP リクエストを発信できる任意のシステムが本アダプター経由で ErisPulse に接続可能
- アダプター名：WebhookAdapter
- プラットフォーム識別子：`webhook`
- マルチアカウント対応：各アカウントは独立したブリッジ設定（bot_id / callback_path / outgoing_url / secret）
- フレームワーク要件：ソフト依存 `ErisPulse>=2.7.1`（実行時検出で通知、強制ではない）

## 接続済みプラットフォーム能力

- **インバウンド**：外部システムが callback_path に POST → OneBot12 イベントに変換（json/text セグメントは透過）
- **アウトバウンド**：モジュール Send → outgoing_url に POST（双方向ブリッジ）
- **API**：ブリッジ識別情報と実行状態（最小セット）

## v5 パラダイム更新（4.2.0）

- **Api DSL 最小セット**：get_self_info/get_status/get_version/get_supported_actions
- **フレームワークソフト依存**：実行時に ErisPulse>=2.7.1 を検出して通知。起動時にバージョンログを出力
- インポートパスを Core.Bases に更新

## 標準化アラインメント（4.3.2）

レスポンス構造とエラーコードは API レスポンス仕様に準拠する。

### イベントフィールド

- **メッセージイベントにトップレベル `message_id` を補完**：インバウンド body の `message_id` を優先透過し、欠落時は uuid でフォールバック（下流が message_id で重複排除/返信する際に空値を掴むのを回避）
- **イベントに `self.account_id` を注入**（アカウント名）：マルチアカウント環境で `event.reply()` が当該イベントを受理したアカウントに自動ルーティング
- **`alt_message` 空文字フォールバック**：インバウンドで未提供時は空文字を補い、標準フィールドの完全性を保証
- **JSON セグメント名を `webhook_json` に変更**：プラットフォームプレフィックスのない裸の `json` セグメントは一律 `webhook_json` に正規化（プラットフォーム拡張セグメント命名規則に準拠）
- Converter はフレームワークの `BaseConverter` を再利用（共通フィールドは `build_base_event` が統一的に構築）
- `get_self_info` に標準フィールドを補完：`user_id`（アカウント bot_id）/ `user_name` / `user_displayname`（`webhook:{アカウント名}`）

### エラーコード仕様

| retcode | 意味 | 説明 |
|---------|------|------|
| 0 | 成功 | — |
| 33001 | ネットワークエラー | アウトバウンド POST のターゲット失敗（接続/タイムアウトなど） |
| 10003 | パラメーターエラー | アウトバウンド URL 未設定、パラメーター欠落など |

### アカウントとマルチアカウント

- `call_api` はアカウントフィールドの二重互換に対応：`account_id`（標準名）/ `_account_id`（旧名）。フレームワーク ApiDSL（`Api.Using(...)`）が自動適応
- `Send` は `send_context` を読み取る（イベントアカウントのフォールバック）：イベントコンテキストから `Send` を呼び出すとデフォルトで送信元アカウントにフォールバック

## 概要

Webhook アダプターは**プロトコルレベルのブリッジ**であり、特定のプラットフォームに縛られない。HTTP でメッセージを送受信し、HTTP リクエストを発信できる任意のシステムを ErisPulse に接続可能にする。

```
インバウンド方向                          アウトバウンド方向
──────────────                          ──────────────
外部システム                             ErisPulse モジュール
   │                                       │
   │ POST JSON                             │ Send.Text(...)
   ▼                                       ▼
┌──────────────────────────────────────────────────┐
│              WebhookAdapter                       │
│  ┌──────────────────┐   ┌──────────────────┐    │
│  │ インバウンドルート │   │ アウトバウンド転送 │    │
│  │ GET  (ヘルスチェック)│  │ client.post()    │    │
│  │ POST (イベント受信) │   │ → outgoing_url   │    │
│  └────────┬─────────┘   └────────▲─────────┘    │
│           │                      │               │
│           ▼                      │               │
│  ┌──────────────────┐   ┌──────────────────┐    │
│  │ WebhookConverter │   │ Send クラス       │    │
│  │ JSON → OneBot12  │   │ セグメント → JSON  │    │
│  └────────┬─────────┘   └────────▲─────────┘    │
└───────────┼──────────────────────┼───────────────┘
            ▼                      │
     adapter.emit(event)    call_api("send_message")
            │                      │
            ▼                      │
       ErisPulse イベントシステム ◄──┘
```

## マルチアカウントモデル

各アカウントは独立したブリッジ設定で、互いに干渉しない：

| アカウント | bot_id | callback_path | outgoing_url | secret |
|------|--------|---------------|--------------|--------|
| `default` | `webhook_bot` | `/webhook/default` | `https://a.com/recv` | `key1` |
| `discord` | `discord_bot` | `/webhook/discord` | `https://b.com/send` | `key2` |

各アカウントは起動時に独立してルートを登録し、独立して connect を emit する。

### アカウント設定フィールド

| フィールド | 必須 | 説明 |
|------|------|------|
| `bot_id` | いいえ | ボット識別 ID（このブリッジが表す識別子） |
| `callback_path` | いいえ | インバウンドコールバックパス（`{account}` プレースホルダー対応） |
| `outgoing_url` | いいえ | アウトバウンドターゲット URL（モジュールのメッセージ送信時にこのアドレスへ POST） |
| `secret` | はい | 認証シークレット（必須。空の有効アカウントは起動を拒否。設定パネルでは暗号化して保存） |

## インバウンドプロトコル

### 1. ヘルスチェック（GET）

- **パス**：`{callback_path}`
- **メソッド**：`GET`
- **認証**：なし
- **レスポンス**：

```json
{"status": "ok", "account": "default"}
```

### 2. イベント受信（POST）

- **パス**：`{callback_path}`
- **メソッド**：`POST`
- **Content-Type**：`application/json`
- **認証**（secret 必須）：Header `X-Webhook-Secret` または Query `?secret=`

#### リクエスト Body

```json
{
  "user_id": "u123",
  "user_nickname": "ユーザー名",
  "group_id": "グループID（グループセッションのみ）",
  "detail_type": "private",
  "message_id": "任意、イベント message_id として透過（欠落時は uuid 自動生成）",
  "alt_message": "任意、プレーンテキストのフォールバック",
  "message": [
    {"type": "text", "data": {"text": "メッセージ内容"}}
  ],
  "raw": {}
}
```

| フィールド | 必須 | 説明 |
|------|------|------|
| `user_id` | はい | 送信者 ID |
| `user_nickname` | いいえ | 送信者ニックネーム |
| `group_id` | いいえ | グループ/チャンネル ID（グループセッション時に提供） |
| `detail_type` | いいえ | セッションタイプ（`private`/`group`）。省略時はアカウントデフォルト |
| `message_id` | いいえ | メッセージ ID。イベントトップレベル `message_id` として透過（欠落時は uuid フォールバック） |
| `alt_message` | いいえ | プレーンテキストのフォールバック。欠落時は空文字フォールバック |
| `message` | はい | OneBot12 メッセージセグメント配列 |
| `raw` | いいえ | 生データ。そのまま `webhook_raw` に格納 |

#### レスポンス

```json
{"status": "ok"}
```

エラーレスポンスには HTTP ステータスコードが付く：

| ステータスコード | 意味 |
|--------|------|
| 400 | 無効な JSON / body がオブジェクトでない |
| 401 | 認証失敗 |
| 404 | 不明なアカウント |
| 500 | イベント配信失敗 |

### 3. フィールドマッピング（インバウンド JSON → OneBot12 イベント）

| インバウンド JSON | OneBot12 イベントフィールド | 説明 |
|-----------|-------------------|------|
| — | `id` | 自動生成 |
| — | `time` | 現在の Unix タイムスタンプ（秒） |
| — | `type` | 固定 `message` |
| `detail_type` | `detail_type` | 省略時はアカウントデフォルト値 |
| — | `platform` | 固定 `webhook` |
| — | `self.platform` | 固定 `webhook` |
| — | `self.user_id` | アカウント `bot_id` |
| — | `self.account_id` | アカウント名（4.3.2 で注入、マルチアカウントルーティング） |
| `user_id` | `user_id` | 透過 |
| `user_nickname` | `user_nickname` | 透過（任意） |
| `group_id` | `group_id` | 透過（任意） |
| `message_id` | `message_id` | 透過、欠落時は uuid フォールバック（4.3.2） |
| `alt_message` | `alt_message` | 透過、欠落時は空文字フォールバック（4.3.2） |
| `message` | `message` | 透過 |
| body 全体 | `webhook_raw` | 元のリクエスト |
| アカウント名 | `webhook_account` | イベントを生成したアカウント名 |
| `type` または `message` | `webhook_raw_type` | 元のイベントタイプ |

> 裸の `json` セグメント（`{"type": "json", ...}`）はインバウンド/アウトバウンド双方で `webhook_json` セグメントに正規化される。

## アウトバウンドプロトコル

### 1. メッセージ送信

モジュールが `Send.To(...).Text(...)` などのメソッドを呼び出すと、アダプターは `outgoing_url` に POST を発信する：

- **メソッド**：`POST`
- **Content-Type**：`application/json`
- **認証 Header**（secret 必須）：`X-Webhook-Secret: {secret}`

#### リクエスト Body

```json
{
  "target_type": "private",
  "target_id": "target_user_id",
  "account": "default",
  "message": [
    {"type": "text", "data": {"text": "メッセージ内容"}}
  ],
  "timestamp": 1700000000
}
```

| フィールド | 説明 |
|------|------|
| `target_type` | ターゲットタイプ（`Send.To(type, id)` 由来）。省略時はアカウントデフォルト |
| `target_id` | ターゲット ID（`Send.To` 由来） |
| `account` | 送信アカウント名 |
| `message` | OneBot12 メッセージセグメント配列 |
| `timestamp` | 送信タイムスタンプ（秒） |

### 2. レスポンス正規化

アダプターはアウトバウンドターゲットのレスポンスを ErisPulse 標準レスポンス形式に正規化する：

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

ターゲットレスポンス JSON の `message_id` フィールドからメッセージ ID を抽出する。ターゲットが `message_id` を返さない場合は空文字列になる。

リクエスト失敗時はエラーレスポンスを返す（`status: "failed"`, `retcode: 33001`）。

## Send メソッド

| メソッド | 説明 |
|------|------|
| `Text(text)` | テキスト送信。`[{"type":"text","data":{"text":text}}]` にラップ |
| `Image(file)` | 画像送信。`[{"type":"image","data":{"file":file}}]` にラップ |
| `Raw_ob12(message)` | OneBot12 生メッセージセグメントを送信 |
| `Json(data)` | 生 JSON の透過。`[{"type":"webhook_json","data":{"raw":data}}]` にラップ |

`At` / `AtAll` / `Reply` 修飾子はフレームワーク基底クラスが提供し、`_apply_modifiers` でメッセージセグメントにマージされる。

## イベント拡張メソッド（WebhookEventMixin）

| メソッド | 説明 |
|------|------|
| `get_raw_data()` | 元のリクエスト body を取得（`webhook_raw`） |
| `get_detail_type()` | セッションタイプを取得 |
| `get_webhook_account()` | このイベントを生成したアカウント名を取得 |

## 機能マトリクス

| 機能 | 対応状況 |
|------|----------|
| マルチアカウント | 対応：アカウントごとに独立ブリッジ |
| インバウンド認証 | 対応：Header / Query デュアルモード |
| ヘルスチェック | 対応：GET が状態を返す |
| アウトバウンド認証 | 対応：Header に secret を付与 |
| OneBot12 標準イベント | 対応：完全な標準フィールド |
| Meta イベント | 対応：connect / disconnect |
| ルート発見 | 対応：`webhook` 名前空間に登録 |
| WebSocket | 非対応：HTTP のみ |
| メディアアップロード | 非対応：URL 経由で透過、バイナリは代理転送しない |

## 注意事項

1. **一方向アウトバウンド**：`outgoing_url` が空の場合、そのアカウントはインバウンド受信のみで、送信操作はエラーを返す（`retcode: 10003`）
2. **シークレットの安全性**：`secret` は設定内で暗号化保存（metadata secret）。転送には HTTPS を推奨
3. **パスの一意性**：複数アカウントの `callback_path` は互いに異ならせ、ルート衝突を回避する
4. **冪等性**：アダプターはインバウンドイベントの重複排除を保証しない。外部システム側でリトライを処理すること
5. **タイムアウト**：アウトバウンドリクエストは ErisPulse 内蔵 `client` を使用し、グローバルタイムアウト設定を継承する
# 更新日志

所有版本更新遵循 [语义化版本控制](https://semver.org/lang/zh-CN/) 规范。

---

## [4.3.5] - 2026-12-11

- 声明 `min_sdk_version = "2.7.1"`：ErisPulse 低于该版本时加载期报错并跳过本适配器。

## [4.3.4] - 2026-12-11

- 清除静默吞异常：框架版本探测、i18n 注册、出站响应非 JSON、关闭期 disconnect 事件与平台事件方法注销等路径分级留痕（带账户上下文，不打印响应体），出站非 JSON 响应按空对象软降级（行为不变）。

## [4.3.3] - 2026/12/11

### 变更

- `secret` 改为必填：启用账户留空时 `start()` 抛出 `ValueError`（指明 `WebhookAdapter.accounts.<name>.secret`），不再静默跳过鉴权；运行期空密钥的入站请求同样返回 401。

### 迁移说明

- 旧配置中 `secret` 留空的账户升级后将拒绝启动：请在 `config.toml` 的 `[WebhookAdapter.accounts.<name>]` 下设置非空 `secret`（首次运行自动生成的默认账户模板 `secret = ""` 也需显式填写）。

## [4.1.0] - 2026/07/08

### 变更

- 配置字段 metadata 迁移至新格式：`description` 支持 i18n，`webui` 键更名 `ui`
- 新增 `_schema_meta.group_labels` 分组显示名（Dashboard 分区标题）
- 启动时通过 `register_config_i18n` 注册中英文翻译
- **全面国际化**：所有日志/错误消息（含 `_json_error` 返回给 HTTP 客户端的中文消息）通过 `i18n.t()` 输出，注册 zh-CN/en 双语翻译

"""异常路径：出站超时/坏响应/入站坏 JSON/关闭清理失败的留痕与软降级（离线桩）。"""

import asyncio
import logging
from typing import ClassVar

import pytest

from WebhookAdapter import Core as wh_core
from WebhookAdapter.Core import WebhookAccountConfig, WebhookAdapter


class _OfflineAdapter(WebhookAdapter):
    """离线桩：accounts 不经配置存储，直接返回注入的账户字典。"""

    @property
    def accounts(self):
        return self._offline_accounts


def _make_adapter(logger_name, accounts=None):
    a = _OfflineAdapter.__new__(_OfflineAdapter)
    a.logger = logging.getLogger(logger_name)
    if accounts is None:
        cfg = WebhookAccountConfig(secret="s3cret", outgoing_url="https://stub.invalid/hook")
        cfg.enabled = True
        accounts = {"default": cfg}
    a._offline_accounts = accounts
    a._accounts_data = accounts
    a._bot_id_registry = {}
    a._converters = {}
    a._registered_routes = []
    a._running = True
    a._register_i18n()
    return a


@pytest.mark.asyncio
async def test_outbound_timeout_returns_failed_response(monkeypatch, caplog):
    """超时：出站 POST 超时返回失败响应并 error 留痕（带账户名）。"""
    a = _make_adapter("webhook.test.timeout")

    async def timeout_post(url, **kwargs):
        raise TimeoutError("stub outbound timeout")

    monkeypatch.setattr(wh_core.client, "post", timeout_post)
    with caplog.at_level(logging.DEBUG):
        resp = await a.call_api("send_message", message=[{"type": "text", "data": {"text": "hi"}}])
    assert resp["status"] == "failed"
    assert any(
        r.levelno == logging.ERROR and "default" in r.message and "出站请求失败" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_outbound_non_json_response_soft_degrade(monkeypatch, caplog):
    """坏响应：出站响应非 JSON 时按空对象软降级，debug 留痕且响应 ok。"""
    a = _make_adapter("webhook.test.badjson")

    class _BadJsonResp:
        async def json(self):
            raise ValueError("stub not json")

    async def ok_post(url, **kwargs):
        return _BadJsonResp()

    monkeypatch.setattr(wh_core.client, "post", ok_post)
    with caplog.at_level(logging.DEBUG):
        resp = await a.call_api("send_message", message=[])
    assert resp["status"] == "ok"
    assert resp["webhook_raw"] == {}
    assert any("非 JSON" in r.message for r in caplog.records)


@pytest.mark.asyncio
async def test_inbound_bad_json_returns_400(caplog):
    """坏响应：入站 body 非 JSON 返回 400 并 warning 留痕，不崩溃。"""
    a = _make_adapter("webhook.test.inbound")
    handler = a._make_webhook_handler("default")

    class _BadRequest:
        headers: ClassVar[dict] = {"X-Webhook-Secret": "s3cret"}
        query_params: ClassVar[dict] = {}

        async def json(self):
            raise ValueError("stub broken body")

    with caplog.at_level(logging.DEBUG):
        resp = await handler(_BadRequest())
    assert resp.status_code == 400
    assert any(
        r.levelno == logging.WARNING and "无效JSON" in r.message
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_shutdown_cleanup_failures_log_debug(monkeypatch, caplog):
    """清理路径：disconnect 事件与事件方法注销失败 debug 留痕，shutdown 不抛出。"""
    a = _make_adapter("webhook.test.shutdown")

    async def broken_meta(*args, **kwargs):
        raise RuntimeError("stub meta broken")

    def broken_unregister(platform):
        raise RuntimeError("stub unregister broken")

    a.emit_meta = broken_meta
    monkeypatch.setattr(wh_core, "unregister_platform_event_methods", broken_unregister)
    with caplog.at_level(logging.DEBUG):
        await asyncio.wait_for(a.shutdown(), timeout=2)
    assert any("disconnect meta 失败" in r.message for r in caplog.records)
    assert any("平台事件方法注销失败" in r.message for r in caplog.records)
    assert a._running is False
"""空密钥拒启动回归测试（离线桩）：secret 为空的启用账户不得静默放行。"""

import asyncio
from types import SimpleNamespace

import pytest

from WebhookAdapter import Core as wh_core
from WebhookAdapter.Core import WebhookAccountConfig, WebhookAdapter


class _CapturingLogger:
    def __init__(self):
        self.messages = []

    def _capture(self, *args, **kwargs):
        self.messages.append(" ".join(str(a) for a in args))

    debug = info = warning = error = _capture


class _OfflineAdapter(WebhookAdapter):
    """离线桩：accounts 不经配置存储，直接返回注入的账户字典。"""

    @property
    def accounts(self):
        return self._offline_accounts


def _make_adapter(accounts):
    a = _OfflineAdapter.__new__(_OfflineAdapter)
    a.logger = _CapturingLogger()
    a._offline_accounts = accounts
    a._converters = {}
    a._register_i18n()

    async def _emit_meta(*args, **kwargs):
        return None

    a.emit_meta = _emit_meta
    return a


def _account(secret, enabled=True):
    cfg = WebhookAccountConfig(secret=secret)
    cfg.enabled = enabled
    return cfg


def test_start_raises_on_empty_secret(monkeypatch):
    a = _make_adapter({"default": _account("")})
    registered = []
    monkeypatch.setattr(
        wh_core.router, "register_http_route",
        lambda *args, **kwargs: registered.append(args),
    )

    with pytest.raises(ValueError, match=r"WebhookAdapter\.accounts\.default\.secret"):
        asyncio.run(a.start())

    assert registered == []


def test_start_ok_with_nonempty_secret(monkeypatch):
    a = _make_adapter({"default": _account("s3cret")})
    registered = []
    monkeypatch.setattr(
        wh_core.router, "register_http_route",
        lambda *args, **kwargs: registered.append(args),
    )

    asyncio.run(a.start())

    assert len(registered) == 2


def test_disabled_empty_secret_account_does_not_block(monkeypatch):
    a = _make_adapter({"off": _account("", enabled=False)})
    monkeypatch.setattr(
        wh_core.router, "register_http_route", lambda *args, **kwargs: None
    )

    asyncio.run(a.start())


def test_inbound_rejects_empty_secret_at_runtime():
    a = _make_adapter({"default": _account("")})
    handler = a._make_webhook_handler("default")
    request = SimpleNamespace(headers={}, query_params={})

    resp = asyncio.run(handler(request))

    assert resp.status_code == 401


def test_inbound_rejects_wrong_secret():
    a = _make_adapter({"default": _account("s3cret")})
    handler = a._make_webhook_handler("default")
    request = SimpleNamespace(
        headers={"X-Webhook-Secret": "wrong"}, query_params={}
    )

    resp = asyncio.run(handler(request))

    assert resp.status_code == 401
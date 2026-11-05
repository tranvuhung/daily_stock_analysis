# -*- coding: utf-8 -*-
"""
===================================
A股自选股智能分析系统 - 通知服务单元测试
===================================

职责：
1. 验证通知服务的配置检测逻辑
2. 验证通知服务的渠道检测逻辑
3. 验证通知服务的消息发送逻辑

TODO: 
1. 添加发送渠道以外的测试，如：
    - 生成日报
2. 添加 send_to_context 的测试
"""
import os
import sys
import unittest
from datetime import date
from unittest import mock
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Keep this test runnable when optional LLM/runtime deps are not installed.
for optional_module in ("litellm", "json_repair"):
    try:
        __import__(optional_module)
    except ModuleNotFoundError:
        sys.modules[optional_module] = mock.MagicMock()

from src.config import Config
from src.notification import NotificationBuilder, NotificationChannel, NotificationService
from src.notification_noise import reset_notification_noise_state
from src.analyzer import AnalysisResult
from src.share_image import build_share_image_html
from bot.models import BotMessage, ChatType
import requests


def _make_config(**overrides) -> Config:
    """Create a Config instance overriding only notification-related fields."""
    return Config(stock_list=[], **overrides)


def _make_response(status_code: int, json: Optional[dict] = None) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    if json:
        response.json = lambda: json
    return response


def _attach_decision_signal_summary(result: AnalysisResult) -> AnalysisResult:
    result.decision_signal_summary = {
        "action": "sell",
        "action_label": "卖出",
        "horizon": "1d",
        "reason": "技术面走弱",
    }
    return result


def _make_telegram_message() -> BotMessage:
    return BotMessage(
        platform="telegram",
        message_id="msg-3",
        user_id="user-3",
        user_name="tester",
        chat_id="100200300",
        chat_type=ChatType.PRIVATE,
        content="/a 600519",
        raw_data={"chat_id": "100200300"},
    )


class TestNotificationServiceSendToMethods(unittest.TestCase):
    """测试通知发送服务

    测试设计：

    测试按照渠道的字母顺序排列，在合适位置添加新的测试方法。
    如果采用长消息分批发送，必须单独测试分批发送的逻辑，
        e.g. test_send_to_discord_via_notification_service_with_bot_requires_chunking

    1. 添加模拟配置：
    使用 mock.patch 装饰器来模拟 get_config 函数，
    使用 _make_config 函数添加配置，并返回 Config 实例。

    2. 检查配置是否正确：
    使用 assertIn 检查 NotificationChannel.xxxx 是否在
    `NotificationService.get_available_channels()` 返回值中。

    3. 模拟请求响应：
    使用 mock.patch 装饰器来模拟 requests.post 函数，
    使用 _make_response 函数模拟请求响应，并返回 Response 实例。
    若使用其他函数模拟请求响应，则使用 mock.patch 装饰器来模拟该函数。

    4. 使用 assertTrue 检查 send 的返回值。

    5. 使用 assert_called_once 检查请求函数是否被调用一次。
    测试分批发送时，使用 assertAlmostEqual(mock_post.call_count, ...) 检查请求函数被调用次数

    """

    def setUp(self):
        reset_notification_noise_state()

    @mock.patch("src.notification.get_config")
    def test_no_channels_service_unavailable_and_send_returns_false(self, mock_get_config):
        mock_get_config.return_value = _make_config()

        service = NotificationService()

        self.assertFalse(service.is_available())
        result = service.send("test content")
        self.assertFalse(result)

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_custom_webhook_via_notification_service(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(custom_webhook_urls=["https://example.com/webhook"])
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        self.assertIn(NotificationChannel.CUSTOM, service.get_available_channels())

        ok = service.send("custom content")

        self.assertTrue(ok)
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    def test_send_isolates_channel_exceptions(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            discord_webhook_url="https://discord.com/api/webhooks/1/abc",
            custom_webhook_urls=["https://example.com/webhook"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()
        self.assertIn(NotificationChannel.DISCORD, service.get_available_channels())
        self.assertIn(NotificationChannel.CUSTOM, service.get_available_channels())

        with mock.patch.object(service, "send_to_discord", side_effect=RuntimeError("boom")), \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            ok = service.send("content")

        self.assertTrue(ok)
        mock_custom.assert_called_once_with("content")

    @mock.patch("src.notification.get_config")
    def test_send_with_results_reports_per_channel_attempts(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            discord_webhook_url="https://discord.com/api/webhooks/1/abc",
            custom_webhook_urls=["https://example.com/webhook"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_discord", side_effect=RuntimeError("token=secret-token failed")), \
             mock.patch.object(service, "send_to_custom", return_value=True):
            result = service.send_with_results("content")

        self.assertTrue(result.dispatched)
        self.assertTrue(result.success)
        self.assertEqual(result.status, "partial_failed")
        by_channel = {item.channel: item for item in result.channel_results}
        self.assertFalse(by_channel["discord"].success)
        self.assertEqual(by_channel["discord"].error_code, "exception")
        self.assertNotIn("secret-token", by_channel["discord"].diagnostics)
        self.assertTrue(by_channel["custom"].success)

    @mock.patch("src.notification.get_config")
    def test_send_with_results_reports_route_no_channel(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            custom_webhook_urls=["https://example.com/webhook"],
            notification_report_channels=["unknown-route-channel"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            result = service.send_with_results("content", route_type="report")

        self.assertFalse(result.dispatched)
        self.assertFalse(result.success)
        self.assertEqual(result.status, "no_channel")
        self.assertEqual(result.channel_results, [])
        mock_custom.assert_not_called()

    @mock.patch("src.notification.get_config")
    def test_send_route_empty_keeps_all_configured_channels(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            discord_webhook_url="https://discord.com/api/webhooks/1/abc",
            custom_webhook_urls=["https://example.com/webhook"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_discord", return_value=True) as mock_discord, \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            ok = service.send("content", route_type="report")

        self.assertTrue(ok)
        mock_discord.assert_called_once_with("content")
        mock_custom.assert_called_once_with("content")

    @mock.patch("src.notification.get_config")
    def test_send_report_route_filters_static_channels(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            discord_webhook_url="https://discord.com/api/webhooks/1/abc",
            custom_webhook_urls=["https://example.com/webhook"],
            notification_report_channels=["custom"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_discord", return_value=True) as mock_discord, \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            ok = service.send("content", route_type="report")

        self.assertTrue(ok)
        mock_discord.assert_not_called()
        mock_custom.assert_called_once_with("content")

    @mock.patch("src.notification.get_config")
    def test_send_alert_and_system_error_routes_filter_independently(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            discord_webhook_url="https://discord.com/api/webhooks/1/abc",
            custom_webhook_urls=["https://example.com/webhook"],
            notification_alert_channels=["discord"],
            notification_system_error_channels=["custom"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_discord", return_value=True) as mock_discord, \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            self.assertTrue(service.send("alert", route_type="alert"))
            self.assertTrue(service.send("system", route_type="system_error"))

        mock_discord.assert_called_once_with("alert")
        mock_custom.assert_called_once_with("system")

    @mock.patch("src.notification.get_config")
    def test_send_route_with_no_matching_channel_does_not_fallback(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            custom_webhook_urls=["https://example.com/webhook"],
            notification_report_channels=["unknown-route-channel"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            ok = service.send("content", route_type="report")

        self.assertFalse(ok)
        mock_custom.assert_not_called()

    @mock.patch("src.notification.get_config")
    def test_send_to_context_is_not_limited_by_route(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            custom_webhook_urls=["https://example.com/webhook"],
            notification_report_channels=["telegram"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_context", return_value=True) as mock_context, \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            ok = service.send("content", route_type="report")

        self.assertTrue(ok)
        mock_context.assert_called_once_with("content")
        mock_custom.assert_not_called()

    @mock.patch("src.notification.get_config")
    def test_telegram_context_response_skips_static_webhook(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            telegram_bot_token="TOKEN",
            telegram_chat_id="123456",
            discord_webhook_url="https://discord.com/api/webhooks/1/abc",
        )
        mock_get_config.return_value = cfg
        service = NotificationService(source_message=_make_telegram_message())

        with mock.patch.object(service, "send_to_telegram", return_value=True) as mock_telegram, \
             mock.patch.object(service, "send_to_discord", return_value=True) as mock_discord:
            result = service.send_with_results("content", route_type="report")

        self.assertTrue(result.dispatched)
        self.assertTrue(result.success)
        self.assertEqual([item.channel for item in result.channel_results], ["__context__"])
        mock_telegram.assert_called_once_with("content", chat_id="100200300")
        mock_discord.assert_not_called()

    @mock.patch("src.notification.get_config")
    def test_send_dedup_suppresses_static_channels_after_success(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            custom_webhook_urls=["https://example.com/webhook"],
            notification_dedup_ttl_seconds=60,
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            self.assertTrue(service.send("content at 12:00", route_type="report", dedup_key="report:aggregate:simple:600519"))
            self.assertFalse(service.send("content at 12:01", route_type="report", dedup_key="report:aggregate:simple:600519"))

        mock_custom.assert_called_once_with("content at 12:00")

    @mock.patch("src.notification.get_config")
    def test_send_releases_noise_reservation_when_static_channels_fail(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            custom_webhook_urls=["https://example.com/webhook"],
            notification_dedup_ttl_seconds=60,
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_custom", side_effect=[False, True]) as mock_custom:
            self.assertFalse(
                service.send(
                    "content at 12:00",
                    route_type="report",
                    dedup_key="report:aggregate:simple:600519",
                )
            )
            self.assertTrue(
                service.send(
                    "content at 12:01",
                    route_type="report",
                    dedup_key="report:aggregate:simple:600519",
                )
            )

        self.assertEqual(mock_custom.call_count, 2)

    @mock.patch("src.notification.get_config")
    def test_send_to_context_is_not_limited_by_noise_controls(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(
            custom_webhook_urls=["https://example.com/webhook"],
            notification_dedup_ttl_seconds=60,
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch.object(service, "send_to_context", return_value=True) as mock_context, \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            self.assertTrue(service.send("content at 12:00", route_type="report", dedup_key="report:aggregate:simple:600519"))
            self.assertTrue(service.send("content at 12:01", route_type="report", dedup_key="report:aggregate:simple:600519"))

        self.assertEqual(mock_context.call_count, 2)
        mock_custom.assert_called_once_with("content at 12:00")

    @mock.patch("src.notification.get_config")
    def test_noise_check_failure_does_not_block_static_send(self, mock_get_config: mock.MagicMock):
        cfg = _make_config(custom_webhook_urls=["https://example.com/webhook"])
        mock_get_config.return_value = cfg

        service = NotificationService()

        with mock.patch("src.notification_noise._evaluate_notification_noise", side_effect=RuntimeError("boom")), \
             mock.patch.object(service, "send_to_custom", return_value=True) as mock_custom:
            ok = service.send("content", route_type="report")

        self.assertTrue(ok)
        mock_custom.assert_called_once_with("content")

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_discord_via_notification_service_with_webhook(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(discord_webhook_url="https://discord.example/webhook")
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(204)

        service = NotificationService()
        self.assertIn(NotificationChannel.DISCORD, service.get_available_channels())

        ok = service.send("discord content")

        self.assertTrue(ok)
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_discord_via_notification_service_with_bot(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(discord_bot_token="TOKEN", discord_main_channel_id="123")
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        self.assertIn(NotificationChannel.DISCORD, service.get_available_channels())

        ok = service.send("discord content")

        self.assertTrue(ok)
        mock_post.assert_called_once()
        
    @mock.patch("src.notification.get_config")
    @mock.patch("src.notification_sender.discord_sender.time.sleep", return_value=None)
    @mock.patch("requests.post")
    def test_send_to_discord_via_notification_service_with_bot_requires_chunking(
        self,
        mock_post: mock.MagicMock,
        _mock_sleep: mock.MagicMock,
        mock_get_config: mock.MagicMock,
    ):
        cfg = _make_config(
            discord_bot_token="TOKEN",
            discord_main_channel_id="123",
            discord_max_words=2000,
        )
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        self.assertIn(NotificationChannel.DISCORD, service.get_available_channels())

        ok = service.send("A" * 6000)

        self.assertTrue(ok)
        self.assertAlmostEqual(mock_post.call_count, 4, delta=1)


class TestNotificationServiceReportGeneration(unittest.TestCase):
    """报告生成与选路相关测试。"""

    @staticmethod
    def _source_result(
        code: str,
        name: str,
        score: int,
        data_sources: Optional[str],
    ) -> AnalysisResult:
        result = AnalysisResult(
            code=code,
            name=name,
            sentiment_score=score,
            trend_prediction="Đi ngang",
            operation_advice="Quan sát",
            analysis_summary=f"{name} summary",
            report_language="vi",
            data_sources=data_sources or "",
        )
        if data_sources is None:
            setattr(result, "data_sources", None)
        return result

    def test_signal_metadata_uses_resolved_eight_state_action(self):
        service = NotificationService()
        cases = [
            ("avoid", "Avoid", 90, ("Avoid", "🟡", "hold")),
            ("add", "Add", 50, ("Add", "🟢", "buy")),
            ("alert", "Alert", 85, ("Alert", "🔴", "sell")),
        ]

        for action, action_label, score, expected in cases:
            with self.subTest(action=action):
                result = AnalysisResult(
                    code="AAPL",
                    name="Apple",
                    sentiment_score=score,
                    trend_prediction="Neutral",
                    operation_advice="Hold",
                    report_language="en",
                    action=action,
                    action_label=action_label,
                )

                self.assertEqual(service._get_signal_level(result), expected)

    def test_build_stock_summary_uses_resolved_eight_state_action(self):
        summary = NotificationBuilder.build_stock_summary(
            [
                AnalysisResult(
                    code="AVOID",
                    name="Avoid Corp",
                    sentiment_score=90,
                    trend_prediction="Neutral",
                    operation_advice="Avoid",
                    report_language="en",
                    action="avoid",
                    action_label="Avoid",
                ),
                AnalysisResult(
                    code="ALERT",
                    name="Alert Corp",
                    sentiment_score=85,
                    trend_prediction="Neutral",
                    operation_advice="Alert",
                    report_language="en",
                    action="alert",
                    action_label="Alert",
                ),
                AnalysisResult(
                    code="ADD",
                    name="Add Corp",
                    sentiment_score=50,
                    trend_prediction="Neutral",
                    operation_advice="Add",
                    report_language="en",
                    action="add",
                    action_label="Add",
                ),
            ]
        )

        self.assertIn("🟡 Avoid Corp(AVOID): Avoid | Score 90", summary)
        self.assertIn("🔴 Alert Corp(ALERT): Alert | Score 85", summary)
        self.assertIn("🟢 Add Corp(ADD): Add | Score 50", summary)
        self.assertNotIn("Buy | Score 50", summary)
        self.assertNotIn("Strong Buy", summary)

    @mock.patch("src.notification.get_config")
    def test_report_rows_and_summary_use_same_score_aligned_action(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="AAPL",
            name="Apple",
            sentiment_score=72,
            trend_prediction="Bullish",
            operation_advice="Hold",
            decision_type="hold",
            report_language="en",
        )

        out = service.generate_brief_report([result], report_date="2026-07-11")

        self.assertIn("🟢1 🟡0 🔴0", out)
        self.assertIn("Buy | Score 72", out)
        self.assertNotIn("Hold | Score 72", out)

    @mock.patch("src.notification.get_config")
    def test_generate_aggregate_report_routes_by_report_type(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config()
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )

        with mock.patch.object(service, "generate_dashboard_report", return_value="dashboard") as mock_dashboard, mock.patch.object(
            service, "generate_brief_report", return_value="brief"
        ) as mock_brief:
            self.assertEqual(service.generate_aggregate_report([result], "simple"), "dashboard")
            self.assertEqual(service.generate_aggregate_report([result], "full"), "dashboard")
            self.assertEqual(service.generate_aggregate_report([result], "detailed"), "dashboard")
            self.assertEqual(service.generate_aggregate_report([result], "brief"), "brief")

        self.assertEqual(mock_dashboard.call_count, 3)
        mock_brief.assert_called_once()

    @mock.patch("src.notification.get_config")
    def test_dashboard_sources_are_isolated_in_builtin_and_template_renderers(
        self, mock_get_config: mock.MagicMock
    ):
        alpha = self._source_result("AAA", "Alpha", 80, "agent:a,daily:AlphaFetcher")
        empty = self._source_result("NONE", "NoSource", 70, None)
        beta = self._source_result("BBB", "Beta", 60, "agent:b,daily:BetaFetcher")

        for renderer_enabled in (False, True):
            with self.subTest(renderer_enabled=renderer_enabled):
                mock_get_config.return_value = _make_config(
                    report_renderer_enabled=renderer_enabled
                )
                service = NotificationService()
                out = service.generate_dashboard_report(
                    [beta, empty, alpha], report_date="2026-08-27"
                )

                alpha_start = out.index("Alpha (AAA)")
                empty_start = out.index("NoSource (NONE)")
                beta_start = out.index("Beta (BBB)")
                alpha_block = out[alpha_start:empty_start]
                empty_block = out[empty_start:beta_start]
                beta_block = out[beta_start:]

                self.assertIn("agent:a,daily:AlphaFetcher", alpha_block)
                self.assertNotIn("daily:BetaFetcher", alpha_block)
                self.assertNotIn("数据来源", empty_block)
                self.assertIn("agent:b,daily:BetaFetcher", beta_block)
                self.assertNotIn("daily:AlphaFetcher", beta_block)
                self.assertEqual(out.count("agent:a,daily:AlphaFetcher"), 1)
                self.assertEqual(out.count("agent:b,daily:BetaFetcher"), 1)
                if not renderer_enabled:
                    self.assertIn(
                        "agent:a,daily:AlphaFetcher*\n\n---",
                        alpha_block,
                    )

    @mock.patch("src.notification.get_config")
    def test_brief_sources_are_isolated_in_builtin_and_template_renderers(
        self, mock_get_config: mock.MagicMock
    ):
        alpha = self._source_result("AAA", "Alpha", 80, "daily:AlphaFetcher")
        empty = self._source_result("NONE", "NoSource", 70, "")
        beta = self._source_result("BBB", "Beta", 60, "daily:BetaFetcher")

        for renderer_enabled in (False, True):
            with self.subTest(renderer_enabled=renderer_enabled):
                mock_get_config.return_value = _make_config(
                    report_renderer_enabled=renderer_enabled
                )
                service = NotificationService()
                out = service.generate_brief_report(
                    [beta, empty, alpha], report_date="2026-08-27"
                )

                alpha_start = out.index("**Alpha(AAA)**")
                empty_start = out.index("**NoSource(NONE)**")
                beta_start = out.index("**Beta(BBB)**")
                alpha_block = out[alpha_start:empty_start]
                empty_block = out[empty_start:beta_start]
                beta_block = out[beta_start:]

                self.assertIn("daily:AlphaFetcher", alpha_block)
                self.assertNotIn("daily:BetaFetcher", alpha_block)
                self.assertNotIn("数据来源", empty_block)
                self.assertIn("daily:BetaFetcher", beta_block)
                self.assertNotIn("daily:AlphaFetcher", beta_block)
                self.assertEqual(out.count("daily:AlphaFetcher"), 1)
                self.assertEqual(out.count("daily:BetaFetcher"), 1)

    @mock.patch("src.notification.get_config")
    def test_dashboard_summary_only_keeps_sources_without_restoring_details(
        self, mock_get_config: mock.MagicMock
    ):
        result = self._source_result("AAA", "Alpha", 80, "daily:AlphaFetcher")
        result.dashboard = {
            "core_conclusion": {"one_sentence": "summary-only conclusion"},
            "battle_plan": {"entry_plan": "detail-only plan"},
        }

        for renderer_enabled in (False, True):
            with self.subTest(renderer_enabled=renderer_enabled):
                mock_get_config.return_value = _make_config(
                    report_renderer_enabled=renderer_enabled
                )
                service = NotificationService()
                service._report_summary_only = True
                out = service.generate_dashboard_report(
                    [result], report_date="2026-08-27"
                )

                self.assertEqual(out.count("daily:AlphaFetcher"), 1)
                self.assertNotIn("核心结论", out)
                self.assertNotIn("detail-only plan", out)

    @mock.patch("src.notification.get_config")
    def test_empty_template_output_falls_back_to_source_aware_reports(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=True)
        result = self._source_result("AAA", "Alpha", 80, "daily:AlphaFetcher")
        service = NotificationService()

        with mock.patch("src.services.report_renderer.render", return_value=None) as render:
            dashboard = service.generate_dashboard_report(
                [result], report_date="2026-08-27"
            )
            brief = service.generate_brief_report([result], report_date="2026-08-27")

        self.assertEqual(render.call_count, 2)
        self.assertEqual(dashboard.count("daily:AlphaFetcher"), 1)
        self.assertEqual(brief.count("daily:AlphaFetcher"), 1)
        self.assertIn("*📋 Nguồn dữ liệu: daily:AlphaFetcher*", dashboard)
        self.assertIn("*📋 Nguồn dữ liệu: daily:AlphaFetcher*", brief)

    @mock.patch("src.notification.get_config")
    def test_source_labels_render_in_all_supported_languages(
        self, mock_get_config: mock.MagicMock
    ):
        # Tiếng Việt và tiếng Anh dùng dấu hai chấm nửa độ rộng + khoảng trắng.
        # Vietnamese and English use a half-width colon followed by a space.
        labels_by_language = {
            "vi": "Nguồn dữ liệu",
            "en": "Data Sources",
        }
        for language, expected_label in labels_by_language.items():
            for renderer_enabled in (False, True):
                for report_type in ("simple", "brief"):
                    with self.subTest(
                        language=language,
                        renderer_enabled=renderer_enabled,
                        report_type=report_type,
                    ):
                        mock_get_config.return_value = _make_config(
                            report_renderer_enabled=renderer_enabled
                        )
                        service = NotificationService()
                        result = self._source_result(
                            "AAA", "Alpha", 80, "daily:AlphaFetcher"
                        )
                        result.report_language = language

                        out = service.generate_aggregate_report(
                            [result], report_type, report_date="2026-08-27"
                        )

                        from src.report_language import get_label_separator

                        separator = get_label_separator(language)
                        self.assertIn(
                            f"*📋 {expected_label}{separator}daily:AlphaFetcher*",
                            out,
                        )

    @mock.patch("src.notification.get_config")
    def test_reports_omit_source_label_when_data_sources_are_missing(
        self, mock_get_config: mock.MagicMock
    ):
        for data_sources in (None, "", "   "):
            for renderer_enabled in (False, True):
                for report_type in ("simple", "brief"):
                    with self.subTest(
                        data_sources=data_sources,
                        renderer_enabled=renderer_enabled,
                        report_type=report_type,
                    ):
                        mock_get_config.return_value = _make_config(
                            report_renderer_enabled=renderer_enabled
                        )
                        service = NotificationService()
                        result = self._source_result(
                            "AAA", "Alpha", 80, data_sources
                        )

                        out = service.generate_aggregate_report(
                            [result], report_type, report_date="2026-08-27"
                        )

                        self.assertNotIn("Nguồn dữ liệu", out)

    @mock.patch("src.notification.get_config")
    def test_generate_daily_report_keeps_existing_source_line(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = self._source_result(
            "AAA", "Alpha", 80, "agent:a,daily:AlphaFetcher"
        )

        out = service.generate_daily_report([result], report_date="2026-08-27")

        self.assertEqual(
            out.count("*📋 Nguồn dữ liệu: agent:a,daily:AlphaFetcher*"),
            1,
        )

    @mock.patch("src.notification.get_config")
    def test_generate_daily_report_body_has_no_chinese_labels(
        self, mock_get_config: mock.MagicMock
    ):
        # Thân báo cáo hằng ngày phải lấy nhãn từ bảng vi, không còn chữ Trung ghi cứng.
        # The daily report body must use vi labels, with no hardcoded Chinese text.
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="FPT",
            name="FPT",
            sentiment_score=70,
            trend_prediction="Tăng",
            operation_advice="Mua",
            report_language="vi",
            key_points="Điểm chính",
            buy_reason="Lý do",
            trend_analysis="Cấu trúc",
            short_term_outlook="Ngắn",
            medium_term_outlook="Trung",
            technical_analysis="Kỹ thuật",
            ma_analysis="MA",
            volume_analysis="KL",
            pattern_analysis="Mẫu",
            fundamental_analysis="Cơ bản",
            sector_position="Ngành",
            company_highlights="Nổi bật",
            news_summary="Tin",
            market_sentiment="Tâm lý",
            hot_topics="Chủ đề",
            analysis_summary="Tổng quan",
            risk_warning="Rủi ro",
            search_performed=True,
            success=False,
            error_message="lỗi",
        )

        out = service.generate_daily_report([result], report_date="2026-08-27")

        self.assertNotRegex(out, r"[一-鿿]")
        self.assertIn("| Chỉ số | Giá trị |", out)
        self.assertIn("**Độ tin cậy: ", out)
        self.assertIn("**🎯 Điểm chính**: Điểm chính", out)
        self.assertIn("⚠️ **Lưu ý rủi ro**: Rủi ro", out)
        self.assertIn("❌ **Lỗi phân tích**: lỗi", out)

    @mock.patch("src.notification.get_config")
    def test_generate_single_stock_report_keeps_legacy_simple_format(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=True)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )

        with mock.patch("src.services.report_renderer.render") as mock_render:
            out = service.generate_single_stock_report(result)

        mock_render.assert_not_called()
        self.assertIn("Hòa Phát", out)
        self.assertIn("HPG", out)

    @mock.patch("src.notification.get_config")
    def test_generate_brief_report_shows_model_by_default(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
            model_used="gemini/gemini-2.5-flash",
        )

        out = service.generate_brief_report([result], report_date="2026-02-01")

        self.assertIn("*Mô hình phân tích: gemini/gemini-2.5-flash*", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_shows_model_by_default(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
            model_used="gemini/gemini-2.5-flash",
        )

        out = service.generate_dashboard_report([result], report_date="2026-02-01")

        self.assertIn("*Mô hình phân tích: gemini/gemini-2.5-flash*", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_shows_phase_decision_in_default_renderer(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Chờ xác nhận",
            dashboard={
                "core_conclusion": {"one_sentence": "Chờ xác nhận"},
                "phase_decision": {
                    "action_window": "Theo dõi trong phiên",
                    "immediate_action": "Chờ xác nhận",
                    "watch_conditions": ["Bứt phá kèm khối lượng"],
                    "next_check_time": "14:30",
                    "confidence_reason": "Chất lượng dữ liệu dùng được",
                    "data_limitations": ["quote: stale"],
                },
            },
        )

        out = service.generate_dashboard_report([result], report_date="2026-02-01")

        self.assertIn("Hàng rào quyết định theo phiên", out)
        self.assertIn("Theo dõi trong phiên", out)
        self.assertIn("Chờ xác nhận", out)
        self.assertIn("Bứt phá kèm khối lượng", out)
        self.assertIn("quote: stale", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_skips_context_only_phase_decision_default_renderer(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="等待确认",
            dashboard={
                "core_conclusion": {"one_sentence": "等待确认"},
                "phase_decision": {
                    "phase_context": {"phase": "intraday", "market": "cn"},
                    "watch_conditions": [],
                    "data_limitations": [],
                },
            },
        )

        out = service.generate_dashboard_report([result], report_date="2026-02-01")

        self.assertNotIn("盘中决策护栏", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_omits_decision_signal_excerpt_fallback(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = _attach_decision_signal_summary(AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        ))

        out = service.generate_dashboard_report([result], report_date="2026-02-01")

        self.assertNotIn("AI 决策信号", out)
        self.assertNotIn("理由: 技术面走弱", out)

    @mock.patch("src.notification.get_config")
    def test_generate_daily_report_omits_decision_signal_excerpt_fallback(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        result = _attach_decision_signal_summary(AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        ))

        for summary_only in (True, False):
            service = NotificationService()
            service._report_summary_only = summary_only
            out = service.generate_daily_report([result], report_date="2026-02-01")
            self.assertNotIn("AI 决策信号", out)
            self.assertNotIn("理由: 技术面走弱", out)

    @mock.patch("src.notification.get_config")
    def test_strategy_synthesis_legacy_shapes_are_safe_in_fallback_reports(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()

        for malformed in ("bad-shape", ["bad-shape"], 42, True):
            result = AnalysisResult(
                code="HPG",
                name="Hòa Phát",
                sentiment_score=50,
                trend_prediction="Đi ngang",
                operation_advice="Quan sát",
                report_language="vi",
                dashboard={
                    "core_conclusion": {"one_sentence": "测试"},
                    "intelligence": {},
                    "battle_plan": {},
                    "strategy_synthesis": malformed,
                },
            )

            markdown = service.generate_dashboard_report([result], report_date="2026-07-19")

            self.assertNotIn("多策略综合", markdown)

        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=50,
            trend_prediction="Đi ngang",
            operation_advice="Quan sát",
            report_language="vi",
            dashboard={
                "core_conclusion": {"one_sentence": "测试"},
                "intelligence": {},
                "battle_plan": {},
                "strategy_synthesis": {
                    "final_signal": "hold",
                    "consensus_level": "insufficient",
                    "conflict_severity": "none",
                    "conflict_count": 0,
                    "supporting_skills": "bad-shape",
                    "opposing_skills": ["bad-shape"],
                    "conflicts": "bad-shape",
                    "summary_params": {"invalid_opinion_count": "3"},
                },
            },
        )

        markdown = service.generate_dashboard_report([result], report_date="2026-07-19")

        self.assertIn("Có 3 chiến lược khác không tạo được tín hiệu hợp lệ", markdown)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_omits_decision_signal_excerpt_with_renderer(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=True)
        service = NotificationService()
        result = _attach_decision_signal_summary(AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        ))

        out = service.generate_dashboard_report([result], report_date="2026-02-01")

        self.assertNotIn("AI 决策信号", out)
        self.assertNotIn("理由: 技术面走弱", out)

    @mock.patch("src.notification.get_config")
    def test_aggregate_reports_show_compact_market_status_only(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )
        result.market_phase_summary = {
            "phase": "intraday",
            "market": "vn",
            "trigger_source": "portfolio",
            "is_partial_bar": True,
        }
        result.analysis_context_pack_overview = {
            "data_quality": {
                "level": "limited",
                "limitations": ["quote: stale", "news: missing", "portfolio_context: hidden"],
            }
        }
        result.raw_response = "raw context pack and prompt should not appear"

        out = service.generate_brief_report([result], report_date="2026-02-01")

        self.assertIn("Trạng thái thị trường: Việt Nam · Trong phiên", out)
        self.assertNotIn("intraday", out)
        self.assertNotIn("portfolio:", out)
        self.assertNotIn("limited", out)
        self.assertNotIn("quote: stale", out)
        self.assertNotIn("news: missing", out)
        self.assertNotIn("portfolio_context: hidden", out)
        self.assertNotIn("raw context pack", out)
        self.assertNotIn("prompt", out.lower())

    @mock.patch("src.notification.get_config")
    def test_template_dashboard_report_uses_single_market_status_line(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=True)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )
        result.market_phase_summary = {
            "phase": "postmarket",
            "market": "vn",
            "trigger_source": "cli",
        }
        result.analysis_context_pack_overview = {
            "data_quality": {
                "level": "good",
                "limitations": ["technical: partial"],
            }
        }

        out = service.generate_dashboard_report([result], report_date="2026-02-01")

        self.assertIn("Trạng thái thị trường: Việt Nam · Sau phiên", out)
        self.assertEqual(out.count("Trạng thái thị trường"), 1)
        self.assertNotIn("postmarket", out)
        self.assertNotIn("cli", out)
        self.assertNotIn("technical: partial", out)

    @mock.patch("src.notification.get_config")
    def test_generated_reports_skip_phase_pack_excerpt_when_summary_missing(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )

        out = service.generate_brief_report([result], report_date="2026-02-01")

        self.assertNotIn("摘要来源", out)
        self.assertNotIn("评估器快照", out)

    @mock.patch("src.notification.get_config")
    def test_generate_reports_hide_model_when_disabled(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(
            report_renderer_enabled=False,
            report_show_llm_model=False,
        )
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
            model_used="gemini/gemini-2.5-flash",
        )

        dashboard = service.generate_dashboard_report([result], report_date="2026-02-01")
        single = service.generate_single_stock_report(result)

        self.assertNotIn("分析模型", dashboard)
        self.assertNotIn("gemini/gemini-2.5-flash", dashboard)
        self.assertNotIn("分析模型", single)
        self.assertNotIn("gemini/gemini-2.5-flash", single)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_localizes_english_fallback(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False, report_language="en")
        service = NotificationService()
        result = AnalysisResult(
            code="AAPL",
            name="Apple",
            sentiment_score=78,
            trend_prediction="Bullish",
            operation_advice="Buy",
            analysis_summary="Momentum remains constructive.",
            decision_type="buy",
            report_language="en",
            dashboard={
                "core_conclusion": {
                    "one_sentence": "Favor buying on pullbacks.",
                    "position_advice": {
                        "no_position": "Open a starter position.",
                        "has_position": "Hold and trail the stop.",
                    },
                },
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "180-182",
                        "stop_loss": "172",
                        "take_profit": "195",
                    }
                },
            },
        )

        out = service.generate_dashboard_report([result], report_date="2026-03-18")

        self.assertIn("Decision Dashboard", out)
        self.assertIn("Summary", out)
        self.assertIn("Action Levels", out)
        self.assertIn("Buy", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_includes_full_detailed_analysis_with_dashboard(
        self, mock_get_config: mock.MagicMock
    ):
        # Thông báo đẩy phải có đủ phân tích dài, không cắt, kể cả khi có dashboard.
        # Push notifications must carry the full narrative analysis even with a dashboard.
        mock_get_config.return_value = _make_config(report_renderer_enabled=False, report_language="vi")
        service = NotificationService()
        long_summary = "FPT giữ nền tảng cơ bản mạnh nhưng kỹ thuật còn yếu. " * 12
        result = AnalysisResult(
            code="FPT",
            name="FPT",
            sentiment_score=45,
            trend_prediction="Giảm",
            operation_advice="Quan sát",
            analysis_summary=long_summary,
            key_points="Lợi nhuận kỷ lục; Khối ngoại bán ròng",
            technical_analysis="MA xếp giảm, RSI quanh 30.",
            fundamental_analysis="ROE 26%, P/E 11.",
            news_summary="Hợp tác AI với NVIDIA.",
            report_language="vi",
            dashboard={
                "core_conclusion": {"one_sentence": "Quan sát rũ bỏ"},
                "intelligence": {"risk_alerts": [f"Rủi ro số {i}" for i in range(1, 7)]},
            },
        )

        out = service.generate_dashboard_report([result], report_date="2026-10-23")

        self.assertIn("### 📝 Phân tích chi tiết", out)
        self.assertIn(long_summary.strip(), out)
        self.assertIn("- **Điểm chính**: Lợi nhuận kỷ lục; Khối ngoại bán ròng", out)
        self.assertIn("- **Tổng hợp**: MA xếp giảm, RSI quanh 30.", out)
        self.assertIn("- **Phân tích cơ bản**: ROE 26%, P/E 11.", out)
        self.assertIn("- **Tóm tắt tin**: Hợp tác AI với NVIDIA.", out)
        self.assertIn("- Rủi ro số 6", out)

    @mock.patch("src.notification.get_config")
    def test_generate_single_stock_report_keeps_full_intel_lists(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False, report_language="vi")
        service = NotificationService()
        long_risk = "Khối ngoại bán ròng liên tục nhiều phiên khiến áp lực cung tại vùng hỗ trợ tăng mạnh"
        result = AnalysisResult(
            code="FPT",
            name="FPT",
            sentiment_score=45,
            trend_prediction="Giảm",
            operation_advice="Quan sát",
            analysis_summary="Tóm tắt.",
            technical_analysis="MA xếp giảm.",
            report_language="vi",
            dashboard={
                "intelligence": {
                    "risk_alerts": [long_risk, "Rủi ro 2", "Rủi ro 3", "Rủi ro 4"],
                    "positive_catalysts": ["Xúc tác 1", "Xúc tác 2", "Xúc tác 3", "Xúc tác 4"],
                    "sentiment_summary": "Tâm lý thận trọng " * 10,
                },
            },
        )

        out = service.generate_single_stock_report(result)

        self.assertIn(f"- {long_risk}", out)
        self.assertIn("- Rủi ro 4", out)
        self.assertIn("- Xúc tác 4", out)
        self.assertIn(("Tâm lý thận trọng " * 10).strip(), out)
        self.assertIn("- **Tổng hợp**: MA xếp giảm.", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_localizes_english_no_dashboard_fallback(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False, report_language="en")
        service = NotificationService()
        result = AnalysisResult(
            code="AAPL",
            name="Apple",
            sentiment_score=61,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Wait for confirmation.",
            report_language="en",
            buy_reason="Momentum remains constructive.",
            risk_warning="Watch for a failed breakout.",
            ma_analysis="Price remains above MA20.",
            volume_analysis="Volume is steady.",
            news_summary="Product cycle remains supportive.",
        )

        out = service.generate_dashboard_report([result], report_date="2026-03-19")

        self.assertIn("Rationale", out)
        self.assertIn("Risk Warning", out)
        self.assertIn("Technicals", out)
        self.assertIn("Moving Averages", out)
        self.assertIn("Volume", out)
        self.assertIn("News Flow", out)
        self.assertNotIn("操作理由", out)
        self.assertNotIn("风险提示", out)
        self.assertNotIn("技术面", out)
        self.assertNotIn("消息面", out)

    @mock.patch("src.notification.get_config")
    def test_generate_single_stock_report_aligns_english_fallback_with_score(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False, report_language="en")
        service = NotificationService()
        result = AnalysisResult(
            code="AAPL",
            name="Apple",
            sentiment_score=65,
            trend_prediction="Sideways",
            operation_advice="Hold",
            analysis_summary="Wait for a cleaner breakout.",
            report_language="en",
            dashboard={
                "core_conclusion": {"one_sentence": "Wait for confirmation."},
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "190",
                        "stop_loss": "182",
                        "take_profit": "205",
                    }
                },
            },
        )

        out = service.generate_single_stock_report(result)

        self.assertIn("Core Conclusion", out)
        self.assertIn("Action Levels", out)
        self.assertIn("Buy", out)

    @mock.patch("src.notification.get_config")
    def test_single_stock_share_image_reads_trend_from_generated_report(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Điều chỉnh về vùng hỗ trợ có thể giải ngân từng phần.",
            dashboard={
                "core_conclusion": {"one_sentence": "Điều chỉnh về vùng hỗ trợ có thể giải ngân từng phần."},
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "1420-1450",
                        "stop_loss": "1350",
                        "take_profit": "1580",
                    }
                },
            },
        )

        markdown = service.generate_single_stock_report(result)
        html = build_share_image_html(markdown, generated_on=date(2026, 7, 31))

        self.assertIn('class="signal-trend positive"', html)
        self.assertIn(">Tăng<", html)
        self.assertIn("Thẻ quyết định cổ phiếu", html)

    @mock.patch("src.notification.get_config")
    def test_dashboard_share_image_reads_vietnamese_volume_line_from_generated_report(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Nắm giữ ổn định.",
            dashboard={
                "core_conclusion": {"one_sentence": "Nắm giữ ổn định."},
                "data_perspective": {
                    "trend_status": {
                        "ma_alignment": "MA xếp tăng",
                        "is_bullish": True,
                        "trend_score": 78,
                    },
                    "price_position": {
                        "current_price": "1450",
                        "ma5": "1442",
                        "ma10": "1430",
                        "ma20": "1408",
                        "bias_ma5": "0.55",
                        "bias_status": "An toàn",
                        "support_level": "1420",
                        "resistance_level": "1490",
                    },
                    "volume_analysis": {
                        "volume_ratio": "1.35",
                        "volume_status": "Khối lượng tăng",
                        "turnover_rate": "0.82",
                        "volume_meaning": "Khối lượng ủng hộ đà tăng",
                    },
                },
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "1420-1450",
                        "stop_loss": "1350",
                        "take_profit": "1580",
                    }
                },
            },
        )

        markdown = service.generate_dashboard_report([result], report_date="2026-07-31")
        html = build_share_image_html(markdown, generated_on=date(2026, 7, 31))

        self.assertIn("Tham chiếu kỹ thuật", html)
        self.assertIn(">Khối lượng<", html)
        self.assertIn("1.35", html)
        self.assertIn("0.82%", html)

    def _make_fundamental_context(self) -> dict:
        return {
            "earnings": {
                "status": "ok",
                "data": {
                    "financial_report": {
                        "report_date": "2024-09-30",
                        "revenue": 1_236_000_000_000.0,  # 1.236 nghìn tỷ -> 1236.00 tỷ VND
                        "net_profit_parent": 60_800_000_000.0,
                        "operating_cash_flow": 72_500_000_000.0,
                        "roe": 22.45,
                    },
                    "dividend": {
                        "events": [
                            {
                                "event_date": "2024-06-26",
                                "ex_dividend_date": "2024-06-26",
                                "cash_dividend_per_share": 500.0,
                                "is_pre_tax": True,
                            }
                        ],
                        "ttm_event_count": 1,
                        "ttm_cash_dividend_per_share": 500.0,
                        "ttm_dividend_yield_pct": 1.85,
                    },
                },
            },
            "growth": {
                "status": "ok",
                "data": {
                    "revenue_yoy": 15.23,
                    "net_profit_yoy": 19.87,
                    "roe": 22.45,
                    "gross_margin": 91.55,
                },
            },
        }

    @mock.patch("src.notification.get_config")
    def test_generate_single_stock_report_appends_fundamental_blocks(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )
        result.fundamental_context = self._make_fundamental_context()

        out = service.generate_single_stock_report(result)

        # Tóm tắt tài chính (số tiền theo tỷ VND). / Financial summary in ty VND.
        self.assertIn("Tóm tắt tài chính", out)
        self.assertIn("2024-09-30", out)
        self.assertIn("1236.00 tỷ VND", out)
        self.assertIn("60.80 tỷ VND", out)
        self.assertIn("22.45%", out)
        self.assertIn("15.23%", out)
        self.assertIn("91.55%", out)
        self.assertNotIn("亿", out)
        # Lợi ích cổ đông. / Shareholder return.
        self.assertIn("Lợi ích cổ đông", out)
        self.assertIn("500.00 VND", out)
        self.assertIn("1.85%", out)
        self.assertIn("2024-06-26", out)
        self.assertNotIn("元", out)

    @mock.patch("src.notification.get_config")
    def test_financial_summary_marks_yoy_when_scope_change_suspected(
        self, mock_get_config: mock.MagicMock
    ):
        """Cờ đổi phạm vi hợp nhất: ô YoY có ⚠️ và có chú thích dưới bảng.

        Suspected scope change: YoY cells carry ⚠️ and a note follows the table.
        """
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="FPT", name="FPT Corp", sentiment_score=40, trend_prediction="Giảm",
            operation_advice="Nắm giữ", analysis_summary="Ổn định",
        )
        context = self._make_fundamental_context()
        context["growth"]["data"].update(
            {"revenue_yoy": -20.05, "net_profit_yoy": 11.84, "yoy_warning": "scope_change_suspected"}
        )
        result.fundamental_context = context

        out = service.generate_single_stock_report(result)

        self.assertIn("-20.05% ⚠️", out)
        self.assertIn("11.84% ⚠️", out)
        self.assertIn("nghi thay đổi phạm vi hợp nhất", out)

    def _render_financial_summary(self, report_update, growth_update, code="TCB"):
        service = NotificationService()
        result = AnalysisResult(
            code=code, name=code, sentiment_score=50, trend_prediction="Đi ngang",
            operation_advice="Nắm giữ", analysis_summary="Ổn định",
        )
        context = self._make_fundamental_context()
        context["earnings"]["data"]["financial_report"].update(report_update)
        context["growth"]["data"].update(growth_update)
        result.fundamental_context = context
        return service.generate_single_stock_report(result)

    @mock.patch("src.notification.get_config")
    def test_financial_summary_bank_uses_operating_income_and_nim(
        self, mock_get_config: mock.MagicMock
    ):
        """Ngân hàng: nhãn tổng thu nhập hoạt động, cột NIM, dòng chỉ số ngân hàng.

        Bank: operating-income label, NIM column and a bank metrics line.
        """
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        out = self._render_financial_summary(
            {"template": "bank", "bank_ratios": {
                "nim": 3.65, "npl_ratio": 1.27, "casa_ratio": 32.53, "cost_to_income": 30.1,
            }},
            {"gross_margin": None, "net_margin": 47.9},
        )

        self.assertIn("| Tổng thu nhập hoạt động |", out)
        self.assertIn("| Thu nhập HĐ so cùng kỳ |", out)
        self.assertNotIn("Doanh thu so cùng kỳ", out)
        self.assertIn("| NIM |", out)
        self.assertNotIn("Biên lợi nhuận gộp", out)
        self.assertIn("| 3.65% |", out)
        self.assertIn("Chỉ số ngân hàng (TTM): NPL 1.27% · CASA 32.53% · CIR 30.10%", out)

    @mock.patch("src.notification.get_config")
    def test_financial_summary_insurer_uses_insurance_revenue_and_net_margin(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        out = self._render_financial_summary(
            {"template": "insurance"}, {"gross_margin": None, "net_margin": 6.42}, code="BVH",
        )

        self.assertIn("| Doanh thu thuần KD bảo hiểm |", out)
        self.assertIn("| Biên lợi nhuận ròng |", out)
        self.assertIn("| 6.42% |", out)
        self.assertNotIn("Chỉ số ngân hàng", out)

    @mock.patch("src.notification.get_config")
    def test_financial_summary_corporate_keeps_revenue_and_gross_margin(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        out = self._render_financial_summary(
            {"template": "corporate"}, {"net_margin": 19.8}, code="FPT",
        )

        self.assertIn("| Kỳ báo cáo | Doanh thu |", out)
        self.assertIn("| Biên lợi nhuận gộp |", out)
        self.assertIn("91.55%", out)
        self.assertNotIn("Biên lợi nhuận ròng", out)

    @mock.patch("src.notification.get_config")
    def test_financial_summary_has_no_scope_note_without_warning(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG", name="Hòa Phát", sentiment_score=72, trend_prediction="Tăng",
            operation_advice="Nắm giữ", analysis_summary="Ổn định",
        )
        result.fundamental_context = self._make_fundamental_context()

        out = service.generate_single_stock_report(result)

        self.assertIn("Tóm tắt tài chính", out)
        self.assertNotIn("⚠️ Số so cùng kỳ", out)
        self.assertNotIn("15.23% ⚠️", out)

    @mock.patch("src.notification.get_config")
    def test_generate_single_stock_report_skips_fundamental_blocks_when_missing(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )

        out = service.generate_single_stock_report(result)

        self.assertNotIn("Tóm tắt tài chính", out)
        self.assertNotIn("Lợi ích cổ đông", out)

    @mock.patch("src.notification.get_config")
    def test_generate_single_stock_report_handles_partial_fundamental_context(
        self, mock_get_config: mock.MagicMock
    ):
        """Only dividend data present — render shareholder return, skip the other two."""
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )
        result.fundamental_context = {
            "earnings": {
                "status": "partial",
                "data": {
                    "dividend": {
                        "events": [],
                        "ttm_event_count": 0,
                        "ttm_cash_dividend_per_share": 1000,
                    }
                },
            },
        }

        out = service.generate_single_stock_report(result)

        self.assertNotIn("Tóm tắt tài chính", out)
        self.assertIn("Lợi ích cổ đông", out)
        self.assertIn("1,000.00 VND", out)

    @mock.patch("src.notification.get_config")
    def test_dividend_currency_falls_back_to_financial_when_missing(
        self, mock_get_config: mock.MagicMock
    ):
        """Payload thiếu dividend.currency và financial_report.currency thì mặc định VND.

        Without any currency on the payload, amounts default to VND.
        """
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
        )
        result.fundamental_context = {
            "earnings": {
                "status": "ok",
                "data": {
                    "financial_report": {"report_date": "2026-03-31", "revenue": 4.5e10},
                    "dividend": {
                        "events": [{"event_date": "2025-06-20", "ex_dividend_date": "2025-06-20"}],
                        "ttm_event_count": 1,
                        "ttm_cash_dividend_per_share": 1500,
                    },
                },
            },
        }

        out = service.generate_single_stock_report(result)

        self.assertIn("1,500.00 VND", out)
        self.assertIn("45.00 tỷ VND", out)

    @mock.patch("src.notification.get_config")
    def test_generate_dashboard_report_appends_fundamental_blocks(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(report_renderer_enabled=False)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
            dashboard={
                "core_conclusion": {"one_sentence": "Nắm giữ ổn định"},
                "battle_plan": {
                    "sniper_points": {
                        "ideal_buy": "1600",
                        "stop_loss": "1500",
                        "take_profit": "1800",
                    }
                },
            },
        )
        result.fundamental_context = self._make_fundamental_context()

        out = service.generate_dashboard_report([result], report_date="2026-05-20")

        self.assertIn("Tóm tắt tài chính", out)
        self.assertIn("Lợi ích cổ đông", out)
        self.assertIn("1236.00 tỷ VND", out)

    @mock.patch("src.notification.get_config")
    def test_history_compare_context_uses_cache(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(report_history_compare_n=3)
        service = NotificationService()
        result = AnalysisResult(
            code="HPG",
            name="Hòa Phát",
            sentiment_score=72,
            trend_prediction="Tăng",
            operation_advice="Nắm giữ",
            analysis_summary="Ổn định",
            query_id="q-1",
        )

        with mock.patch(
            "src.services.history_comparison_service.get_signal_changes_batch",
            return_value={"HPG": []},
        ) as mock_batch:
            first = service._get_history_compare_context([result])
            second = service._get_history_compare_context([result])

        self.assertEqual(first, {"history_by_code": {"HPG": []}})
        self.assertEqual(second, {"history_by_code": {"HPG": []}})
        mock_batch.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("smtplib.SMTP_SSL")
    def test_send_to_email_via_notification_service(
        self, mock_smtp_ssl: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            email_sender="user@qq.com",
            email_password="PASS",
            email_receivers=["default@example.com"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()
        self.assertIn(NotificationChannel.EMAIL, service.get_available_channels())

        ok = service.send("email content")

        self.assertTrue(ok)
        mock_smtp_ssl.assert_called_once()
        mock_smtp_ssl.return_value.send_message.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("smtplib.SMTP_SSL")
    def test_send_to_email_via_notification_service_strips_hidden_market_metadata(
        self, mock_smtp_ssl: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            email_sender="user@qq.com",
            email_password="PASS",
            email_receivers=["default@example.com"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()

        ok = service.send("[dsa-market-region]: # (cn)\n\n# 🎯 Market Review\n\nBody")

        self.assertTrue(ok)
        msg = mock_smtp_ssl.return_value.send_message.call_args[0][0]
        payloads = msg.get_payload()
        self.assertNotIn("[dsa-market-region]", payloads[0].get_payload(decode=True).decode("utf-8"))
        self.assertNotIn("[dsa-market-region]", payloads[1].get_payload(decode=True).decode("utf-8"))

    @mock.patch("src.notification.get_config")
    def test_email_text_fallback_strips_hidden_market_metadata_before_sender(
        self, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            email_sender="user@qq.com",
            email_password="PASS",
            email_receivers=["default@example.com"],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()
        service.send_to_email = mock.MagicMock(return_value=True)

        ok = service._send_to_static_channel(
            NotificationChannel.EMAIL,
            "[dsa-market-region]: # (cn)\n\n# 🎯 Market Review\n\nBody",
            image_bytes=None,
            email_stock_codes=None,
            email_send_to_all=False,
            route_type="report",
        )

        self.assertTrue(ok)
        service.send_to_email.assert_called_once_with(
            "# 🎯 Market Review\n\nBody",
            receivers=None,
        )

    @mock.patch("src.notification.get_config")
    def test_static_text_channels_strip_hidden_market_metadata_before_sender(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config()
        service = NotificationService()
        raw_content = "[dsa-market-region]: # (cn)\n\n# 🎯 Market Review\n\nBody"
        expected = "# 🎯 Market Review\n\nBody"
        cases = [
            (NotificationChannel.NTFY, "send_to_ntfy"),
            (NotificationChannel.GOTIFY, "send_to_gotify"),
            (NotificationChannel.CUSTOM, "send_to_custom"),
        ]

        for channel, method_name in cases:
            with self.subTest(channel=channel.value), mock.patch.object(
                service, method_name, return_value=True
            ) as mock_sender:
                ok = service._send_to_static_channel(
                    channel,
                    raw_content,
                    image_bytes=None,
                    email_stock_codes=None,
                    email_send_to_all=False,
                    route_type="report",
                )

                self.assertTrue(ok)
                mock_sender.assert_called_once_with(expected)

    @mock.patch("src.notification.get_config")
    @mock.patch("smtplib.SMTP_SSL")
    def test_send_to_email_with_stock_group_routing(
        self, mock_smtp_ssl: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            email_sender="user@qq.com",
            email_password="PASS",
            email_receivers=["default@example.com"],
            stock_email_groups=[(["000001", "HPG"], ["group@example.com"])],
        )
        mock_get_config.return_value = cfg

        service = NotificationService()
        self.assertIn(NotificationChannel.EMAIL, service.get_available_channels())

        server = mock_smtp_ssl.return_value

        ok = service.send("content", email_stock_codes=["000001"])

        self.assertTrue(ok)
        mock_smtp_ssl.assert_called_once()
        server.send_message.assert_called_once()
        msg = server.send_message.call_args[0][0]
        self.assertIn("group@example.com", msg["To"])

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_gotify_via_notification_service(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(gotify_url="https://gotify.example", gotify_token="secret-token")
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        self.assertIn(NotificationChannel.GOTIFY, service.get_available_channels())

        ok = service.send("gotify content")

        self.assertTrue(ok)
        mock_post.assert_called_once()
        self.assertEqual(mock_post.call_args.args[0], "https://gotify.example/message")
        self.assertEqual(mock_post.call_args.kwargs["headers"]["X-Gotify-Key"], "secret-token")
        self.assertEqual(mock_post.call_args.kwargs["json"]["message"], "gotify content")
        self.assertEqual(
            mock_post.call_args.kwargs["json"]["extras"]["client::display"]["contentType"],
            "text/markdown",
        )

    @mock.patch("src.notification.get_config")
    def test_gotify_without_token_is_not_available(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(gotify_url="https://gotify.example")

        service = NotificationService()

        self.assertNotIn(NotificationChannel.GOTIFY, service.get_available_channels())
        self.assertFalse(service.is_available())

    @mock.patch("src.notification.get_config")
    def test_gotify_blank_token_is_not_available(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(
            gotify_url="https://gotify.example",
            gotify_token="   ",
        )

        service = NotificationService()

        self.assertNotIn(NotificationChannel.GOTIFY, service.get_available_channels())
        self.assertFalse(service.is_available())

    @mock.patch("src.notification.get_config")
    def test_gotify_message_endpoint_is_not_available(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(
            gotify_url="https://gotify.example/message",
            gotify_token="secret-token",
        )

        service = NotificationService()

        self.assertNotIn(NotificationChannel.GOTIFY, service.get_available_channels())
        self.assertFalse(service.is_available())

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_gotify_does_not_trigger_markdown_to_image(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            gotify_url="https://gotify.example",
            gotify_token="secret-token",
            markdown_to_image_channels=["gotify"],
        )
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        with mock.patch("src.md2img.markdown_to_image", return_value=b"png") as mock_md2img:
            ok = service.send("gotify content")

        self.assertTrue(ok)
        mock_md2img.assert_not_called()
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_ntfy_via_notification_service(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(ntfy_url="https://ntfy.sh/dsa-topic")
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        self.assertIn(NotificationChannel.NTFY, service.get_available_channels())

        ok = service.send("ntfy content")

        self.assertTrue(ok)
        mock_post.assert_called_once()
        self.assertEqual(mock_post.call_args.args[0], "https://ntfy.sh")
        self.assertEqual(mock_post.call_args.kwargs["json"]["topic"], "dsa-topic")

    @mock.patch("src.notification.get_config")
    def test_ntfy_url_without_topic_is_not_available(self, mock_get_config: mock.MagicMock):
        mock_get_config.return_value = _make_config(ntfy_url="https://ntfy.sh")

        service = NotificationService()

        self.assertNotIn(NotificationChannel.NTFY, service.get_available_channels())
        self.assertFalse(service.is_available())

    @mock.patch("src.notification.get_config")
    def test_ntfy_url_with_unsupported_scheme_is_not_available(
        self, mock_get_config: mock.MagicMock
    ):
        mock_get_config.return_value = _make_config(ntfy_url="ntfy://ntfy.sh/dsa-topic")

        service = NotificationService()

        self.assertNotIn(NotificationChannel.NTFY, service.get_available_channels())
        self.assertFalse(service.is_available())

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_ntfy_does_not_trigger_markdown_to_image(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            ntfy_url="https://ntfy.sh/dsa-topic",
            markdown_to_image_channels=["ntfy"],
        )
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200)

        service = NotificationService()
        with mock.patch("src.md2img.markdown_to_image", return_value=b"png") as mock_md2img:
            ok = service.send("ntfy content")

        self.assertTrue(ok)
        mock_md2img.assert_not_called()
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_pushover_via_notification_service(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(
            pushover_user_key="USER",
            pushover_api_token="TOKEN",
        )
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200, {"status": 1})

        service = NotificationService()
        self.assertIn(NotificationChannel.PUSHOVER, service.get_available_channels())

        ok = service.send("pushover content")

        self.assertTrue(ok)
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_slack_via_notification_service_with_webhook(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(slack_webhook_url="https://hooks.slack.com/services/T/B/xxx")
        mock_get_config.return_value = cfg
        resp = mock.MagicMock()
        resp.status_code = 200
        resp.text = "ok"
        mock_post.return_value = resp

        service = NotificationService()
        self.assertIn(NotificationChannel.SLACK, service.get_available_channels())

        ok = service.send("slack content")

        self.assertTrue(ok)
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_slack_via_notification_service_with_bot(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(slack_bot_token="xoxb-test", slack_channel_id="C123")
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200, {"ok": True})

        service = NotificationService()
        self.assertIn(NotificationChannel.SLACK, service.get_available_channels())

        ok = service.send("slack bot content")

        self.assertTrue(ok)
        mock_post.assert_called_once()

    @mock.patch("src.notification.get_config")
    @mock.patch("requests.post")
    def test_send_to_telegram_via_notification_service(
        self, mock_post: mock.MagicMock, mock_get_config: mock.MagicMock
    ):
        cfg = _make_config(telegram_bot_token="TOKEN", telegram_chat_id="123")
        mock_get_config.return_value = cfg
        mock_post.return_value = _make_response(200, {"ok": True})

        service = NotificationService()
        self.assertIn(NotificationChannel.TELEGRAM, service.get_available_channels())

        ok = service.send("hello telegram")

        self.assertTrue(ok)
        mock_post.assert_called_once()

if __name__ == "__main__":
    unittest.main()

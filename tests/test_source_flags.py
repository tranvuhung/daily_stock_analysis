# -*- coding: utf-8 -*-
"""Kiểm thử cờ bật/tắt chủ động cho từng nguồn dữ liệu.

Tests for the per-source ``*_ENABLED`` flags.
"""

import logging
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from data_provider import source_flags
from data_provider.base import DataFetcherManager
from data_provider.source_flags import is_source_enabled


class _StubFetcher:
    def __init__(self, name: str, priority: int):
        self.name = name
        self.priority = priority


_SOURCE_ENV = (
    "VCI_ENABLED", "SSI_ENABLED", "YFINANCE_ENABLED", "FIREANT_ENABLED",
    "VNSTOCK_ENABLED", "FIINTRADE_ENABLED", "VCI_FINANCIALS_ENABLED",
)


def _clean_env(**overrides):
    """Môi trường không có cờ nguồn nào, trừ các cờ truyền vào (FiinTrade luôn tắt)."""

    env = {k: v for k, v in os.environ.items() if k not in _SOURCE_ENV}
    env["FIINTRADE_ENABLED"] = "false"
    env.update(overrides)
    return env


def _build_manager(**env):
    fireant_module = SimpleNamespace(FireAntFetcher=MagicMock(return_value=_StubFetcher("FireAntFetcher", 3)))
    with patch.dict(os.environ, _clean_env(**env), clear=True), patch(
        "data_provider.vci_fetcher.VciFetcher", return_value=_StubFetcher("VciFetcher", 0)
    ), patch(
        "data_provider.ssi_fetcher.SsiFetcher", return_value=_StubFetcher("SsiFetcher", 1)
    ), patch(
        "data_provider.yfinance_fetcher.YfinanceFetcher", return_value=_StubFetcher("YfinanceFetcher", 4)
    ), patch.dict(sys.modules, {"data_provider.fireant_fetcher": fireant_module}):
        return DataFetcherManager()


class TestIsSourceEnabled(unittest.TestCase):
    def setUp(self) -> None:
        source_flags._warned.clear()

    def test_defaults_keep_previous_behaviour(self) -> None:
        with patch.dict(os.environ, _clean_env(), clear=True):
            os.environ.pop("FIINTRADE_ENABLED")
            self.assertTrue(is_source_enabled("VCI_ENABLED"))
            self.assertTrue(is_source_enabled("SSI_ENABLED"))
            self.assertTrue(is_source_enabled("YFINANCE_ENABLED"))
            self.assertTrue(is_source_enabled("FIINTRADE_ENABLED"))
            self.assertFalse(is_source_enabled("FIREANT_ENABLED"))
            self.assertFalse(is_source_enabled("VNSTOCK_ENABLED"))

    def test_accepts_common_spellings(self) -> None:
        for raw, expected in (("false", False), ("0", False), ("No", False), ("OFF", False),
                              ("true", True), ("1", True), ("yes", True), ("On", True)):
            with patch.dict(os.environ, {"FIREANT_ENABLED": raw}):
                self.assertEqual(is_source_enabled("FIREANT_ENABLED"), expected, raw)

    def test_empty_value_uses_default(self) -> None:
        with patch.dict(os.environ, {"VCI_ENABLED": "  "}):
            self.assertTrue(is_source_enabled("VCI_ENABLED"))

    def test_invalid_value_uses_default_and_warns_once(self) -> None:
        with patch.dict(os.environ, {"SSI_ENABLED": "maybe"}), self.assertLogs(
            "data_provider.source_flags", level=logging.WARNING
        ) as logs:
            self.assertTrue(is_source_enabled("SSI_ENABLED"))
            self.assertTrue(is_source_enabled("SSI_ENABLED"))
        self.assertEqual(len(logs.records), 1)

    def test_vci_disabled_turns_off_vci_financials(self) -> None:
        from data_provider.vci_fetcher import is_vci_financials_enabled

        with patch.dict(os.environ, {"VCI_ENABLED": "false", "VCI_FINANCIALS_ENABLED": "true"}):
            self.assertFalse(is_vci_financials_enabled())
        with patch.dict(os.environ, {"VCI_ENABLED": "true", "VCI_FINANCIALS_ENABLED": "true"}):
            self.assertTrue(is_vci_financials_enabled())


class TestManagerSourceFlags(unittest.TestCase):
    def test_default_sources_unchanged(self) -> None:
        manager = _build_manager()
        self.assertEqual(manager.available_fetchers, ["VciFetcher", "SsiFetcher", "YfinanceFetcher"])

    def test_each_builtin_source_can_be_disabled(self) -> None:
        self.assertEqual(_build_manager(VCI_ENABLED="false").available_fetchers, ["SsiFetcher", "YfinanceFetcher"])
        self.assertEqual(_build_manager(SSI_ENABLED="false").available_fetchers, ["VciFetcher", "YfinanceFetcher"])
        self.assertEqual(_build_manager(YFINANCE_ENABLED="false").available_fetchers, ["VciFetcher", "SsiFetcher"])

    def test_fireant_is_opt_in(self) -> None:
        manager = _build_manager(FIREANT_ENABLED="true")
        self.assertEqual(
            manager.available_fetchers, ["VciFetcher", "SsiFetcher", "FireAntFetcher", "YfinanceFetcher"]
        )

    def test_all_sources_disabled_logs_error_without_raising(self) -> None:
        with self.assertLogs("data_provider.base", level=logging.ERROR) as logs:
            manager = _build_manager(VCI_ENABLED="false", SSI_ENABLED="false", YFINANCE_ENABLED="false")
        self.assertEqual(manager.available_fetchers, [])
        self.assertTrue(any("Không còn nguồn" in record.getMessage() for record in logs.records))

    def test_realtime_order_skips_disabled_sources(self) -> None:
        manager = DataFetcherManager(fetchers=[_StubFetcher("VciFetcher", 0)])
        config = SimpleNamespace(realtime_source_priority="ssi,vci")
        with patch("src.config.get_config", return_value=config):
            with patch.dict(os.environ, {"SSI_ENABLED": "false"}):
                self.assertEqual(manager._vn_realtime_source_order(), ["VciFetcher"])
            with patch.dict(os.environ, {"SSI_ENABLED": "true", "VCI_ENABLED": "true"}):
                self.assertEqual(manager._vn_realtime_source_order(), ["SsiFetcher", "VciFetcher"])


class TestCapabilityServiceFlags(unittest.TestCase):
    def test_disabled_builtin_source_reports_flag(self) -> None:
        from src.services.data_capability_service import DataCapabilityService

        manager = DataFetcherManager(fetchers=[_StubFetcher("SsiFetcher", 1)])
        with patch.dict(os.environ, {"VCI_ENABLED": "false"}):
            overview = DataCapabilityService(
                config=SimpleNamespace(realtime_source_priority="ssi,vci"), fetcher_manager=manager
            ).get_overview()
        vci = next(item for item in overview["providers"] if item["name"] == "vci")
        self.assertFalse(vci["enabled"])
        self.assertEqual(vci["status"], "unconfigured")
        self.assertIn("disabled_by_flag", vci["warnings"])
        fireant = next(item for item in overview["providers"] if item["name"] == "fireant")
        self.assertEqual(fireant["status"], "unconfigured")


if __name__ == "__main__":
    unittest.main()

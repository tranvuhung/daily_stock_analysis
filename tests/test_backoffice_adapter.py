# -*- coding: utf-8 -*-
"""Adapter Back-office: ánh xạ mã BE đã xác nhận, trường cũ / mới, parse thời gian.

Adapter tests: BE-confirmed code mapping, legacy vs new fields, time parsing.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from src.integrations.backoffice import BackofficeSchemaError, BackofficeValidationError
from src.integrations.backoffice import adapter
from src.integrations.backoffice.parsing import (
    format_query_date,
    mask_identifier,
    parse_date,
    parse_datetime,
    to_decimal,
    validate_date_range,
)

FIXTURES = Path(__file__).parent / "fixtures" / "backoffice"


def load_data(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"), parse_float=Decimal)["data"]


def account(**overrides):
    raw = {"custCode": "000001", "accountNo": "0000011", "custType": 1, "accountType": 1, "status": 1}
    raw.update(overrides)
    return adapter.normalize_sub_account(raw)


@pytest.mark.parametrize("cust_type, kind, residency", [
    (1, "individual", "domestic"),
    (2, "institution", "domestic"),
    (3, "individual", "foreign"),
    (4, "institution", "foreign"),
])
def test_customer_type_mapping(cust_type, kind, residency):
    result = account(custType=cust_type)
    assert (result.customer_kind, result.residency, result.customer_type_code) == (kind, residency, cust_type)


@pytest.mark.parametrize("status, expected", [(1, "active"), (0, "inactive"), (2, "inactive"), (None, "inactive")])
def test_status_only_one_is_active(status, expected):
    assert account(status=status).status == expected


def test_unknown_codes_marked_unknown_and_logged(caplog):
    result = account(custType=9, accountType=8)
    assert (result.sub_account_type, result.customer_kind, result.residency) == ("unknown", "unknown", "unknown")
    assert result.sub_account_type_code == 8
    assert "custType=9" in caplog.text


def test_country_code_helper():
    assert adapter.is_vietnam_country("000") is True
    assert adapter.is_vietnam_country("840") is False
    assert adapter.is_vietnam_country(None) is None


def test_missing_identity_fields_raise():
    with pytest.raises(BackofficeSchemaError):
        adapter.normalize_sub_account({"custCode": "000001"})


def test_positions_new_fields_split_t1_t2():
    result = adapter.normalize_positions(load_data("positions_new_fields.json"), sub_account="0000011")
    hpg = result.positions[0]
    assert hpg.exchange == "HOSE"
    assert hpg.pending_receive_qty == Decimal("2000")
    assert [(d.bucket, d.qty, d.settle_date) for d in hpg.pending_receive_detail] == [
        ("T1", Decimal("1500"), None), ("T2", Decimal("500"), None)]
    assert hpg.pending_sell_qty == Decimal("1000")
    assert hpg.is_marginable is True and hpg.margin_ratio == Decimal("50")


@pytest.mark.parametrize("t1_field,t2_field", [
    ("pendingReceiveQtyT1", "pendingReceiveQtyT2"),        # tên BE trả thật
    ("pending_receive_qty_01", "pending_receive_qty_02"),  # tên BE từng thông báo
])
def test_pending_receive_qty_t1_t2_field_names(t1_field, t2_field):
    raw = load_data("positions.json")[0]
    raw.pop("pendReceiveQty", None)
    raw.update({t1_field: 300, t2_field: 0})
    hpg = adapter.normalize_positions([raw], sub_account="0000011").positions[0]
    assert hpg.pending_receive_qty == Decimal("300")
    assert [(d.bucket, d.qty) for d in hpg.pending_receive_detail] == [("T1", Decimal("300"))]


def test_normalize_margin_unknown_status_and_missing_field():
    raw = load_data("margin.json")
    assert adapter.normalize_margin(raw).margin_status == "normal"
    assert adapter.normalize_margin(dict(raw, marginStatus="FORCE_SELL")).margin_status == "force_sell"
    assert adapter.normalize_margin(dict(raw, marginStatus="x")).margin_status == "unknown"
    missing = dict(raw)
    missing.pop("currentRatio")
    with pytest.raises(BackofficeSchemaError):
        adapter.normalize_margin(missing)
    with pytest.raises(BackofficeSchemaError):
        adapter.normalize_margins(raw)            # batch phải là mảng


def test_position_missing_required_field_raises():
    raw = load_data("positions.json")[0]
    raw.pop("avgCost")
    with pytest.raises(BackofficeSchemaError):
        adapter.normalize_positions([raw], sub_account="0000011")


def test_position_llm_dict_is_json_safe():
    result = adapter.normalize_positions(load_data("positions.json"), sub_account="0000011")
    payload = result.to_llm_dict()
    json.dumps(payload)  # không lỗi: Decimal / datetime đã chuyển sang chuỗi
    assert payload["positions"][0]["avg_cost"] == "25350.0"
    assert payload["skipped_zero_price_symbols"] == ["HO4"]


def test_balance_new_fields_split_t1_t2():
    balance = adapter.normalize_balance(load_data("balance_new_fields.json"), sub_account="0000011")
    assert balance.pending_receive_cash == Decimal("250000.00")
    assert [(d.bucket, d.amount) for d in balance.pending_receive_cash_detail] == [("T1", Decimal("250000.00"))]
    assert balance.advance_available is None


def test_balance_without_any_pending_cash_field_is_none():
    raw = dict(load_data("balance.json"))
    raw.pop("pendingReceiveCashDetail")
    assert adapter.normalize_balance(raw, sub_account="0000011").pending_receive_cash is None


def test_balance_not_object_raises():
    with pytest.raises(BackofficeSchemaError):
        adapter.normalize_balance([], sub_account="0000011")


def test_empty_lists_and_null_data():
    assert adapter.normalize_sub_accounts(None) == []
    assert adapter.normalize_watchlists([]) == []
    assert adapter.normalize_positions(None, sub_account="0000011").positions == []


# ------------------------------------------------------------------ parsing


def test_parse_datetime_formats():
    seven_digits = parse_datetime("2026-11-18T14:48:28.6693091+07:00")
    assert seven_digits == datetime(2026, 11, 18, 14, 48, 28, 669309, tzinfo=timezone(timedelta(hours=7)))
    naive = parse_datetime("2026-11-18T09:00:00")
    assert naive.utcoffset() == timedelta(hours=7)
    assert parse_datetime("2026-11-18T02:00:00Z").utcoffset() == timedelta(0)
    assert parse_datetime("") is None and parse_datetime("not a date") is None


def test_parse_date_formats():
    assert parse_date("2007-03-01") == date(2007, 3, 1)
    assert parse_date("03/10/2022") == date(2022, 10, 3)
    assert parse_date("2026-11-18T14:48:28.6693091+07:00") == date(2026, 11, 18)
    assert parse_date(None) is None and parse_date("31/31/2022") is None


def test_to_decimal_handles_api_values():
    assert to_decimal(0) == Decimal("0")
    assert to_decimal(0.1) == Decimal("0.1")
    assert to_decimal("-100001.00") == Decimal("-100001.00")
    assert to_decimal(True) is None and to_decimal("abc") is None and to_decimal("") is None


def test_query_date_and_range():
    assert format_query_date(date(2026, 1, 5)) == "05/01/2026"
    validate_date_range(date(2025, 11, 18), date(2026, 11, 18))  # đúng 365 ngày: hợp lệ
    with pytest.raises(BackofficeValidationError):
        validate_date_range(date(2025, 11, 17), date(2026, 11, 18))


def test_mask_identifier():
    assert mask_identifier("0000011") == "00***11"
    assert mask_identifier("123") == "***"
    assert mask_identifier(None) == "***"

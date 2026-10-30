# -*- coding: utf-8 -*-
"""Read-only notification configuration diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Literal, Optional, Sequence, Tuple

from src.config import Config
from src.notification import ChannelDetector, NotificationChannel, NotificationService
from src.notification_noise import (
    NOTIFICATION_SEVERITIES,
    P4_NOISE_ENV_KEYS,
    is_supported_notification_severity,
    parse_notification_quiet_hours,
    validate_notification_timezone,
)
from src.notification_routing import (
    NOTIFICATION_ROUTE_CONFIGS,
    ROUTABLE_NOTIFICATION_CHANNELS,
    split_notification_route_channels,
)
from src.notification_sender.gotify_sender import resolve_gotify_message_endpoint
from src.notification_sender.ntfy_sender import resolve_ntfy_endpoint

KeyTier = Literal["minimal", "advanced"]
IssueSeverity = Literal["error", "warning", "info"]
ChannelKind = Literal["configured", "fallback", "context"]


@dataclass(frozen=True)
class NotificationKeySpec:
    """Metadata for a notification-related configuration key."""

    key: str
    tier: KeyTier
    description: str
    channel: str


@dataclass(frozen=True)
class NotificationChannelSpec:
    """Baseline metadata for one notification channel."""

    channel: str
    display_name: str
    kind: ChannelKind
    minimal_keys: Tuple[str, ...]
    alternative_minimal_keys: Tuple[Tuple[str, ...], ...] = ()
    advanced_keys: Tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class NotificationDiagnosticIssue:
    """One diagnostic message."""

    severity: IssueSeverity
    code: str
    message: str
    key: Optional[str] = None


@dataclass(frozen=True)
class NotificationDiagnosticResult:
    """Structured notification diagnostic result."""

    configured_channels: Tuple[str, ...]
    errors: Tuple[NotificationDiagnosticIssue, ...]
    warnings: Tuple[NotificationDiagnosticIssue, ...]
    info: Tuple[NotificationDiagnosticIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.errors


CHANNEL_SPECS: Tuple[NotificationChannelSpec, ...] = (
    NotificationChannelSpec(
        channel=NotificationChannel.TELEGRAM.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.TELEGRAM),
        kind="configured",
        minimal_keys=("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"),
        advanced_keys=("TELEGRAM_MESSAGE_THREAD_ID",),
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.EMAIL.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.EMAIL),
        kind="configured",
        minimal_keys=("EMAIL_SENDER", "EMAIL_PASSWORD"),
        advanced_keys=("EMAIL_RECEIVERS", "EMAIL_SENDER_NAME"),
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.PUSHOVER.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.PUSHOVER),
        kind="configured",
        minimal_keys=("PUSHOVER_USER_KEY", "PUSHOVER_API_TOKEN"),
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.NTFY.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.NTFY),
        kind="configured",
        minimal_keys=("NTFY_URL",),
        advanced_keys=("NTFY_TOKEN", "WEBHOOK_VERIFY_SSL"),
        note="NTFY_URL must include the topic path, e.g. https://ntfy.sh/my-topic.",
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.GOTIFY.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.GOTIFY),
        kind="configured",
        minimal_keys=("GOTIFY_URL", "GOTIFY_TOKEN"),
        advanced_keys=("WEBHOOK_VERIFY_SSL",),
        note="GOTIFY_URL is the server base URL; the sender appends /message.",
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.CUSTOM.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.CUSTOM),
        kind="configured",
        minimal_keys=("CUSTOM_WEBHOOK_URLS",),
        advanced_keys=("CUSTOM_WEBHOOK_BEARER_TOKEN", "CUSTOM_WEBHOOK_BODY_TEMPLATE", "WEBHOOK_VERIFY_SSL"),
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.DISCORD.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.DISCORD),
        kind="configured",
        minimal_keys=("DISCORD_WEBHOOK_URL",),
        alternative_minimal_keys=(("DISCORD_BOT_TOKEN", "DISCORD_MAIN_CHANNEL_ID"),),
        advanced_keys=("DISCORD_INTERACTIONS_PUBLIC_KEY",),
        note="Webhook URL or bot token + channel ID can enable Discord.",
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.SLACK.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.SLACK),
        kind="configured",
        minimal_keys=("SLACK_WEBHOOK_URL",),
        alternative_minimal_keys=(("SLACK_BOT_TOKEN", "SLACK_CHANNEL_ID"),),
        note="Webhook URL or bot token + channel ID can enable Slack.",
    ),
    NotificationChannelSpec(
        channel=NotificationChannel.UNKNOWN.value,
        display_name=ChannelDetector.get_channel_name(NotificationChannel.UNKNOWN),
        kind="fallback",
        minimal_keys=(),
        note="Fallback enum value only; it is not configured from static environment keys.",
    ),
)

KEY_SPECS: Tuple[NotificationKeySpec, ...] = tuple(
    NotificationKeySpec(key=key, tier="minimal", description="Required to enable the channel.", channel=spec.channel)
    for spec in CHANNEL_SPECS
    for key in (
        spec.minimal_keys
        + tuple(key for key_group in spec.alternative_minimal_keys for key in key_group)
    )
) + tuple(
    NotificationKeySpec(key=key, tier="advanced", description="Optional channel behavior or security setting.", channel=spec.channel)
    for spec in CHANNEL_SPECS
    for key in spec.advanced_keys
) + tuple(
    NotificationKeySpec(
        key=route["env_key"],
        tier="advanced",
        description=route["description"],
        channel="routing",
    )
    for route in NOTIFICATION_ROUTE_CONFIGS.values()
) + tuple(
    NotificationKeySpec(
        key=key,
        tier="advanced",
        description="Optional notification noise-control setting.",
        channel="noise",
    )
    for key in P4_NOISE_ENV_KEYS
)

P0_ACTIONS_ENV_KEYS: Tuple[str, ...] = (
    "CUSTOM_WEBHOOK_BODY_TEMPLATE",
    "WEBHOOK_VERIFY_SSL",
)

P3_ROUTE_ENV_KEYS: Tuple[str, ...] = tuple(
    route["env_key"] for route in NOTIFICATION_ROUTE_CONFIGS.values()
)

P4_NOISE_ACTIONS_ENV_KEYS: Tuple[str, ...] = P4_NOISE_ENV_KEYS

P6_CHANNEL_ACTIONS_ENV_KEYS: Tuple[str, ...] = (
    "NTFY_URL",
    "NTFY_TOKEN",
    "GOTIFY_URL",
    "GOTIFY_TOKEN",
)


def _value(config: Config, attr: str):
    return getattr(config, attr, None)


def _has(config: Config, attr: str) -> bool:
    value = _value(config, attr)
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return value is not None and str(value).strip() != ""


def _issue(
    severity: IssueSeverity,
    code: str,
    message: str,
    key: Optional[str] = None,
) -> NotificationDiagnosticIssue:
    return NotificationDiagnosticIssue(severity=severity, code=code, message=message, key=key)


def _require_pair(
    config: Config,
    *,
    left_attr: str,
    right_attr: str,
    left_key: str,
    right_key: str,
    channel_name: str,
    errors: List[NotificationDiagnosticIssue],
    warnings: Optional[List[NotificationDiagnosticIssue]] = None,
    severity: IssueSeverity = "error",
) -> None:
    left = _has(config, left_attr)
    right = _has(config, right_attr)
    target = errors if severity == "error" else warnings
    if target is None:
        target = errors
    if left and not right:
        target.append(
            _issue(
                severity,
                "partial_channel_config",
                f"{channel_name} đã cấu hình {left_key} nhưng thiếu {right_key}, kênh này sẽ không được bật.",
                key=right_key,
            )
        )
    if right and not left:
        target.append(
            _issue(
                severity,
                "partial_channel_config",
                f"{channel_name} đã cấu hình {right_key} nhưng thiếu {left_key}, kênh này sẽ không được bật.",
                key=left_key,
            )
        )


def run_notification_diagnostics(config: Config) -> NotificationDiagnosticResult:
    """Run read-only diagnostics for notification configuration."""

    configured = tuple(channel.value for channel in NotificationService.detect_configured_channels(config))
    errors: List[NotificationDiagnosticIssue] = []
    warnings: List[NotificationDiagnosticIssue] = []
    info: List[NotificationDiagnosticIssue] = [
        _issue(
            "info",
            "context_channels_runtime_only",
            "Kênh ngữ cảnh Telegram (trả lời theo phiên chat) chỉ xác định được khi chạy, không thể đánh giá đầy đủ chỉ từ .env tĩnh. / Telegram context replies are runtime-only.",
        ),
        _issue(
            "info",
            "phase_scope",
            "Chẩn đoán thông báo kiểm tra cấu hình cơ bản của kênh, chẩn đoán chỉ đọc, kiểm thử Web, cấu hình định tuyến P3, cấu hình giảm nhiễu P4 và kênh ntfy/Gotify P6.",
        ),
    ]

    if not configured:
        errors.append(
            _issue(
                "error",
                "no_channels_configured",
                "Đã cấu hình 0 kênh thông báo; để gửi thông báo, hãy cấu hình minimal key cho ít nhất một kênh.",
            )
        )

    if _has(config, "ntfy_url"):
        ntfy_server_url, ntfy_topic = resolve_ntfy_endpoint(getattr(config, "ntfy_url", None))
        if not ntfy_server_url or not ntfy_topic:
            errors.append(
                _issue(
                    "error",
                    "invalid_ntfy_url",
                    "NTFY_URL phải chứa topic path, ví dụ https://ntfy.sh/my-topic.",
                    key="NTFY_URL",
                )
            )

    if _has(config, "gotify_url"):
        gotify_endpoint = resolve_gotify_message_endpoint(getattr(config, "gotify_url", None))
        if not gotify_endpoint:
            errors.append(
                _issue(
                    "error",
                    "invalid_gotify_url",
                    "GOTIFY_URL phải là base URL của Gotify server, không chứa /message, ví dụ https://gotify.example.",
                    key="GOTIFY_URL",
                )
            )

    _require_pair(
        config,
        left_attr="telegram_bot_token",
        right_attr="telegram_chat_id",
        left_key="TELEGRAM_BOT_TOKEN",
        right_key="TELEGRAM_CHAT_ID",
        channel_name="Telegram",
        errors=errors,
    )
    _require_pair(
        config,
        left_attr="email_sender",
        right_attr="email_password",
        left_key="EMAIL_SENDER",
        right_key="EMAIL_PASSWORD",
        channel_name="Email",
        errors=errors,
    )
    _require_pair(
        config,
        left_attr="pushover_user_key",
        right_attr="pushover_api_token",
        left_key="PUSHOVER_USER_KEY",
        right_key="PUSHOVER_API_TOKEN",
        channel_name="Pushover",
        errors=errors,
    )
    _require_pair(
        config,
        left_attr="gotify_url",
        right_attr="gotify_token",
        left_key="GOTIFY_URL",
        right_key="GOTIFY_TOKEN",
        channel_name="Gotify",
        errors=errors,
    )
    _require_pair(
        config,
        left_attr="discord_bot_token",
        right_attr="discord_main_channel_id",
        left_key="DISCORD_BOT_TOKEN",
        right_key="DISCORD_MAIN_CHANNEL_ID",
        channel_name="Discord Bot",
        errors=errors,
        warnings=warnings,
        severity="warning" if _has(config, "discord_webhook_url") else "error",
    )
    _require_pair(
        config,
        left_attr="slack_bot_token",
        right_attr="slack_channel_id",
        left_key="SLACK_BOT_TOKEN",
        right_key="SLACK_CHANNEL_ID",
        channel_name="Slack Bot",
        errors=errors,
        warnings=warnings,
        severity="warning" if _has(config, "slack_webhook_url") else "error",
    )

    if _has(config, "ntfy_token") and not _has(config, "ntfy_url"):
        warnings.append(
            _issue(
                "warning",
                "advanced_without_minimal",
                "Đã cấu hình NTFY_TOKEN nhưng thiếu NTFY_URL, kênh ntfy sẽ không được bật.",
                key="NTFY_URL",
            )
        )
    if (
        _has(config, "custom_webhook_bearer_token")
        or _has(config, "custom_webhook_body_template")
    ) and not _has(config, "custom_webhook_urls"):
        warnings.append(
            _issue(
                "warning",
                "advanced_without_minimal",
                "Đã cấu hình tuỳ chọn nâng cao của Webhook tuỳ chỉnh nhưng thiếu CUSTOM_WEBHOOK_URLS, kênh Webhook tuỳ chỉnh sẽ không được bật.",
                key="CUSTOM_WEBHOOK_URLS",
            )
        )

    configured_set = set(configured)
    for route_type, route_config in NOTIFICATION_ROUTE_CONFIGS.items():
        route_channels = getattr(config, route_config["config_attr"], []) or []
        if not route_channels:
            continue

        valid_channels, invalid_channels = split_notification_route_channels(route_channels)
        if invalid_channels:
            errors.append(
                _issue(
                    "error",
                    "invalid_route_channel",
                    (
                        f"{route_config['env_key']} chứa kênh thông báo không xác định: {', '.join(invalid_channels)}; "
                        f"giá trị hợp lệ: {', '.join(ROUTABLE_NOTIFICATION_CHANNELS)}."
                    ),
                    key=route_config["env_key"],
                )
            )

        disabled_channels = [channel for channel in valid_channels if channel not in configured_set]
        if disabled_channels:
            warnings.append(
                _issue(
                    "warning",
                    "route_channel_not_configured",
                    (
                        f"{route_config['env_key']} định tuyến {route_type} tới kênh chưa bật: "
                        f"{', '.join(disabled_channels)}; các kênh này sẽ không nhận loại thông báo này."
                    ),
                    key=route_config["env_key"],
                )
            )

    if getattr(config, "notification_quiet_hours", ""):
        try:
            parse_notification_quiet_hours(config.notification_quiet_hours)
        except ValueError as exc:
            errors.append(
                _issue(
                    "error",
                    "invalid_quiet_hours",
                    f"Cấu hình NOTIFICATION_QUIET_HOURS không hợp lệ: {exc}",
                    key="NOTIFICATION_QUIET_HOURS",
                )
            )

    if getattr(config, "notification_timezone", ""):
        try:
            validate_notification_timezone(config.notification_timezone)
        except ValueError as exc:
            errors.append(
                _issue(
                    "error",
                    "invalid_notification_timezone",
                    f"Cấu hình NOTIFICATION_TIMEZONE không hợp lệ: {exc}",
                    key="NOTIFICATION_TIMEZONE",
                )
            )

    min_severity = getattr(config, "notification_min_severity", "") or ""
    if min_severity and not is_supported_notification_severity(min_severity):
        errors.append(
            _issue(
                "error",
                "invalid_notification_min_severity",
                (
                    "Cấu hình NOTIFICATION_MIN_SEVERITY không hợp lệ; "
                    f"giá trị hợp lệ: {', '.join(NOTIFICATION_SEVERITIES)}."
                ),
                key="NOTIFICATION_MIN_SEVERITY",
            )
        )

    if getattr(config, "notification_daily_digest_enabled", False):
        warnings.append(
            _issue(
                "warning",
                "reserved_daily_digest",
                (
                    "NOTIFICATION_DAILY_DIGEST_ENABLED hiện là cấu hình dự phòng; "
                    "P4 không gửi bản tóm tắt hằng ngày và không lưu nội dung tóm tắt."
                ),
                key="NOTIFICATION_DAILY_DIGEST_ENABLED",
            )
        )

    return NotificationDiagnosticResult(
        configured_channels=configured,
        errors=tuple(errors),
        warnings=tuple(warnings),
        info=tuple(info),
    )


def _format_issues(title: str, issues: Sequence[NotificationDiagnosticIssue]) -> List[str]:
    if not issues:
        return [f"{title}: Không có"]
    lines = [f"{title}:"]
    for item in issues:
        key_suffix = f" [{item.key}]" if item.key else ""
        lines.append(f"- {item.code}{key_suffix}: {item.message}")
    return lines


def format_notification_diagnostics(result: NotificationDiagnosticResult) -> str:
    """Format diagnostics for CLI output without exposing secret values."""

    lines = [
        "Chẩn đoán cấu hình thông báo",
        f"Số kênh đã cấu hình: {len(result.configured_channels)}",
    ]
    if result.configured_channels:
        channel_names = [
            ChannelDetector.get_channel_name(NotificationChannel(channel))
            for channel in result.configured_channels
        ]
        lines.append("Danh sách kênh: " + ", ".join(channel_names))
    else:
        lines.append("Danh sách kênh: (không có)")

    lines.append("")
    lines.extend(_format_issues("Errors", result.errors))
    lines.append("")
    lines.extend(_format_issues("Warnings", result.warnings))
    lines.append("")
    lines.extend(_format_issues("Info", result.info))
    return "\n".join(lines)

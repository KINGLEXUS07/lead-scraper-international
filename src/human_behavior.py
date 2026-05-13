from dataclasses import dataclass
from datetime import datetime


RISK_MARKERS = {
    "blocked": (
        "captcha",
        "challenge",
        "checkpoint",
        "verify your identity",
        "verifier votre identite",
        "vérifier votre identité",
        "suspicious activity",
    ),
    "login_required": (
        "login required",
        "connectez-vous",
        "se connecter",
        "log in",
    ),
}


@dataclass(frozen=True)
class HumanBehaviorPolicy:
    action_delay_sec: tuple[int, int] = (2, 6)
    profile_delay_sec: tuple[int, int] = (15, 35)
    scroll_steps: tuple[int, int] = (2, 5)
    scroll_px: tuple[int, int] = (250, 900)
    daily_action_limit: int = 120
    work_start_hour: int = 8
    work_end_hour: int = 21


def action_delay_ms(policy: HumanBehaviorPolicy, jitter: float) -> int:
    return _range_value_ms(policy.action_delay_sec, jitter)


def profile_delay_ms(policy: HumanBehaviorPolicy, jitter: float) -> int:
    return _range_value_ms(policy.profile_delay_sec, jitter)


def scroll_plan(
    policy: HumanBehaviorPolicy,
    jitter_values: list[float],
) -> list[dict[str, int]]:
    min_steps, max_steps = policy.scroll_steps
    steps = max(min_steps, min(max_steps, len(jitter_values)))
    selected = jitter_values[:steps]
    return [
        {
            "delta_y": _range_value(policy.scroll_px, jitter),
            "pause_ms": _range_value((900, 2100), jitter),
        }
        for jitter in selected
    ]


def detect_risk_state(text: str) -> str:
    normalized = _normalize(text)
    for state, markers in RISK_MARKERS.items():
        if any(marker in normalized for marker in markers):
            return state
    return "ok"


def should_stop_for_daily_limit(actions_today: int, daily_limit: int) -> bool:
    return actions_today >= daily_limit


def is_within_work_window(
    moment: datetime,
    start_hour: int,
    end_hour: int,
) -> bool:
    return start_hour <= moment.hour < end_hour


def _range_value(bounds: tuple[int, int], jitter: float) -> int:
    low, high = bounds
    bounded_jitter = max(0.0, min(1.0, jitter))
    return int(low + ((high - low) * bounded_jitter))


def _range_value_ms(bounds: tuple[int, int], jitter: float) -> int:
    low, high = bounds
    bounded_jitter = max(0.0, min(1.0, jitter))
    return int((low + ((high - low) * bounded_jitter)) * 1000)


def _normalize(value: str) -> str:
    return (
        value.casefold()
        .replace("é", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("à", "a")
        .replace("ç", "c")
    )

from datetime import datetime, timezone

from src.human_behavior import (
    HumanBehaviorPolicy,
    action_delay_ms,
    detect_risk_state,
    is_within_work_window,
    profile_delay_ms,
    scroll_plan,
    should_stop_for_daily_limit,
)


def test_action_delay_ms_is_within_policy_range():
    policy = HumanBehaviorPolicy(action_delay_sec=(2, 5))

    delay = action_delay_ms(policy, jitter=0.5)

    assert delay == 3500


def test_profile_delay_ms_is_within_policy_range():
    policy = HumanBehaviorPolicy(profile_delay_sec=(10, 20))

    delay = profile_delay_ms(policy, jitter=0.25)

    assert delay == 12500


def test_scroll_plan_is_non_linear_and_bounded():
    policy = HumanBehaviorPolicy(scroll_steps=(3, 3), scroll_px=(300, 900))

    plan = scroll_plan(policy, jitter_values=[0.0, 0.5, 1.0])

    assert plan == [
        {"delta_y": 300, "pause_ms": 900},
        {"delta_y": 600, "pause_ms": 1500},
        {"delta_y": 900, "pause_ms": 2100},
    ]


def test_detect_risk_state_finds_blocking_markers():
    text = "Nous devons vérifier votre identité avant de continuer."

    assert detect_risk_state(text) == "blocked"


def test_detect_risk_state_returns_ok_when_no_marker():
    assert detect_risk_state("Accueil Marketplace Groupes") == "ok"


def test_daily_limit_stops_at_limit():
    assert should_stop_for_daily_limit(actions_today=100, daily_limit=100) is True
    assert should_stop_for_daily_limit(actions_today=99, daily_limit=100) is False


def test_work_window_uses_hour_bounds():
    inside = datetime(2026, 5, 6, 10, 0, tzinfo=timezone.utc)
    outside = datetime(2026, 5, 6, 23, 0, tzinfo=timezone.utc)

    assert is_within_work_window(inside, start_hour=8, end_hour=20) is True
    assert is_within_work_window(outside, start_hour=8, end_hour=20) is False

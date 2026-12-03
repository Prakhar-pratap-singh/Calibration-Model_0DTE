"""Unit tests for gclib (roadmap 3.2: 'build it first and test it hardest').

The four hand-constructed sequences from 3.2 are checked for both counters, with the correct count worked out by
inspection in each docstring. Barrier width b = 1 and anchor 0, so the grid levels are the integers."""
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, SRC)

import gclib  # noqa: E402


def counts(prices, counter):
    path = np.asarray(prices, dtype=float)
    if counter == "rung":
        return gclib.count_crossings(path, 1.0, 0.0)
    return gclib.count_crossings_exit(path, 1.0, 0.0)


# ---- the four roadmap cases -----------------------------------------------------------------------------------

def test_monotone_run():
    """0.5 -> 3.5 passes levels 1, 2, 3 on the way up: 3 up crossings under both counters."""
    prices = [0.5, 1.5, 2.5, 3.5]
    assert counts(prices, "rung") == (3, 0)
    assert counts(prices, "exit") == (3, 0)


def test_single_reversal():
    """Up through 1 and 2, then back down to 0.5.
    Rung counter: levels 2 and 1 are re-crossed on the way down, so 2 up and 2 down.
    Re-centering counter: after touching level 2 the next event needs level 3 or a move below level 1; the drop to
    0.5 goes below 1 once, so 2 up and 1 down. Re-crossing level 2 itself is not an exit."""
    prices = [0.5, 1.5, 2.5, 1.5, 0.5]
    assert counts(prices, "rung") == (2, 2)
    assert counts(prices, "exit") == (2, 1)


def test_oscillation_around_one_level():
    """Price flickers 0.9 <-> 1.1 around level 1 without going anywhere.
    Rung counter: every flicker is a crossing, 3 up and 2 down. Re-centering counter: one up crossing, then the
    flickers never get a full barrier away from level 1, so nothing more."""
    prices = [0.9, 1.1, 0.9, 1.1, 0.9, 1.1]
    assert counts(prices, "rung") == (3, 2)
    assert counts(prices, "exit") == (1, 0)


def test_gap_spanning_several_levels():
    """A jump from 0.5 to 4.2 crosses levels 1-4 in one step, and a jump back to 0.7 crosses 4, 3, 2, 1.
    Rung counter: 4 up, 4 down. Re-centering counter: 4 up (last level 4), then the fall to 0.7 goes below 3, 2 and
    1, which is 3 down crossings (level 4 itself is the centre and is not counted)."""
    prices = [0.5, 4.2, 0.7]
    assert counts(prices, "rung") == (4, 4)
    assert counts(prices, "exit") == (4, 3)


# ---- conventions ----------------------------------------------------------------------------------------------

def test_exact_landing_on_a_level():
    """A price exactly on a level has reached it (it belongs to the rung above). 0.5 -> 1.0 is one up crossing;
    coming back to 0.5 is a rung change but not a full barrier from level 1."""
    prices = [0.5, 1.0, 0.5]
    assert counts(prices, "rung") == (1, 1)
    assert counts(prices, "exit") == (1, 0)


def test_flat_path_has_no_crossings():
    prices = [100.2] * 50
    assert gclib.count_crossings(np.asarray(prices), 0.5, 0.0) == (0, 0)
    assert gclib.count_crossings_exit(np.asarray(prices), 0.5, 0.0) == (0, 0)


def test_halving_b_on_a_monotone_run_doubles_level_count():
    path = np.linspace(100.0, 110.0, 1001)
    assert gclib.count_crossings_exit(path, 1.0, 0.0) == (10, 0)
    assert gclib.count_crossings_exit(path, 0.5, 0.0) == (20, 0)


def test_rung_net_equals_rung_displacement():
    rng = np.random.default_rng(1)
    path = 100.0 + np.cumsum(rng.normal(0.0, 0.3, 2000))
    n_up, n_down = gclib.count_crossings(path, 0.7, 99.9)
    start = np.floor((path[0] - 99.9) / 0.7)
    end = np.floor((path[-1] - 99.9) / 0.7)
    assert n_up - n_down == end - start


def test_exit_counter_never_exceeds_rung_counter():
    rng = np.random.default_rng(2)
    for _ in range(20):
        path = 600.0 + np.cumsum(rng.normal(0.0, 0.2, 800))
        rung = sum(gclib.count_crossings(path, 0.5, 600.13))
        exit_ = sum(gclib.count_crossings_exit(path, 0.5, 600.13))
        assert exit_ <= rung


def test_events_sum_to_totals_and_bars_are_valid():
    rng = np.random.default_rng(3)
    o = 600 + np.cumsum(rng.normal(0, 0.2, 390))
    c = o + rng.normal(0, 0.2, 390)
    h = np.maximum(o, c) + 0.05
    l = np.minimum(o, c) - 0.05
    for rule in ["closes", "high_low"]:
        for counter in ["exit", "rung"]:
            bars, ups, downs = gclib.session_events(o, h, l, c, 0.5, 600.0, rule, counter)
            path, _ = gclib.session_path(o, h, l, c, rule)
            if counter == "exit":
                assert (ups.sum(), downs.sum()) == gclib.count_crossings_exit(path, 0.5, 600.0)
            else:
                assert (ups.sum(), downs.sum()) == gclib.count_crossings(path, 0.5, 600.0)
            assert bars.min() >= 0 and bars.max() <= 389


def test_high_low_path_order():
    o = np.array([10.0, 10.0])
    h = np.array([11.0, 11.0])
    l = np.array([9.0, 9.0])
    c = np.array([10.5, 9.5])
    path, bar_of_point = gclib.high_low_path(o, h, l, c)
    assert path.tolist() == [10.0, 9.0, 11.0, 10.5, 10.0, 11.0, 9.0, 9.5]
    assert bar_of_point.tolist() == [0, 0, 0, 0, 1, 1, 1, 1]


# ---- the bridge-exact simulator counter ----------------------------------------------------------------------

def test_bridge_counter_matches_plain_counter_when_steps_are_tiny():
    rng = np.random.default_rng(4)
    levels = np.cumsum(rng.normal(0.0, 0.002, 20000)) + 0.37
    u_up = rng.random(levels.size - 1)
    u_down = rng.random(levels.size - 1)
    bridge = gclib.exit_counts_bridge(levels, 1e-9, u_up, u_down)
    plain = gclib.count_crossings_exit(levels, 1.0, 0.0)
    assert bridge == plain


def test_bridge_counter_recovers_sigma_squared_over_b_squared():
    """Expected exits of a Brownian motion from a centred band of half-width b in time T: sigma^2 T / b^2."""
    rng = np.random.default_rng(5)
    step_sd = 0.08            # in barrier units, close to the SPY 1-second value
    n_steps = 20000
    expected = n_steps * step_sd ** 2
    totals = []
    for _ in range(60):
        levels = np.cumsum(rng.normal(0.0, step_sd, n_steps + 1)) + rng.random()
        u_up = rng.random(n_steps)
        u_down = rng.random(n_steps)
        n_up, n_down = gclib.exit_counts_bridge(levels, step_sd, u_up, u_down)
        totals.append(n_up + n_down)
    ratio = np.mean(totals) / expected
    assert abs(ratio - 1.0) < 0.04


# ---- simulation helpers ---------------------------------------------------------------------------------------

def test_minute_bars_from_seconds():
    path = np.arange(0, 121, dtype=float)
    o, h, l, c = gclib.minute_bars_from_seconds(path, 60)
    assert o.tolist() == [0.0, 60.0]
    assert c.tolist() == [60.0, 120.0]
    assert h.tolist() == [60.0, 120.0]
    assert l.tolist() == [0.0, 60.0]


# ---- pricing --------------------------------------------------------------------------------------------------

def test_skellam_put_call_parity():
    strikes = np.arange(590, 611, 1.0)
    calls, puts = gclib.skellam_option_prices(600.37, strikes, 0.74, 120.0, 1.0)
    assert np.allclose(calls - puts, 600.37 - strikes, atol=1e-9)


def test_skellam_far_strikes_not_truncated():
    """1.5: the range is set from the farthest strike, so a strike 40 barriers out still gets its tail mass."""
    calls, _ = gclib.skellam_option_prices(600.0, np.array([630.0]), 0.75, 400.0, 1.0)
    assert calls[0] > 0


def test_skellam_converges_to_bachelier_as_b_shrinks():
    spot = 600.0
    sigma_dollars = 6.0                # $ s.d. per session-day
    strikes = np.arange(590, 611, 1.0)
    normal_calls, _ = gclib.bachelier_option_prices(spot, strikes, sigma_dollars, 1.0)
    errors = []
    for b in [2.0, 1.0, 0.5, 0.1]:
        lam = (sigma_dollars / b) ** 2
        calls, _ = gclib.skellam_option_prices(spot, strikes, b, lam, 1.0)
        errors.append(np.abs(calls - normal_calls).max())
    assert errors[-1] < 0.01
    assert errors == sorted(errors, reverse=True)


def test_bs_parity_and_limits():
    strikes = np.array([590.0, 600.0, 610.0])
    calls, puts = gclib.bs_option_prices(600.0, strikes, 0.15, 1.0 / 252)
    assert np.allclose(calls - puts, 600.0 - strikes)
    calls0, puts0 = gclib.bs_option_prices(600.0, strikes, 0.15, 0.0)
    assert calls0.tolist() == [10.0, 0.0, 0.0]


def test_pit_is_uniform_under_the_model():
    rng = np.random.default_rng(6)
    mu = 60.0
    ups = rng.poisson(mu, 20000)
    downs = rng.poisson(mu, 20000)
    terminal = 600.0 + 0.74 * (ups - downs) + rng.uniform(-0.37, 0.37, 20000)
    pit = gclib.skellam_pit(600.0, terminal, 0.74, 120.0, 1.0)
    histogram, _ = np.histogram(pit, bins=10, range=(0, 1))
    assert histogram.min() > 1800 and histogram.max() < 2200


# ---- statistics -----------------------------------------------------------------------------------------------

def test_dispersion_index_of_poisson_is_near_one():
    rng = np.random.default_rng(7)
    index, p_value = gclib.dispersion_test(rng.poisson(30, 5000))
    assert abs(index - 1.0) < 0.06 and p_value > 0.01


def test_diebold_mariano_detects_a_better_forecast():
    rng = np.random.default_rng(8)
    base = rng.normal(size=500) ** 2
    mean, statistic, p_value = gclib.diebold_mariano(base, base + 0.5 + rng.normal(0, 0.1, 500), 5)
    assert mean < 0 and statistic < -5 and p_value < 1e-6


def test_barrier_width_matches_series_version():
    rng = np.random.default_rng(9)
    closes = 600 * np.exp(np.cumsum(rng.normal(0, 0.01, 60)))
    import pandas as pd
    series = pd.Series(closes, index=pd.bdate_range("2025-01-01", periods=60))
    table = gclib.trailing_barrier_table(series, 21, 120)
    direct = gclib.barrier_width(closes[:-1], 120)
    assert table["b"].iloc[-1] == pytest.approx(direct)

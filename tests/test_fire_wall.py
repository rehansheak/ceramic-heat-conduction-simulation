import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import design_search as ds  # noqa: E402
import fire_wall as fw  # noqa: E402
import practical_checks as pc  # noqa: E402
import verify_math as vm  # noqa: E402


def test_simple_rule_is_second_order_when_k_is_constant():
    assert all(3.8 < r < 4.2 for r in vm.check_formula()["error_ratio_per_halving"])


def test_simple_rule_fails_and_conserved_flux_works_when_k_varies():
    r = vm.check_variable_k()
    assert r["conserved_flux_C"] == pytest.approx(r["exact_C"], abs=0.01)
    assert abs(r["simple_rule_C"] - r["exact_C"]) > 100


def test_melting_front_and_heated_wall_match_exact_solutions():
    m, h = vm.check_melting(), vm.check_heated_wall()
    assert m["model_front_mm"] == pytest.approx(m["exact_front_mm"], rel=0.02)
    assert h["model_C"] == pytest.approx(h["exact_C"], rel=0.02)


def test_energy_balances_with_boiling_steam_and_falling_boards():
    r = vm.check_energy_and_grid()
    assert max(r["energy_error"].values()) < 1e-9
    times = list(r["grid_minutes"].values())
    assert max(times) - min(times) < 0.02 * times[-1]


def test_charring_times_match_eurocode_5():
    c = vm.check_fire_tests()
    for h, model, code in zip(c["board_mm"], c["model_min"], c["eurocode5_min"]):
        assert abs(model - code) < (1.5 if h >= 12 else 4)
    assert all(abs(w["model"] - w["code"]) < 10 for w in c["walls"].values())


def test_measured_gypsum_curve_holds_the_heat_chemistry_predicts():
    absorbed = fw.integrate(fw.GYPSUM_CP - 1050)[215] - fw.integrate(fw.GYPSUM_CP - 1050)[100]
    assert absorbed == pytest.approx(fw.HEATS["gypsum"][0], rel=0.05)


def test_batts_have_their_labelled_r_value():
    assert 0.0889 / fw.FIBREGLASS.k[24] / 0.17611 == pytest.approx(13, rel=0.01)
    assert 0.0889 / fw.MINERAL_WOOL.k[24] / 0.17611 == pytest.approx(15, rel=0.01)


def test_main_findings():
    plain, x, gel = (ds.evaluate(d) for d in (ds.PLAIN, ds.TYPE_X_WALL, ds.GEL_TYPE_X))
    assert plain["minutes"] < 0.6 * x["minutes"] and x["cost"] < 0.10
    assert gel["minutes"] > x["minutes"] + 10
    wet, second = ds.evaluate(ds.GEL_WALL), ds.evaluate(ds.SECOND_SHEET)
    assert abs(wet["minutes"] - second["minutes"]) < 3 and wet["cost"] < 0.6 * second["cost"]


def test_only_foil_keeps_the_water_in():
    years = pc.run()["years_to_lose_30_percent"]
    assert years["polyethylene, 0.1 mm"] < 5 < 50 < years["aluminium foil laminate"]


def test_real_prices_favour_drywall():
    import prices
    for half in prices.HALF_INCH:
        limits = prices.break_even(half)
        assert 0.35 < limits["12 mm packet vs a second sheet of 1/2 in"] < 0.45 < prices.READY_MADE
        p = prices.per_ft2(half)
        hour_of_drywall = 60 / (p["two_layers_type_x"] - p["type_x"])
        packets = (71 - 56) / (0.43 - 0.06)
        assert hour_of_drywall > 1.3 * packets

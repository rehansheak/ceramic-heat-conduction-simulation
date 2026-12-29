"""
Checks every formula against something that is known independently.

A. Is "left + right - 2 * middle" the right heat formula?
   A1  constant k: error against the exact answer falls 4x each time the grid is halved
   A2  first script's insulated edge (copy the neighbour) against a mirrored edge
   A3  k that changes with temperature: simple rule against conserved flux, steady state
       has an exact answer
B. Does the wall model (fire_wall.py) get known problems right?
   B1  melting front: Neumann's exact solution
   B2  a wall heated by hot gas: exact erfc solution
   B3  energy in = energy stored + energy out, with boiling, steam and falling drywall
   B4  half the cell size gives the same answer
C. Does it match real fire tests?
   C1  minutes until wood behind drywall chars: Eurocode 5 formula, fitted to furnace tests
   C2  whole 2x4 walls: times the US building code assigns

Nothing in fire_wall.py was tuned to make part C agree.

Run:  python verify_math.py
"""

import json
import math

import numpy as np

import fire_wall as fw
from fire_wall import GAP, Layer, Material, drywall, first_time, integrate, simulate, wall_minutes


# ------------------------------------------------------------------ A. formula

def slab(nx, edge="mirror", t_end=30.0, alpha=1.5 / (2500 * 850), L=0.02, hot=800.0, start=25.0):
    """Left + right - 2 * middle on nx points. x = 0 held hot, x = L insulated. Mid-depth temperature."""
    dx = L / (nx - 1)
    steps = math.ceil(t_end / (0.25 * dx * dx / alpha))
    r = alpha * t_end / steps / dx**2
    T = np.full(nx, start)
    T[0] = hot
    for _ in range(steps):
        new = T.copy()
        new[1:-1] += r * (T[2:] + T[:-2] - 2 * T[1:-1])
        new[-1] = T[-1] + 2 * r * (T[-2] - T[-1]) if edge == "mirror" else new[-2]
        T = new
    return T[nx // 2]


def slab_exact(t, alpha=1.5 / (2500 * 850), L=0.02, hot=800.0, start=25.0):
    n = np.arange(200)
    lam = (2 * n + 1) * np.pi / (2 * L)
    return hot + (start - hot) * np.sum(4 / ((2 * n + 1) * np.pi) * np.sin(lam * L / 2) * np.exp(-alpha * lam**2 * t))


def check_formula():
    exact = slab_exact(30.0)
    out = {"exact_C": float(exact), "grid_points": [11, 21, 41, 81]}
    out["error_C"] = [float(abs(slab(n) - exact)) for n in out["grid_points"]]
    out["error_ratio_per_halving"] = [a / b for a, b in zip(out["error_C"], out["error_C"][1:])]
    out["first_script_edge_error_C"] = float(abs(slab(101, "copy") - exact))
    out["mirrored_edge_error_C"] = float(abs(slab(101) - exact))
    return out


def check_variable_k(n=41, k_cold=0.1, k_hot=1.0, hot=800.0, cold=20.0):
    """
    Steady heat flow with k rising in a straight line from k_cold to k_hot. Integrating
    k dT gives the exact profile (Kirchhoff). Compare two update rules at mid-depth.
    """
    k = lambda T: k_cold + (k_hot - k_cold) * (T - cold) / (hot - cold)
    flux = np.linspace(hot, cold, n)
    simple = flux.copy()
    for _ in range(40000):
        kf = 0.5 * (k(flux[1:]) + k(flux[:-1]))
        q = kf * (flux[:-1] - flux[1:])
        flux[1:-1] += 0.4 / k_hot * (q[:-1] - q[1:])
        simple[1:-1] += 0.4 * k(simple[1:-1]) / k_hot * (simple[2:] + simple[:-2] - 2 * simple[1:-1])
    a = (k_hot - k_cold) / (hot - cold)
    area = k_cold * (hot - cold) + a * (hot - cold) ** 2 / 2      # integral of k dT
    mid = cold + (-k_cold + math.sqrt(k_cold**2 + a * area)) / a   # half of it lies below mid-depth
    return {"exact_C": mid, "conserved_flux_C": float(flux[n // 2]), "simple_rule_C": float(simple[n // 2])}


# ---------------------------------------------------------------- B. wall model

HUGE = 1e7      # W/m2K, holds a face at the gas temperature


def plain(k, rho_c, extra=None):
    heat = integrate(np.full_like(fw.GRID, rho_c))
    return Material("test", np.full_like(fw.GRID, k), heat if extra is None else heat + extra)


def check_melting():
    """Solid at its melting point (20 C), face jumps to 200 C. Front depth = 2 a sqrt(alpha t)."""
    k, rho_c, latent = 1.0, 2e6, 4e8
    stefan = rho_c * 180 / latent
    lo, hi = 1e-6, 3.0
    for _ in range(100):
        a = (lo + hi) / 2
        lo, hi = (a, hi) if a * math.exp(a * a) * math.erf(a) * math.sqrt(math.pi) < stefan else (lo, a)
    t = 1800.0
    exact = 2 * a * math.sqrt(k / rho_c * t)
    melt = np.clip(fw.GRID - 20, 0, 1) * latent                    # melts between 20 and 21 C
    r = simulate([Layer(plain(k, rho_c, melt), 0.08, 0.0005)], t / 60, fire=lambda m: np.full_like(m, 200.0),
                 hc_fire=HUGE, e_fire=0.0, hc_room=0.0, e_room=0.0, every=30)
    T = r["T"][-1]
    front = float(np.interp(-20.5, -T, r["x"]))
    return {"exact_front_mm": exact * 1000, "model_front_mm": front * 1000}


def check_heated_wall():
    """Thick wall, hot gas at 500 C, h = 40: exact erfc solution at 10 mm after 10 minutes."""
    k, rho_c, h, t, x = 0.5, 1e6, 40.0, 600.0, 0.01
    al = k / rho_c
    s = x / (2 * math.sqrt(al * t))
    exact = 20 + 480 * (math.erfc(s) - math.exp(h * x / k + h * h * al * t / k**2) * math.erfc(s + h * math.sqrt(al * t) / k))
    r = simulate([Layer(plain(k, rho_c), 0.15, 0.0005)], t / 60, fire=lambda m: np.full_like(m, 500.0), hc_fire=h, e_fire=0.0,
                 hc_room=0.0, e_room=0.0, every=10)
    now = [np.interp(x, r["x"], row) for row in r["T"]]
    return {"exact_C": exact, "model_C": float(np.interp(10.0, r["min"], now)) if r["min"][-1] >= 10 else float(np.interp(10.0, r["min"][-2:], now[-2:]))}


def packet_wall(name="hydrogel", t=0.006):
    p = Layer(fw.absorber(name, t), t)
    return [drywall(), p, GAP, p, drywall()]


def check_energy_and_grid():
    out = {"energy_error": {}, "grid_minutes": {}}
    for name in ("hydrogel", "alum", "ATH"):
        for kept in (0.0, 1.0):
            r = simulate(packet_wall(name), 60, steam_kept=kept)
            out["energy_error"][f"{name}, steam kept {kept:.0f}"] = float(r["energy_error"])
    for refine in (0.5, 1, 2):
        out["grid_minutes"][str(refine)] = wall_minutes(packet_wall(), refine=refine)
    return out


# ----------------------------------------------------------------- C. real tests

def char_minutes(mm, density):
    """Minutes until the face of a stud behind one sheet of drywall reaches 300 C."""
    r = simulate([Layer(fw.gypsum(density), mm / 1000), Layer(fw.WOOD, 0.0889, 0.002)], 60)
    b = r["bounds"][1]
    return first_time(r["min"], 0.5 * (r["T"][:, b - 1] + r["T"][:, b]), fw.CHAR)


def check_fire_tests():
    boards = [9.5, 12.5, 15.0, 18.0]
    out = {"board_mm": boards, "eurocode5_min": [2.8 * h - 14 for h in boards]}
    out["model_min"] = [char_minutes(h, 812.5) for h in boards]          # density of the board the data came from
    out["model_min_light_board"] = [char_minutes(h, 640) for h in boards]
    double = Layer(fw.REGULAR, 0.0254, falls_min=2.8 * 19.05 - 14)       # Eurocode 5: outer sheet + half the inner one
    out["walls"] = {
        "1/2 in regular each side": {"model": wall_minutes([drywall(), GAP, drywall()]), "code": 35},
        "5/8 in Type X each side": {"model": wall_minutes([drywall(.625, True), GAP, drywall(.625, True)]), "code": 60},
        "two 1/2 in regular each side": {"model": wall_minutes([double, GAP, double]), "code": 60},
    }
    return out


def run():
    return {"A1_A2_formula": check_formula(), "A3_variable_k": check_variable_k(), "B1_melting": check_melting(),
            "B2_heated_wall": check_heated_wall(), "B3_B4_energy_grid": check_energy_and_grid(), "C_fire_tests": check_fire_tests()}


if __name__ == "__main__":
    result = run()
    with open("results/verification.json", "w") as fh:
        json.dump(result, fh, indent=2)
    print(json.dumps(result, indent=2))

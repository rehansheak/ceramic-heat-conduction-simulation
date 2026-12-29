"""
One-dimensional fire model of a real house wall.

The first models in this repository (heat_conduction_simulation.py and
composite_model.py) heat a ceramic slab whose properties never change. A house
wall in a fire is different in five ways, and each one is handled here:

1. It has layers (drywall, insulation, a packet, drywall), so heat has to cross
   joins between materials. Flux is conserved across every join.
2. Properties change a lot with temperature, so k(T) sits inside the flux.
3. Drywall, salts and wet gels absorb heat by losing water. Enthalpy is tracked,
   so no latent heat is skipped when a cell crosses a reaction in one step.
4. A fire heats a wall by radiation and convection. The wall face is not simply
   held at the fire's temperature.
5. Drywall falls off, fibreglass melts, and a spent packet leaves a gap.

The heat equation solved in every cell is

    dH/dt = d/dx ( k(T) dT/dx )

For constant k and equal cells this is exactly the familiar
"left + right - 2 * middle" rule. verify_math.py checks that, and shows what goes
wrong if the simple rule is used when k is not constant.

Temperatures are in C, lengths in m, time in s. Simulation only, no experiments.
"""

from dataclasses import dataclass, field

import numpy as np
from numba import njit

SIGMA = 5.670374e-8
T_ROOM = 20.0
GRID = np.arange(0.0, 1401.0)      # property tables, 1 C apart
C_WATER, H_VAP = 4186.0, 2.257e6   # J/kgK, J/kg at 100 C


def curve(points):
    """Straight lines between (temperature, value) points."""
    t, v = zip(*points)
    return np.interp(GRID, t, v)


def k_air(T):
    """Still air, W/mK. Power-law fit, within about 3% of tables from 20 to 1000 C."""
    return 0.0257 * ((T + 273.15) / 293.15) ** 0.80


def k_fibre(k_room):
    """
    Batt insulation: air conduction plus radiation through the fibres (Rosseland,
    16/3 sigma T^3 / beta). beta is set so the batt has its labelled R-value at 24 C.
    """
    radiative = 16 / 3 * SIGMA * (GRID + 273.15) ** 3
    beta = radiative[24] / (k_room - k_air(24.0))
    return k_air(GRID) + radiative / beta


@dataclass
class Material:
    name: str
    k: np.ndarray                 # W/mK on GRID
    heat: np.ndarray              # J/m3 on GRID, measured from 0 C, reactions included
    free_water: float = 0.0       # kg/m3 that boils at 100 C
    bound_water: float = 0.0      # kg/m3 released by reactions
    release: np.ndarray = field(default_factory=lambda: np.zeros_like(GRID))  # share released by T
    k_dry: np.ndarray = None      # used once the free water is gone
    density: float = 0.0


def integrate(rho_c):
    return np.concatenate([[0.0], np.cumsum(0.5 * (rho_c[1:] + rho_c[:-1]))])


# ---------------------------------------------------------------- real materials

# Gypsum board: measured values used by Abeysiriwardena and Mahendran (2022),
# doi 10.1016/j.tws.2022.109792, who validated them against full-scale wall tests.
GYPSUM_K = curve([(0, .26), (80, .26), (150, .12), (215, .12), (400, .15), (700, .20), (800, .18), (880, .164), (900, .16), (1400, .16)])
GYPSUM_CP = curve([(0, 1000), (23, 1000), (80, 1270), (100, 1510), (113, 2280), (152, 13500), (165, 10000), (173, 10800),
                   (195, 2000), (215, 1210), (250, 1000), (1400, 1000)])
GYPSUM_RHO = curve([(0, 812.5), (120, 810), (155, 725), (177, 687), (213, 683), (655, 676), (752, 663), (885, 658), (935, 648), (1200, 638), (1400, 638)]) / 812.5


def gypsum(density):
    return Material(f"gypsum board {density:.0f}", GYPSUM_K, integrate(density * GYPSUM_RHO * GYPSUM_CP), density=density)


# Softwood: EN 1995-1-2 Annex B (conductivity, specific heat, density ratio at 12% moisture).
def wood(dry_density=450.0):
    k = curve([(0, .12), (20, .12), (200, .15), (350, .07), (500, .09), (800, .35), (1200, 1.5), (1400, 1.5)])
    cp = curve([(0, 1530), (20, 1530), (98, 1770), (99, 13600), (120, 13500), (121, 2120), (200, 2000), (250, 1620), (300, 710), (350, 850),
                (400, 1000), (600, 1400), (800, 1650), (1400, 1650)])
    ratio = curve([(0, 1.12), (99, 1.12), (120, 1.0), (200, 1.0), (250, .93), (300, .76), (350, .52), (400, .38), (600, .28), (800, .26), (1400, .26)])
    return Material("wood", k, integrate(dry_density * ratio * cp), density=dry_density * 1.12)


def batt(name, density, r_value, melts=None, depth=0.0889):
    """r_value is the US label (h ft2 F / Btu) for a batt that fills a 2x4 wall."""
    k = k_fibre(depth / (r_value * 0.17611))
    if melts:                                   # melted glass leaves an open gap: almost no shielding
        k = np.where(GRID > melts, k * 5, k)
    return Material(name, k, integrate(np.full_like(GRID, density * 840.0)), density=density)


def open_gap(thickness):
    """Conductivity that carries the same heat as radiation and still air across an empty gap."""
    return k_air(GRID) + 4 * 0.8 * SIGMA * (GRID + 273.15) ** 3 * thickness


def hydrate(name, thickness, bulk_density, reaction_heat, water, lo, hi, cp=1100.0, k=0.45, k_after=0.15, residue_stays=False):
    """
    A dry powder in a packet that absorbs reaction_heat (J/kg) while it releases
    `water` (kg per kg) evenly between lo and hi. reaction_heat already includes
    turning that water into steam. Unless residue_stays, the spent powder is assumed
    to fall out and leave a gap, which is the pessimistic choice.
    """
    share = np.clip((GRID - lo) / (hi - lo), 0, 1)
    rho_c = bulk_density * cp * (1 - 0.5 * share * water)
    cond = k + (k_after - k) * share
    if not residue_stays:
        cond = np.where(share >= 1, np.maximum(open_gap(thickness), k_after), cond)
    return Material(name, cond, integrate(rho_c) + bulk_density * reaction_heat * share,
                    bound_water=bulk_density * water, release=share, density=bulk_density)


def hydrogel(thickness, water_share=0.97):
    """Water held by a superabsorbent polymer. Once dry, all that is left is a gap."""
    density = 1000.0
    return Material("hydrogel", np.full_like(GRID, 0.6), integrate(np.full_like(GRID, max(density * (1 - water_share) * 1500, 2e4))),
                    free_water=density * water_share, k_dry=open_gap(thickness), density=density)


# Heats of reaction from standard enthalpies of formation (NBS tables), kJ/mol, water leaving as steam.
H2O_GAS = -241.818


def reaction_heat(hydrated, dehydrated, n_water, molar_mass):
    """J per kg of the starting solid, and kg of water per kg."""
    return (dehydrated + n_water * H2O_GAS - hydrated) / molar_mass * 1e6, n_water * 18.015 / molar_mass


HEATS = {
    # MgSO4.7H2O -> MgSO4.H2O + 6 H2O
    "epsom": reaction_heat(-3388.71, -1602.1, 6, 246.47),
    # KAl(SO4)2.12H2O -> KAl(SO4)2 + 12 H2O
    "alum": reaction_heat(-6061.8, -2470.2, 12, 474.39),
    # 2 Al(OH)3 -> Al2O3 + 3 H2O
    "ATH": reaction_heat(2 * -1293.1, -1675.7, 3, 156.01),
    # CaSO4.2H2O -> CaSO4 + 2 H2O (used only to check the measured gypsum curve)
    "gypsum": reaction_heat(-2022.63, -1434.11, 2, 172.17),
}


def absorber(name, thickness, **options):
    if name == "hydrogel":
        return hydrogel(thickness, **options)
    if name == "epsom":
        return hydrate("Epsom salt", thickness, 1000, *HEATS["epsom"], 50, 200, **options)
    if name == "alum":
        return hydrate("potassium alum", thickness, 1000, *HEATS["alum"], 93, 230, **options)
    if name == "ATH":
        return hydrate("aluminium hydroxide", thickness, 1100, *HEATS["ATH"], 200, 300, **{"k": 0.30, "k_after": 0.12, **options})
    raise ValueError(name)


# ----------------------------------------------------------------------- fires

def iso834(minutes):
    """Standard fire curve, close to ASTM E119. Time zero is roughly flashover."""
    return 20 + 345 * np.log10(8 * np.asarray(minutes, float) + 1)


def hydrocarbon(minutes):
    """EN 1991-1-2 hydrocarbon curve: far more severe, used as a worst case."""
    m = np.asarray(minutes, float)
    return 20 + 1080 * (1 - 0.325 * np.exp(-0.167 * m) - 0.675 * np.exp(-2.5 * m))


def fall_off_minutes(thickness_mm, type_x):
    """
    How long a drywall sheet on a wall is assumed to stay up in fire.
    Regular board: EN 1995-1-2, 2.8 h - 14. Fire-rated board: 4.5 h - 24
    (Just, Schmid and Ostman's database of full-scale tests).
    """
    return 4.5 * thickness_mm - 24 if type_x else 2.8 * thickness_mm - 14


# --------------------------------------------------------------------- solver

@njit(cache=True)
def _temperature(row, water, energy):
    """Find T from stored energy: solid heat plus C_WATER * water * T."""
    lo, hi = 0, row.shape[0] - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if row[m] + C_WATER * water * m <= energy:
            lo = m
        else:
            hi = m
    a = row[lo] + C_WATER * water * lo
    b = row[hi] + C_WATER * water * hi
    return lo + (energy - a) / (b - a)


@njit(cache=True)
def _look(row, T):
    i = min(max(int(T), 0), row.shape[0] - 2)
    return row[i] + (T - i) * (row[i + 1] - row[i])


@njit(cache=True)
def _run(mat, dx, gap_after, layer, K, KD, H, REL, bound, has_dry, w, fire_T, fire_dt, falls, t_end, keep, hc_fire, e_fire, hc_room, e_room, every, stop_at):
    n = mat.shape[0]
    T = np.full(n, 20.0)
    E = np.empty(n)
    peak = np.zeros(n)
    for i in range(n):
        E[i] = _look(H[mat[i]], 20.0) + C_WATER * w[i] * 20.0
    k, G, Q = np.empty(n), np.zeros(n + 1), np.zeros(n + 1)
    rows = int(t_end / every) + 2
    out_T, out_t, out_s = np.full((rows, n), np.nan), np.full(rows, np.nan), np.full((rows, 2), np.nan)
    first, t, saved, ts_hot, ts_cold, bared = 0, 0.0, 0, 20.0, 20.0, 0.0
    e_in = e_out = e_steam = e_dropped = 0.0
    start = 0.0
    for i in range(n):
        start += E[i] * dx[i]
    while t < t_end:
        front = layer[first]
        if front < layer[n - 1] and t - bared >= falls[front]:   # the last sheet never drops
            while layer[first] == front:
                e_dropped += E[first] * dx[first]
                first += 1
            bared, ts_hot = t, T[first]
        for i in range(first, n):
            table = KD[mat[i]] if (has_dry[mat[i]] and w[i] <= 0) else K[mat[i]]
            k[i] = _look(table, T[i])
        # fire side: radiation and convection in series with half a cell
        j = min(int(t / fire_dt), fire_T.shape[0] - 2)
        Tg = fire_T[j] + (t / fire_dt - j) * (fire_T[j + 1] - fire_T[j])
        half = 2 * k[first] / dx[first]
        for _ in range(4):
            a, b = Tg + 273.15, ts_hot + 273.15
            h = hc_fire + e_fire * SIGMA * (a * a + b * b) * (a + b)
            ts_hot = (h * Tg + half * T[first]) / (h + half)
        G[first] = h * half / (h + half)
        Q[first] = G[first] * (Tg - T[first])
        for i in range(first, n - 1):
            r = dx[i] / (2 * k[i]) + dx[i + 1] / (2 * k[i + 1])
            if gap_after[i] > 0:           # open cavity: radiation between faces plus weak convection
                a, b = T[i] + 273.15, T[i + 1] + 273.15
                r += 1 / (SIGMA * (a * a + b * b) * (a + b) / (2 / 0.9 - 1) + 2.0)
            G[i + 1] = 1 / r
            Q[i + 1] = (T[i] - T[i + 1]) / r
        half = 2 * k[n - 1] / dx[n - 1]
        for _ in range(3):
            a, b = 293.15, ts_cold + 273.15
            h = hc_room + e_room * SIGMA * (a * a + b * b) * (a + b)
            ts_cold = (h * 20.0 + half * T[n - 1]) / (h + half)
        G[n] = h * half / (h + half)
        Q[n] = G[n] * (T[n - 1] - 20.0)
        if t >= saved * every:
            out_T[saved, first:] = T[first:]
            out_t[saved], out_s[saved, 0], out_s[saved, 1] = t, ts_hot, ts_cold
            saved += 1
            if ts_cold > stop_at:
                break
        dt = 5.0
        for i in range(first, n):          # stability: no cell may overshoot its neighbours
            m = min(max(int(T[i]), 0), H.shape[1] - 2)
            c = H[mat[i], m + 1] - H[mat[i], m] + C_WATER * w[i]
            c = min(c, H[mat[i], min(m + 2, H.shape[1] - 1)] - H[mat[i], min(m + 1, H.shape[1] - 2)] + C_WATER * w[i])
            dt = min(dt, 0.45 * c * dx[i] / (G[i] + G[i + 1]))
        for i in range(first, n):
            E[i] += dt / dx[i] * (Q[i] - Q[i + 1])
        e_in += dt * Q[first]
        e_out += dt * Q[n]
        for i in range(first, n):
            m = mat[i]
            T[i] = _temperature(H[m], w[i], E[i])
            steam = 0.0
            if w[i] > 0 and T[i] > 100.0:  # boil just enough water to come back to 100 C
                extra = E[i] - (_look(H[m], 100.0) + C_WATER * w[i] * 100.0)
                boil = min(w[i], extra / H_VAP)
                w[i] -= boil
                E[i] -= boil * (H_VAP + C_WATER * 100.0)
                e_steam += boil * dx[i] * (H_VAP + C_WATER * 100.0)
                if w[i] < 1e-9:
                    w[i] = 0.0
                T[i] = _temperature(H[m], w[i], E[i])
                steam += boil * dx[i]
            if bound[m] > 0 and T[i] > peak[i]:
                steam += bound[m] * (_look(REL[m], T[i]) - _look(REL[m], peak[i])) * dx[i]
                peak[i] = T[i]
            if steam > 0:
                left = steam * keep        # share pushed deeper, where it condenses
                for c in range(i + 1, n):
                    if left <= 0:
                        break
                    if T[c] < 99.5:
                        cap = _look(H[mat[c]], 100.0) + C_WATER * w[c] * 100.0 - E[c]
                        take = min(left, max(cap, 0.0) * dx[c] / H_VAP)
                        E[c] += take * (H_VAP + C_WATER * 100.0) / dx[c]
                        w[c] += take / dx[c]
                        T[c] = _temperature(H[mat[c]], w[c], E[c])
                        e_steam -= take * (H_VAP + C_WATER * 100.0)
                        left -= take
        t += dt
    end = 0.0
    for i in range(first, n):
        end += E[i] * dx[i]
    return out_t[:saved], out_T[:saved], out_s[:saved], np.array([start, end, e_in, e_out, e_steam, e_dropped]), w


@dataclass
class Layer:
    material: Material
    thickness: float
    cell: float = 0.001
    falls_min: float = np.inf     # minutes it stays up once fire reaches it


GAP = "gap"                       # an empty stud cavity between two layers


def simulate(layers, minutes=90, fire=iso834, steam_kept=0.0, every=5.0, refine=1.0, hc_fire=25.0, e_fire=1.0, hc_room=10.0, e_room=0.8, stop_at=1e9):
    """
    Heat a wall from the left. `layers` runs from fire side to room side and may
    contain GAP. steam_kept is the share of steam that travels deeper into the wall
    and condenses there (0 = all of it escapes, 1 = all of it is pushed inward).
    Boundary values follow the source of the gypsum data (25 and 10 W/m2K,
    emissivity 1.0 and 0.8).
    """
    mats, mat, dx, gap, lay, water, falls, bounds = [], [], [], [], [], [], [], [0]
    for item in layers:
        if item is GAP or item == GAP:
            gap[-1] = 1
            continue
        cells = max(3, int(round(item.thickness / item.cell * refine)))
        mats.append(item.material)
        mat += [len(mats) - 1] * cells
        dx += [item.thickness / cells] * cells
        gap += [0] * cells
        lay += [len(mats) - 1] * cells
        water += [item.material.free_water] * cells
        falls.append(item.falls_min * 60)
        bounds.append(len(mat))
    stack = lambda f: np.array([f(m) for m in mats])
    fire_T = fire(np.arange(0, minutes * 60 + 2) / 60.0)
    t, T, s, energy, w = _run(np.array(mat), np.array(dx), np.array(gap), np.array(lay), stack(lambda m: m.k),
                              stack(lambda m: m.k_dry if m.k_dry is not None else m.k), stack(lambda m: m.heat), stack(lambda m: m.release),
                              np.array([m.bound_water for m in mats]), np.array([m.k_dry is not None for m in mats]), np.array(water, float),
                              fire_T, 1.0, np.array(falls), minutes * 60.0, steam_kept, hc_fire, e_fire, hc_room, e_room, every, stop_at)
    x = np.cumsum(dx) - np.array(dx) / 2
    return {"min": t / 60, "T": T, "x": x, "hot_face": s[:, 0], "cold_face": s[:, 1], "energy_error": abs(energy[0] + energy[2] - energy[1] - energy[3:].sum()) / energy[2], "bounds": bounds, "water": w}


def first_time(minutes, values, limit):
    """Interpolated time when `values` first reaches `limit`, or inf."""
    v = np.nan_to_num(values, nan=1e9)
    i = int(np.argmax(v >= limit))
    if v[i] < limit:
        return float("inf")
    if i == 0 or v[i] >= 1e8:
        return float(minutes[i])
    return float(minutes[i - 1] + (limit - v[i - 1]) / (v[i] - v[i - 1]) * (minutes[i] - minutes[i - 1]))


# ----------------------------------------------------------------- house parts

INCH = 0.0254
REGULAR, TYPE_X = gypsum(640), gypsum(700)   # about 1.7 lb/ft2 at 1/2 in, 2.3 lb/ft2 at 5/8 in
FIBREGLASS = batt("fibreglass R-13", 12, 13, melts=700)
MINERAL_WOOL = batt("mineral wool R-15", 45, 15)
WOOD = wood()


def drywall(inches=0.5, type_x=False):
    mm = inches * 25.4
    return Layer(TYPE_X if type_x else REGULAR, mm / 1000, falls_min=fall_off_minutes(mm, type_x))


def wall_minutes(layers, minutes=120, fire=iso834, **options):
    """
    Minutes until the far face is 139 C hotter than it started. Steam can escape or be
    driven deeper into the wall. Both extremes are run and the shorter time is kept.
    """
    wet = any(l != GAP and (l.material.free_water or l.material.bound_water) for l in layers)
    times = []
    for kept in ((0.0, 1.0) if wet else (0.0,)):
        r = simulate(layers, minutes, fire, steam_kept=kept, stop_at=LIMIT + 5, **options)
        times.append(first_time(r["min"], r["cold_face"], LIMIT))
    return min(times)


LIMIT = T_ROOM + 139.0      # ASTM E119: average rise of 250 F (139 C) on the far face
CHAR = 300.0                # wood starts to char

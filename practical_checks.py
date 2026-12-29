"""
Would water packets hurt the house? And do they hold long enough for a fire crew?

Simple sums with every input named. Film and wood values are typical data-sheet and
handbook figures, not measurements from this project.

Run:  python practical_checks.py
"""

import json

GEL_MM = 6.0                     # one packet, one on each side of the wall
WALL_HEIGHT = 2.44               # m, 8 ft
GEL_L_M2 = GEL_MM                # litres per m2 of packet, close enough to 1 kg per litre

# Water vapour passing through pouch films in a room, g per m2 per day (typical data sheets)
FILMS = {"polyethylene, 0.1 mm": 1.0, "metallised polyester": 0.3, "aluminium foil laminate": 0.02}

# A 2x4 stud: 38 x 89 mm, about 450 kg of dry wood per m3
STUD_DRY_KG_PER_M = 0.038 * 0.089 * 450
MOISTURE_NOW, MOISTURE_LIMIT = 0.10, 0.19    # building practice keeps framing below 19%


def years_to_lose(share, g_m2_day):
    """Both faces of a packet lose vapour."""
    return share * GEL_L_M2 * 1000 / (2 * g_m2_day) / 365.25


def biggest_cell_ml(length_m=0.3):
    """
    Most water one burst cell may hold if all of it soaked into the nearest 0.3 m of stud.
    Gel actually holds on to its water, so this is a worst case.
    """
    return (MOISTURE_LIMIT - MOISTURE_NOW) * STUD_DRY_KG_PER_M * length_m * 1000


def failed_share_limit():
    """Share of cells that may leak over the wall's life if every drop runs down to the bottom plate."""
    water_per_m = 2 * GEL_L_M2 * WALL_HEIGHT
    return (MOISTURE_LIMIT - MOISTURE_NOW) * STUD_DRY_KG_PER_M / water_per_m


def fire_crew():
    """Minutes of full fire a wall must survive. NFPA 1710 goals; flashover times from UL FSRI's furnished-room burns."""
    flashover = [3 + 40 / 60, 4.75, 3 + 20 / 60, 4 + 50 / 60]
    after_call = (64 + 80 + 240 + 120) / 60      # call handling, turnout, travel, start of attack
    mean = sum(flashover) / len(flashover)
    return {"flashover_min": mean, "crew_working_after_call_min": after_call,
            "full_fire_if_called_at_2_min": 2 + after_call - mean, "full_fire_if_called_at_15_min": 15 + after_call - mean}


def run():
    side = (biggest_cell_ml() / 1000 / (GEL_MM / 1000) / 1000) ** 0.5
    return {
        "years_to_lose_30_percent": {k: years_to_lose(0.3, v) for k, v in FILMS.items()},
        "biggest_cell_ml": biggest_cell_ml(),
        "biggest_cell_side_mm": side * 1000,
        "share_of_cells_that_may_leak": failed_share_limit(),
        "wall_water_L_per_m2": 2 * GEL_L_M2,
        "bedroom_wall_10m2_water_L": 20 * GEL_L_M2,
        "seconds_of_a_150_gpm_hose": 20 * GEL_L_M2 / (150 * 3.785 / 60),
        "steam_m3_from_10m2_wall": 20 * GEL_L_M2 * 1.673,
        "freezing_expansion": 0.09,
        "fire_crew": fire_crew(),
    }


if __name__ == "__main__":
    r = run()
    with open("results/practical_checks.json", "w") as fh:
        json.dump(r, fh, indent=2)
    print(json.dumps(r, indent=2))

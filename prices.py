"""
Do real prices change the answer? Shop and factory prices looked up on 30 December 2026.

Run:  python prices.py
"""

import json
from pathlib import Path

from design_search import FT2, POLYMER_SHARE, packet_kg_ft2

SHEET = 32.0                                      # square feet in a 4x8 sheet
HALF_INCH = (12.98, 14.58)                        # Lowe's, cheapest and dearest plain 1/2 in sheet seen
TYPE_X = 15.58                                    # Lowe's, Gold Bond 5/8 in Type X
POLYMER = (0.99, 2.99)                            # sodium polyacrylate, $ per kg: 10 tonnes or more, down to 1 tonne
FOIL = (0.15, 2.10)                               # PET/aluminium/PE film, $ per m2, cheapest factory to dearest shop
READY_MADE = 285.17 / 300 / (15.75 * 11.125 / 144)  # Glacier Pac gel ice blanket, case of 300, $ per ft2


def per_ft2(half, type_x=TYPE_X):
    """Extra $ per ft2 of wall, both faces, over plain 1/2 in drywall."""
    a, x = half / SHEET, type_x / SHEET
    return {"type_x": 2 * (x - a), "second_sheet": 2 * a, "two_layers_type_x": 2 * (2 * x - a), "strip_one_face": 1.5 / 16 * a}


def packet(mm, polymer, foil):
    """Raw materials for one ft2 of water-gel packet: polymer, plus film on both sides and 10% for seams."""
    return packet_kg_ft2("hydrogel", mm / 1000) * POLYMER_SHARE * polymer + 2 * 1.1 * foil * FT2


def break_even(half):
    """The most a finished packet can cost, per ft2, before plain drywall is the better buy."""
    p = per_ft2(half)
    return {"12 mm packet vs a second sheet of 1/2 in": p["second_sheet"] / 2 - p["strip_one_face"],
            "6 mm packet behind Type X vs two layers of Type X": (p["two_layers_type_x"] - p["type_x"]) / 2 - p["strip_one_face"]}


def report():
    return {"extra cost per ft2": {f"1/2 in sheet at ${h}": per_ft2(h) for h in HALF_INCH},
            "raw materials per ft2 of packet": {f"{mm} mm": [packet(mm, POLYMER[i], FOIL[i]) for i in (0, 1)] for mm in (6, 12)},
            "most a finished packet may cost per ft2": {f"1/2 in sheet at ${h}": break_even(h) for h in HALF_INCH},
            "ready-made gel sheet per ft2": READY_MADE}


if __name__ == "__main__":
    out = report()
    Path("results/prices.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))

"""
Which wall upgrade buys the most time per dollar?

Every design is an ordinary 2x4 wall that must work with fire on either side, so all of
them are symmetric. The packet designs use a pocket: a 1/2 in strip of drywall runs
along each stud, the wall's drywall is screwed on over it, and thin packets hang in the
1/2 in space this leaves between studs. The screws go through the strips, so they never
pierce a packet, and the strips give the studs a second layer of protection.

A wall is only as good as its weakest path, so its time is the shorter of
  1. heat through the cavity: far face 139 C hotter (simulated, fire_wall.py)
  2. the studs: minutes the building code assigns to the drywall on them, plus 20 for
     wood studs, plus 15 when mineral wool fills the cavity (IBC section 722.6)

Costs are materials only, in dollars per square foot of wall, both faces added up.

Run:  python design_search.py     (about 5 minutes)
"""

import json
from concurrent.futures import ProcessPoolExecutor

from fire_wall import (FIBREGLASS, GAP, GRID, INCH, MINERAL_WOOL, REGULAR, Layer, Material, absorber, drywall, first_time, hydrocarbon,
                       integrate, simulate, wall_minutes)

FT2 = 0.09290304

# Sourced prices (see README): drywall sheet mid-points, R-13 and mineral wool mid-points, ATH in North America.
PRICE = {"board 1/2": 0.44, "board 5/8 X": 0.47, "fibreglass": 0.65, "mineral wool": 1.75, "ATH per kg": 0.66}
# Assumed prices. These have no source and are varied in price_check().
ASSUMED = {"superabsorbent polymer per kg": 2.50, "alum per kg": 0.40, "epsom per kg": 0.30, "pouch film per ft2 of packet": 0.10}
POLYMER_SHARE = 0.03
STRIP = 1.5 / 16 * PRICE["board 1/2"]           # a 1.5 in strip every 16 in, one face
BOARD_CODE = {("1/2", False): 15, ("5/8 X", False): 40, ("1/2", True): 40, ("5/8 X", True): 55, ("2 x 1/2", False): 40}
INSULATION = {"none": None, "fibreglass": FIBREGLASS, "mineral wool": MINERAL_WOOL}


def packet_kg_ft2(name, t):
    return absorber(name, t).density * t * FT2


def packet_cost(name, t, price=ASSUMED):
    kg = packet_kg_ft2(name, t)
    per_kg = {"hydrogel": POLYMER_SHARE * price["superabsorbent polymer per kg"], "alum": price["alum per kg"],
              "epsom": price["epsom per kg"], "ATH": PRICE["ATH per kg"]}[name]
    return kg * per_kg + price["pouch film per ft2 of packet"]


def board(kind):
    if kind == "2 x 1/2":                        # Eurocode 5: outer sheet plus half of the inner one
        return Layer(REGULAR, 2 * 0.5 * INCH, falls_min=2.8 * 19.05 - 14)
    return drywall(0.625, True) if kind == "5/8 X" else drywall()


def layers(d):
    b, middle = board(d["board"]), [GAP]
    batt = INSULATION[d["insulation"]]
    if batt:
        depth = 0.0889                            # with pockets the batt still fills the stud depth
        middle = [Layer(batt, depth, 0.004)]
    if d["packet"]:
        p = Layer(absorber(d["packet"], d["mm"] / 1000), d["mm"] / 1000)
        middle = [p] + middle + [p]
    return [b] + middle + [b]


def cost(d, price=ASSUMED):
    """Extra dollars per ft2 over a plain 1/2 in, empty interior wall."""
    one = {"1/2": 1, "2 x 1/2": 2}.get(d["board"], 0) * PRICE["board 1/2"] or PRICE["board 5/8 X"]
    extra = 2 * (one - PRICE["board 1/2"]) + (PRICE[d["insulation"]] if d["insulation"] != "none" else 0)
    if d["packet"]:
        extra += 2 * (STRIP + packet_cost(d["packet"], d["mm"] / 1000, price))
    return extra


def stud_minutes(d):
    return BOARD_CODE[(d["board"], bool(d["packet"]))] + 20 + (15 if d["insulation"] == "mineral wool" else 0)


def evaluate(d, **options):
    far, stud = wall_minutes(layers(d), 100, **options), stud_minutes(d)
    kg = 2 * packet_kg_ft2(d["packet"], d["mm"] / 1000) / FT2 if d["packet"] else 0.0
    return dict(d, far_face_min=min(far, 100.0), stud_min=stud, minutes=min(far, stud), cost=cost(d), packet_kg_m2=kg)


def designs():
    out = [dict(board=b, insulation=i, packet=None, mm=0) for b in ("1/2", "5/8 X", "2 x 1/2") for i in INSULATION]
    out += [dict(board=b, insulation=i, packet=p, mm=t) for b in ("1/2", "5/8 X") for i in INSULATION
            for p in ("hydrogel", "alum", "epsom", "ATH") for t in (3, 6, 9, 12)]
    return out


def front(rows):
    """Designs that nothing cheaper beats."""
    best, keep = -1.0, []
    for r in sorted(rows, key=lambda r: (r["cost"], -r["minutes"])):
        if r["minutes"] > best + 0.5:
            best = r["minutes"]
            keep.append(r)
    return keep


def price_check(rows):
    """Gel packets against a second sheet of drywall when the assumed prices are wrong."""
    gel = next(r for r in rows if r["packet"] == "hydrogel" and r["board"] == "1/2" and r["insulation"] == "none" and r["mm"] == 12)
    second = next(r for r in rows if r["board"] == "2 x 1/2" and r["insulation"] == "none")
    out = {"second_sheet": second["cost"], "gel_12mm": gel["cost"]}
    for factor in (2, 3, 4):
        out[f"gel_12mm, assumed prices x{factor}"] = cost(gel, {k: v * factor for k, v in ASSUMED.items()})
    return out


def single_sheet(thickness=0.0127):
    """The project's first idea, a ceramic layer, against drywall of the same thickness."""
    import numpy as np
    out = {}
    ceramic = Material("dense ceramic", np.full_like(GRID, 1.5), integrate(np.full_like(GRID, 2500 * 850.0)), density=2500)
    for name, m in (("dense ceramic", ceramic), ("gypsum board", REGULAR)):
        out[name] = {"minutes": wall_minutes([Layer(m, thickness)]), "kg_m2": m.density * thickness}
    return out


def stress(d):
    """The same design when things go worse than planned."""
    import fire_wall as fw
    out = {"as designed": evaluate(d)["far_face_min"], "hydrocarbon fire": wall_minutes(layers(d), 100, hydrocarbon)}
    if d["packet"] == "hydrogel":
        for lost in (0.3, 1.0):
            m = absorber("hydrogel", d["mm"] / 1000)
            m.free_water *= 1 - lost
            p = Layer(m, d["mm"] / 1000)
            out[f"gel has lost {lost:.0%} of its water"] = wall_minutes([board(d["board"]), p, GAP, p, board(d["board"])], 100)
    for label, factor in (("drywall conducts 20% more", 1.2), ("drywall conducts 20% less", 0.8)):
        keep = fw.REGULAR.k, fw.TYPE_X.k
        fw.REGULAR.k, fw.TYPE_X.k = keep[0] * factor, keep[1] * factor
        out[label] = wall_minutes(layers(d), 100)
        fw.REGULAR.k, fw.TYPE_X.k = keep
    return out


PLAIN = dict(board="1/2", insulation="none", packet=None, mm=0)
TYPE_X_WALL = dict(board="5/8 X", insulation="none", packet=None, mm=0)
SECOND_SHEET = dict(board="2 x 1/2", insulation="none", packet=None, mm=0)
GEL_WALL = dict(board="1/2", insulation="none", packet="hydrogel", mm=12)
GEL_TYPE_X = dict(board="5/8 X", insulation="none", packet="hydrogel", mm=6)


def run():
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(evaluate, designs(), chunksize=2))
    out = {"designs": rows, "cheapest_first": front(rows), "price_check": price_check(rows), "single_sheet": single_sheet()}
    out["stress"] = {n: stress(d) for n, d in (("plain", PLAIN), ("type X", TYPE_X_WALL), ("gel pockets", GEL_WALL), ("type X and gel pockets", GEL_TYPE_X))}
    return out


if __name__ == "__main__":
    r = run()
    with open("results/design_search.json", "w") as fh:
        json.dump(r, fh, indent=1)
    show = lambda q: f"{q['board']:>8} {q['insulation']:>13} {str(q['packet']):>9} {q['mm']:>3} mm  far {q['far_face_min']:5.1f}  studs {q['stud_min']:3d}  time {q['minutes']:5.1f} min  +${q['cost']:.2f}/ft2  {q['packet_kg_m2']:.0f} kg/m2"
    print("Nothing cheaper beats these:")
    for q in r["cheapest_first"]:
        print(show(q))
    print("\nNo insulation:")
    for q in r["designs"]:
        if q["insulation"] == "none":
            print(show(q))
    print(json.dumps({k: r[k] for k in ("price_check", "single_sheet", "stress")}, indent=1))

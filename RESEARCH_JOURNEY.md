# How this project got here

Each step below changed because something in the step before it turned out to be wrong or not useful. The old code still runs, so any of it can be checked.

## 1. Wax in a ceramic slab (`heat_conduction_simulation.py`)

**Idea.** Wax melts near 50 °C and soaks up heat while it does. Mix it into a ceramic tile and the tile should slow a fire.

**Result.** The model said wax slowed the heat by 284%.

**What was wrong.** It treated the whole slab as if it stored heat like wax but weighed as much as ceramic. No real mixture does that.

**A small correction.** The control case also came out 2% late (26.20 s against an exact 25.68 s). An earlier version of the README partly blamed the way the insulated edge was handled. The cause is just that the script reads the temperature 0.1 mm past the true middle. The exact solution at that spot is 26.20 s too.

## 2. A real mixture (`composite_model.py`)

Only part of the volume became wax, each material kept its own density, and melting was tracked as energy. The gain fell from 284% to **about 40%** at 20% wax. Most of that came from wax being a poor conductor, not from melting.

## 3. Asking what a fire test asks (`filler_comparison.py`)

Fire tests watch the cold side, not the middle. On that measure 20% wax gained 36%, and aluminium hydroxide, a mineral that releases water and does not burn, gained 37%. The useful lesson was that a heat absorber works best when it reacts just **below** the temperature you are trying to stay under.

## 4. Dropping self-healing

The original plan had wax and hydrogels that would recrystallise and fill cracks as they formed. I dropped it for three reasons.

- Wax melts at 50 °C and burns a few hundred degrees later. In a fire it runs out of a crack or feeds it.
- A salt that has lost its water can only recrystallise if the water comes back. In a fire the water leaves as steam.
- Filling cracks over years of normal life is a different problem from surviving 30 minutes of fire, and nothing in this project tests it.

## 5. Dropping the ceramic

Dense ceramic conducts heat well. A 12.7 mm sheet reaches the fire-test limit on its cold side in **4.3 minutes**. Ordinary drywall of the same thickness takes **14.6**, at a quarter of the weight, because gypsum is about one-fifth water by weight and has to be dried out first. The best fire-resistant "ceramic" for a house was already in the wall.

## 6. A real wall instead of a slab (`fire_wall.py`)

Once the target became a house, the model needed real layers, properties that change with heat, a fire that radiates, drywall that falls off and steam that moves. The left + right − 2 × middle rule had to go too. It is right for a uniform slab and wrong when conductivity changes, so the model now balances the heat crossing each boundary. `verify_math.py` shows both.

## 7. Packets, and where to put them

- **Fire can start on either side.** A packet on one side only is good half the time, so every design is symmetric.
- **One packet in the middle of the wall was worse than two thin ones behind the drywall.** With the same total gel, 6 mm in the middle gave 36 minutes and 3 mm on each side gave 40.
- **Screws would puncture packets laid across the studs.** That led to the drywall strips and the pocket.
- **The studs became the limit.** Early runs credited thick packets with very long times. Real studs burn through, so a wall now gets the shorter of the cavity time and the code's stud time.

## 8. Choosing what goes in the packets

| Material | Heat absorbed, kJ/kg | Releases water at | Main problem |
|---|---:|---|---|
| Wax | about 200 | never | it burns |
| Gypsum (drywall itself) | 609 | 100 to 200 °C | already in the wall |
| Aluminium hydroxide | 1,186 | 200 to 300 °C | costs more than extra drywall |
| Epsom salt | 1,362 | 50 to 200 °C | starts to melt near 50 °C, corrodes steel if it leaks |
| Alum | 1,454 | 93 to 230 °C | acidic if it leaks |
| **Water gel** | **about 2,590** | 100 °C | needs a pouch that never leaks |

Water won on heat and on price. Everything now depends on the pouch, which is why the leak limits in the README matter more than the last few minutes of fire time.

## 9. The result I did not expect

Swapping 1/2 in regular drywall for 5/8 in Type X buys 27 minutes for about six cents a square foot. No packet comes close to that per dollar. The honest conclusion is to do that first, and to think of packets as the step after it.

## 10. Real prices, and why I stopped

The polymer and foil cost about what I had guessed. A finished packet doesn't. The nearest product on sale works out at about $0.78 per ft², and it has to be under about $0.40 to beat a second sheet of drywall. Two layers of Type X also buy more minutes per dollar than the packets would at the price I had hoped for, and that wall has passed a real furnace test.

So the packets are a good experiment and a poor product. The useful finding is the plain one: use Type X.

## If someone wants to carry on

1. Get one quote for foil packets, filled and sealed, 8 cm cells, at 10,000 ft². Above $0.40 per ft² there is no reason to go further.
2. Weigh foil packets every week in a warm, dry box to see whether they lose water.
3. Ask a fire lab about a small-scale furnace test of one pocket, with and without packets. That is the test that could prove the idea wrong. It is not something to try at home.

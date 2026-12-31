# Fire packets for house walls

A computer model of an ordinary American 2x4 wall in a fire, used to answer one question: **what is the cheapest change to a wall that buys the people inside more time?**

This started as a science fair project about mixing wax into a ceramic slab. It has changed a lot since, and [RESEARCH_JOURNEY.md](RESEARCH_JOURNEY.md) says what changed and why. Everything here is simulation. Nothing has been built or burned.

**The answer, after checking real prices: buy better drywall.** 5/8 in Type X costs 6 to 16 cents more per square foot of wall and nearly doubles the time. The water-gel packets work in the model, but at today's prices ordinary drywall beats them.

## What I found

![Cost against minutes for every design](results/design_search.png)

| Wall, fire on either side | Minutes it holds | Extra material cost per ft² |
|---|---:|---:|
| Ordinary interior wall: 1/2 in drywall, empty inside | 29 | |
| **Swap in 5/8 in Type X drywall** | **56** | **$0.06** |
| Second sheet of 1/2 in drywall on each side | 60 | $0.88 |
| 1/2 in drywall with 12 mm water-gel packets | 59 | $0.45 |
| **Type X drywall with 6 mm water-gel packets** | **71** | **$0.43** |

1. **The cheapest step is not a new material.** Type X drywall is already sold in every hardware store, and it nearly doubles the time for about six cents a square foot.
2. **Water gel was the best filler, but probably isn't worth it.** Boiling water soaks up more heat per kilogram than any salt or mineral I tried. The $0.45 and $0.43 above use my guess for the packet price. [Real prices](#do-real-prices-change-the-answer) are less kind.
3. **More is not always better.** Past about 9 mm of gel behind Type X, the wood studs give out before the packets do, so extra gel buys nothing.
4. **Wax and ceramic are both out.** Wax is fuel. A dense ceramic sheet lets heat through in 4 minutes, where drywall of the same thickness takes 15 and weighs a quarter as much.

## The design

![Cross-section of the pocket wall](results/pocket_wall.png)

A strip of 1/2 in drywall runs along each stud, and the wall's drywall is screwed on over it. That leaves a 1/2 in pocket between the studs where thin packets hang. The screws go through the strips, so they never pierce a packet, and the strips give the studs a second layer of protection.

## Do real prices change the answer?

Yes. I looked them up on 30 December 2026. `prices.py` has the sums, and the links are under Sources.

| What | Real price | What I had assumed |
|---|---:|---:|
| 1/2 in drywall, 4x8 sheet | $12.98 to $14.58 | $14.08 |
| 5/8 in Type X, 4x8 sheet | $15.58 | $15.04 |
| Water-absorbing polymer | $1 to $3 per kg, by order size | $2.50 per kg |
| Foil film, both sides of a packet | $0.03 to $0.43 per ft² | $0.10 per ft² |
| **A finished packet** | **about $0.78 per ft²** | **$0.18 per ft²** |

My raw material guesses were fair. The mistake was forgetting that somebody has to fill and seal the packets. The closest thing I found on sale is a gel sheet made for shipping cold food, at $285 for 300. It is plastic and not foil, so a real fire packet would probably cost more.

**A finished packet has to cost less than about $0.40 per ft² to beat a second sheet of drywall.** Today's costs about twice that.

There is a harder problem. Two layers of 5/8 in Type X on each side is a [tested two-hour wall](https://www.nationalgypsum.com/design-resource-center/fire-sound-assemblies/u301-2x4-w16-2hr-noinsul). It adds an hour to a single layer for about $0.97 per ft², or 6 minutes for every 10 cents. My packets add 15 minutes for about $0.37 **at the price I had hoped for**, or 4 minutes for every 10 cents. So drywall wins even then, and it has been through a furnace.

**Could this be mass produced for American homes?** The packets, no, not for a good reason. Type X already is. Most inside walls in a house don't have to use it, and swapping it in is the part of this project that could help people now.

## Would the water damage the house?

This was my biggest worry, so I worked out what it takes for the answer to be no. `practical_checks.py` has the sums.

- **The pouch has to be foil laminate.** In plain plastic film the gel loses 30% of its water in about 2.5 years. In foil laminate it takes over 100.
- **The cells have to be small, about 8 cm across.** Then one burst cell cannot push the nearest stud past 19% moisture, even if the wood soaked up every drop.
- **Fewer than 1 cell in 200 may ever leak.** If more did, and all of it ran to the bottom plate, the wood there could get wet enough to worry about. This is the hardest requirement, and only a real product test could show it is met.
- **Interior walls only.** Gel freezes and expands, so a cold outside wall is the wrong place.
- **Steam needs a way out.** If it stays trapped, it heats the far side of the wall to about 97 °C by minute 30. That passes the fire test but would burn a hand.
- For scale, a bedroom wall would hold 120 litres. A fire hose puts that much out in 13 seconds.

If a wall must have no liquid in it at all, Epsom salt or alum packets come within 2 to 4 minutes of the gel, at a higher cost.

## Does it get people out, or firefighters in?

Partly, and it is worth being exact about which part. By the national standard, a city crew should be attacking the fire about 8 minutes after the call. If someone calls at minute 2, the wall faces roughly 6 minutes of full fire first. **An ordinary wall already survives that.** Fire usually gets past walls through open doors, so closing the door matters more than anything on this page.

Packets start to matter when help is late: a fire found at 15 minutes, a rural address, a garage, or a home that shares a wall with the neighbours.

## How do I know the math is right?

**The old formula, left + right − 2 × middle, is correct**, but only when the material never changes. Halving the grid spacing cuts its error by four, exactly as theory says. Drywall's conductivity halves as it heats, and the rule breaks there: in a test with a known answer of 549 °C, it gave 410 °C. The new model tracks the heat crossing each boundary instead, and gets 549 °C.

| Check | Known answer | This model |
|---|---:|---:|
| Melting front after 30 minutes (Neumann's exact solution) | 35.7 mm | 35.4 mm |
| Thick wall heated by gas (exact solution) | 217.5 °C | 215.9 °C |
| Heat drywall absorbs as it dries out (chemistry against the measured curve) | 609 kJ/kg | 620 kJ/kg |
| Energy in, minus energy out and stored | 0 | under 1 part in a trillion |

![Model against furnace data and code ratings](results/validation.png)

The checks that matter most are the ones against real furnace tests. For drywall between 12.5 and 18 mm thick, the model lands within 1 minute of the [Eurocode 5](https://www.phd.eng.br/wp-content/uploads/2015/12/en.1995.1.2.2004.pdf) formula for when a stud starts to char. For thin 9.5 mm board it is 3 minutes too hopeful. Whole walls come out 6 minutes under, 4 under and 9 over what the US building code assigns. **I did not adjust anything to get these to match.**

## What goes into the model

- **Fire:** the ISO 834 test curve, heating the wall by radiation and hot gas. Under the much harsher hydrocarbon curve the ordinary, Type X, 12 mm gel and Type X with gel walls hold 25, 49, 42 and 63 minutes. So the gel wall with plain 1/2 in drywall loses its lead over Type X in a very hot fire, and Type X with gel stays best.
- **Drywall:** conductivity, heat capacity and density at each temperature, as [measured and used by Abeysiriwardena and Mahendran](https://doi.org/10.1016/j.tws.2022.109792).
- **Drywall falling off:** 21.6 minutes for 1/2 in regular (Eurocode 5) and 47.5 for 5/8 in Type X, from [a database of full-scale tests](https://www.traguiden.se/globalassets/forskning/brand---rapporter/gypsum-plasterboards-used-as-fire-protection---analysis-of-a-database.pdf).
- **Studs:** the minutes the building code gives them. A wall's time is whichever fails first, the studs or the cavity.
- **Packets:** heat absorbed is worked out from standard chemistry tables. Once a packet is spent, I assume it leaves an empty gap.
- **Steam:** runs both ways, all escaping and all trapped, and keeps the worse one.

## What could prove this wrong

- **The factory prices are listings, not quotes.** The foil film ranges from $0.15 to $2.10 per square metre depending on the seller, and I don't know how thick the foil is. The alum and Epsom prices still have no source.
- **Labour and making the packets are not counted.** They could easily cost more than the materials.
- **The packets have to stay put** once the drywall in front falls. I have no test that shows they do.
- **Old gel is weaker.** With 30% of its water gone, the 1/2 in gel wall drops from 59 minutes to 52.
- **The model is one-dimensional.** It leaves out outlets, gaps, joints opening up and doors.
- **I trust it least with mineral wool**, where it predicts longer times than I believe. That is why the stud limit is there.

## Has this been done before?

The main idea has. A team at China University of Mining and Technology has put water-absorbing polymer into **steel**-framed walls and fire-tested them, starting with [Liu and colleagues in 2020](https://doi.org/10.1016/j.tws.2020.107355) (not read in full) and then [at full scale](https://doi.org/10.1016/j.tws.2024.112353) (not read in full). Heat transfer through wood-stud walls has been modelled since at least [WALL2D in 1998](https://doi.org/10.1002/%28sici%291099-1018%281998070%2922:4%3C133::aid-fam642%3E3.0.co;2-l) (not read in full).

What I have not found elsewhere is the pocket detail for **wood**-framed homes, the limits on cell size and leaks, and the side-by-side cost against simply buying better drywall. I did not find costs in the papers I could open, so I cannot say this is cheaper than their designs.

## How I worked on this

This grew out of my science fair project. I set the goal, which is buying time until firefighters arrive, and asked for packets inside a real house wall. My questions steered the rest, and three of them changed the project:

- **Is the heat formula right?** Not for drywall, so the model was rebuilt.
- **Would the water damage the house?** That set the limits on pouches, cell size and leaks.
- **What does it really cost?** At real prices, ordinary drywall beats my own packets.

Claude, an AI model, was my coding partner. It wrote the code, ran the tests and suggested several of the methods, including tracking the heat that crosses each boundary and comparing designs by minutes per dollar.

## Run it

```bash
pip install -r requirements.txt
python verify_math.py        # every formula check, about 10 seconds
python design_search.py      # all 105 designs, about 2 to 5 minutes
python prices.py             # real prices against drywall
python practical_checks.py   # leaks, steam, fire crew timing
python make_figures.py
pytest -q
```

| File | What it does |
|---|---|
| `fire_wall.py` | the wall model |
| `verify_math.py` | checks against exact solutions, Eurocode 5 and the building code |
| `design_search.py` | compares designs on minutes and cost |
| `prices.py` | real prices, and how cheap a packet would have to be |
| `practical_checks.py` | water loss, leaks, steam, response times |
| `heat_conduction_simulation.py`, `composite_model.py`, `filler_comparison.py` | the earlier models, kept for [the journey](RESEARCH_JOURNEY.md) |

## Sources

- Drywall data: [Abeysiriwardena and Mahendran 2022](https://doi.org/10.1016/j.tws.2022.109792). Wood data: EN 1995-1-2, Annex B.
- Code times: [table 721.6.2 as adopted by Massachusetts](https://regulations.justia.com/states/massachusetts/780-cmr/chapter-7/section-721/subsection-721-6), same values as IBC 722.6.2.
- Response goals: [NFPA 1710 summary, IAFF](https://www.iaff.org/wp-content/uploads/English_Version_-_NFPA_1710_standards_DFSR_Summary_2022_new.pdf) and [Fire Engineering](https://www.fireengineering.com/firefighting/from-arrival-to-action-the-impact-of-assembly-time/). Flashover times: [UL FSRI](https://fsri.org/research/new-comparison-natural-and-synthetic-home-furnishings).
- Prices: [drywall](https://www.homeserve.com/blog/cost-guide/drywall-installation), [aluminium hydroxide](https://www.imarcgroup.com/aluminum-hydroxide-pricing-report), [insulation](https://www.gordian.com/resources/insulation-cost-updates).
- Prices checked on 30 December 2026: [drywall at Lowe's](https://www.lowes.com/pl/drywall/4-ft-x-8-ft/4294864808-4294591018), [polymer](https://www.alibaba.com/product-introduction/Super-Absorbent-Polymer-Powder-Moisture-Retaining_1600608023847.html), foil film [at a factory](https://qiyaomaterial.en.made-in-china.com/product/xQTrgcLoJShy/China-Aluminum-Foil-Laminated-Pet-Film-Al-PE-Foil-PE.html) and [from a shop](https://www.zxcool.com/product/pet-al-pe-laminated-film/), [gel ice sheets](https://glacierpac.com/products/gel-ice-blankets-wdm-254).

This is a student project. It is not a fire rating and must not be used to design a real wall.

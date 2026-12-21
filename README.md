# 3D-printed frames for your existing lenses (PCTG): version 2, curved and slim

Five new frame styles, built around your lens shape **traced from your photo**. Every rim curves to follow the lens and wraps around the face.

| # | Style | Look | Face wrap | Frame volume |
|---|-------|------|-----------|--------------|
| 6 | Slim | 2.4 mm rims all round, straight bar bridge. Closest to your old pair | 6° | 3.2 cm³ |
| 7 | Wrap | Most wrap, slightly heavier top, double bridge | 10° | 3.6 cm³ |
| 8 | Browline | 4.4 mm brow, 2.1 mm lower rims | 6° | 4.6 cm³ |
| 9 | Keyhole | 2.6 mm rims, vintage keyhole bridge | 5° | 3.6 cm³ |
| 10 | Cat-eye | Upswept outer top corners | 7° | 4.1 cm³ |

The first set was 6.2 mm thick and flat, at 11.6–15.8 cm³. These rims are 3.7 mm deep and curved.

## Your pick: 6 Slim, engraved "Ernest"

The name is cut 0.6 mm deep into the **inner side of the left temple**, next to the hinge (`out/6_Slim/name_engraving.png`).

G-code for the **Elegoo Neptune 4 Max, 0.4 mm nozzle, 3D-Fuel Pro PCTG** (260 °C nozzle, 80 °C bed) is in `out/6_Slim/gcode/`:

| File | What it prints |
|---|---|
| `FitCheck2_splitrim_PCTG_1h09m.gcode` | One split test rim, 3 g. **Print this first** ([how to use it](#2-fit-check-before-printing-the-frame)) |
| `6_Slim_Ernest_PCTG_2h39m.gcode` | The whole pair: frame and both temples, 12.5 g |

**Split rims (since 20 Dec 2026).** The first test rim snapped when the lens went in. A solid rim has to stretch about 4 mm round its loop to get the lens past the 0.7 mm lip, and printed PCTG can't stretch that far. Each rim of the 6 Slim frame and the test rim now has a cut at the temple side, through a small clamp block under the hinge. You open the split, set the lens in, close it, and push a 1.75 mm filament pin through the block. The base curve is now 3.5, from the gauge test.

Supports, brim and layer height are already in these files. `python gen/make_gcode.py` slices them again; it needs PrusaSlicer 2.9 and a local printer-profile script that isn't in this repo.

Preview: `out/NEW_5_curved_options_preview.png`. Flat outlines: `out/preview_fronts_v2.png`.
The first set was built for a 52 × 30 mm lens, the wrong size, and isn't included here.

## Files

```
out/0_FitTest/   FitRing2_nominal_2notches.stl   split test rim, the size the frame uses (in the fit G-code)
                 FitRing1_tight_1notch.stl       tighter / looser groove, to narrow a bad fit down
                 FitRing3_loose_3notches.stl
                 FitTest2_basecurve_gauges.stl   5 flat gauges to check the lens curve (already done: 3.5)
out/N_Style/     N_Style_Frame_print.stl         frame, standing upright, with break-off ribs
                 N_Style_Temple_R.stl / _L.stl   arms, lying on their outer face
                 N_Style_assembled.step          assembled CAD without ribs (Fusion, FreeCAD...)
out/6_Slim/gcode/                                ready-to-print G-code (Neptune 4 Max, PCTG)
out/lens_trace_check.png                         your photo with the traced lens edge in red
docs/fit_check/                                  fit-check diagrams (made by gen/fit_diagrams.py)
gen/lens_outline.json                            the traced lens shape (mm)
gen/frames2.py                                   generator: all dimensions are in P = {...} at the top
```

The SolidCraft project files (`.sc`, 27–49 MB each) aren't in the repo. `gen/frames2.py` writes SolidCraft batch files into `build/`; set `SC_DIR` to the SolidCraft session folder before running it.

## 1. What was measured, and what is still a guess

| | Value | Source |
|---|---|---|
| Lens width × height | **49.8 × 34.4 mm** | Traced from the ruler photo, corrected for perspective. Possible error about ±0.5 mm |
| Lens shape | traced | Straight edge toward the nose, big rounded corner at the bottom outer edge (matches your old frame) |
| Bridge (gap between lenses) | **15 mm** | Estimated from the photo of the old frame (about 14–15) |
| Base curve (lens front curve) | **3.5** | Gauge test: between the 3- and 4-hole gauges |
| Temple length | 140 mm | Standard. Check for a marking like `50□15 140` inside the old arm |

## 2. Fit check before printing the frame

Print `out/6_Slim/gcode/FitCheck2_splitrim_PCTG_1h09m.gcode` first (1 h 09 min). It prints one test rim with the same groove, split and clamp block as the frame, using the frame's settings. It tells you whether your lenses will fit before you spend 2½ hours on the frame.

![What the fit check prints: a split test rim with a support grid and a clamp block](docs/fit_check/1_what_prints.svg)

![Snap out the grid, free the split, spread it and set the right lens in, close and pin it, check the fit](docs/fit_check/3_test_rim.svg)

![If the rim is just right, print the frame](docs/fit_check/4_result.svg)

The same steps in words. The test rim is shaped for the **right lens (OD)**; the left lens is its mirror image and won't sit properly.

1. Snap out the support grid and shave the stubs. Don't cut into the groove.
2. Free the split: run a craft knife along the gap until the two halves of the clamp block move apart.
3. Spread the split 3–4 mm. Hold the lens bulging side toward you, straight edge at the nose side, and seat its edge in the groove starting at the nose, working round to the split.
4. Squeeze the block shut and push a 13 mm piece of 1.75 mm filament through the hole (run a 1.8 mm drill through first if it's tight).
5. **Just right:** the lens sits in the groove all round, the block closes or nearly, and once pinned the lens doesn't rattle or turn. **Too tight:** the split stays open more than about 1 mm. **Too loose:** the block closes but the lens still rattles or turns. If it isn't just right, tell me which, and I'll rebuild.

<details><summary>Base-curve gauges (done: your lenses read about 3.5)</summary>

![Rest each gauge on the front of the lens and look for light underneath](docs/fit_check/2_curve_gauges.svg)

The gauges are 5 small flat plates, each with a curved edge. The number of holes in a plate is its base curve: 3, 4, 5, 6 or 7. The right gauge sits flush on the lens front with no light gap and doesn't rock. A gap in the middle means the gauge is too curved; rocking on the centre means it's too flat.
</details>

## 3. Printing (PCTG)

**Frame, printed upright.** It stands on a small flat strip under the rims. A curved front can't lie flat on the bed, and standing it up keeps every visible surface clean.
- **Brim: 5–8 mm.** The frame is tall and thin.
- **Lens openings:** a thin **support grid is built into the model** to hold up the top rims while printing. You don't need slicer supports there.
- **Supports** (already in the G-code): *snug* style, *build plate only*, for the hinges, bridge, nose pads and lower curve of the rims. Don't use tree supports: they can lean into the lens openings and stick to the groove.
- **Styles 7–10** still have the older solid rims (which snap when the lens goes in) and separate ribs. Rebuild a style with `gen/frames2.py` before printing it.
- **Split rims:** the cut has 45° faces, so the part above it prints without support. It may come out lightly stuck together; free it with a craft knife.
- 0.12–0.16 mm layers, 100 % infill, outer walls slow, cooling 40–60 %.
- Nozzle about 250 °C, bed about 75 °C, **dry filament** (65 °C, 4 h).

**Temples:** lie on their outer face, as exported. The hinge ears stick up. Use a 3–5 mm brim and no supports.

**After printing:**
1. Pull off the brim and supports, then snap out each lens grid with flush cutters or pliers.
2. Shave the stubs off the inner edge of the lens opening with a hobby knife. **Don't cut into the groove.**
3. The CAD edges are crisp, so break them lightly with 400-grit sandpaper.

## 4. Assembly

**Lenses.**
- Keep the **right lens (OD) on the wearer's right**, front side forward, at the same rotation as before.
- Your cylinder axes are 15° and 165°, so a rotated or swapped lens will blur your vision.
- The flat edge of each lens goes toward the nose.

To fit a lens:
1. Free the split in the clamp block below the hinge with a craft knife, then spread it 3–4 mm.
2. Set the lens in **from the front**. The nose pads sit behind the rim, so it can't go in from the back. Seat the edge in the groove starting at the nose side and work round to the split.
3. Squeeze the block shut and push a 19 mm piece of **1.75 mm filament** up through the hole. It runs from the bottom of the block to the top of the hinge block; drill it 1.8 mm first if it's tight.
4. Flatten both pin ends slightly with a soldering iron so the split can't open. To take a lens out, cut the pin.

**Hinges.** The frame has one knuckle and the temple has two ears either side of it. Each pin is an 11 mm piece of **1.75 mm filament**.
- Frame knuckle hole: 2.1 mm, so the pin turns freely. This hole prints vertical and round.
- Temple ear holes: 1.8 mm, so they grip the pin. These print sideways, so run a **1.8 mm drill** through them first.
- Push the pin through, then flatten both ends slightly with a soldering iron to lock it.
- The temple folds flat and has a built-in stop about 8° past open.

**Fitting.** PCTG softens around 80 °C. To adjust the ear bend or grip, warm a temple, bend it and hold it until it cools.

## Notes and limits

- **Split:** each rim is cut through at the temple side, level with the lens centre, with a roof-shaped (/\\) cut 0.5 mm high. A 1.8 mm hole runs down through the hinge block and the clamp block below it.
- **Rim:** 3.7 mm deep, shaped like a section of a sphere that follows the lens curve. The lens groove is a 115° V, 0.7 mm deep (5-step approximation), with lips at least 0.65 mm thick.
- **Checked in CAD for every style:** the temples clear the frame open, half folded and fully folded. The over-open stop works (clear at 5°, stopped before 10°). All STLs are closed and watertight.
- **Not impact-rated.** Fine for everyday wear, but don't use these for sports or as safety glasses.

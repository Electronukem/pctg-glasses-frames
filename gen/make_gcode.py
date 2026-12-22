"""G-code for the Slim frame (PCTG) on the Elegoo Neptune 4 Max.

Run:  python gen/make_gcode.py          -> frame only + fit check, in out/6_Slim/gcode/
      python gen/make_gcode.py slim     (frame and both temples; "frame", "fit" = one job each)

Printer, start/end G-code and the 3D-Fuel Pro PCTG profile (260 C nozzle, 80 C bed) come from the Stands
and SuperSorter projects. Changed here because the parts are small and thin: 0.12 mm layers, slow walls,
solid infill, no brim, a thin raft, and straight-up supports that start on the raft only.

The frame and the test rim print lying flat, face side down (2026-12-21). Standing upright, the
split test rim snapped twice straight across its layer lines; lying flat, every layer runs in the
plane of the rim, the direction the lens and the split load it.
"""
import importlib.util, math, re, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STANDS = Path(r"C:\Projects\Stands\cad\make_gcode.py")
spec = importlib.util.spec_from_file_location("stands_gcode", STANDS)
st = importlib.util.module_from_spec(spec); spec.loader.exec_module(st)
ss = st.ss

FILAMENT = {**st.FILAMENTS["pctg"],
            "first_layer_speed": "20", "slowdown_below_layer_time": "12", "min_print_speed": "12",
            "fan_below_layer_time": "30",
            # it strung at 260 C with a 1.2 mm retraction: a little cooler, a longer retraction with a
            # wipe, no z-hop (lifting pulls a thread), and a retraction at every layer change
            "temperature": "255", "first_layer_temperature": "260",
            "retract_length": "1.6", "retract_speed": "40", "deretract_speed": "30", "wipe": "1",
            "retract_before_wipe": "70%", "retract_lift": "0", "retract_before_travel": "1",
            "retract_layer_change": "1"}
PRINT = {**ss.PRINT,
         "layer_height": "0.12", "first_layer_height": "0.2",
         "perimeters": "4", "perimeter_generator": "arachne", "fill_density": "100%", "fill_pattern": "rectilinear",
         "top_solid_layers": "5", "bottom_solid_layers": "4",
         # slow and gentle: thin upright parts sway, and PCTG bonds better when it isn't rushed
         "external_perimeter_speed": "35", "perimeter_speed": "50", "small_perimeter_speed": "25",
         "infill_speed": "50", "solid_infill_speed": "50", "top_solid_infill_speed": "30", "gap_fill_speed": "25",
         "bridge_speed": "25", "travel_speed": "200",
         "default_acceleration": "1500", "perimeter_acceleration": "1000", "external_perimeter_acceleration": "800",
         "infill_acceleration": "1500", "solid_infill_acceleration": "1500", "top_solid_infill_acceleration": "800",
         "first_layer_acceleration": "500", "travel_acceleration": "2000", "bridge_acceleration": "800",
         "skirts": "0", "brim_type": "no_brim", "brim_width": "0", "avoid_crossing_perimeters": "1",
         # supports: vertical columns from the bed only, so none can grow into the lens openings or grooves
         "support_material": "1", "support_material_auto": "1", "support_material_buildplate_only": "1",
         "support_material_style": "snug", "support_material_threshold": "35", "support_material_contact_distance": "0.25",
         # a thin raft: the frame rests on it with an air gap instead of fusing to the bed and supports.
         # Without one, the first flat frame's hinge broke off while the supports were being pulled away.
         "raft_layers": "2", "raft_contact_distance": "0.2", "raft_expansion": "1.5", "raft_first_layer_density": "90%",
         "support_material_interface_layers": "2", "support_material_interface_spacing": "0.3",
         "support_material_xy_spacing": "0.4", "support_material_spacing": "2", "support_material_speed": "40",
         "support_material_interface_speed": "30", "raft_first_layer_expansion": "2"}

D6, D0 = ROOT / "out/6_Slim", ROOT / "out/0_FitTest"
# (stl, turn in degrees, x, y of the footprint's front-left corner, flip). flip: the STL is in wearer
# coordinates (X right, Y up, Z toward the face) and is turned 180 deg about X to lie face side down,
# front up. The temples are exported already lying on their outer face.
JOBS = {
    "slim": ("6_Slim_Ernest_PCTG", [(D6 / "6_Slim_Frame_print.stl", 90, 70, 160, True),
                                    (D6 / "6_Slim_Temple_L.stl", 0, 120, 170, False),
                                    (D6 / "6_Slim_Temple_R.stl", 0, 120, 230, False)]),
    "frame": ("6_Slim_FrameOnly_PCTG", [(D6 / "6_Slim_Frame_print.stl", 90, 70, 160, True)]),
    "fit": ("FitCheck4_50x35_PCTG", [(D0 / "FitRing2_nominal_2notches.stl", 90, 130, 180, True)]),
}


OVERRIDES = {}   # the split-rim fit check prints exactly like the frame, so the gap and groove come out the same


def place(src, turn, x, y, flip, dst):
    tris = st.read_stl(src)
    if flip:   # 180 deg about X: (x, y, z) -> (x, -y, -z), normals too
        tris = [[v if k % 3 == 0 else -v for k, v in enumerate(t[:12])] + [t[12]] for t in tris]
    c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
    tris = [[v for k in (0, 3, 6, 9) for v in (c * t[k] - s * t[k + 1], s * t[k] + c * t[k + 1], t[k + 2])] + [t[12]] for t in tris]
    raw = dst.with_suffix(".raw.stl")
    raw.write_bytes(b"\0" * 80 + struct.pack("<I", len(tris)) + b"".join(struct.pack("<12fH", *t) for t in tris))
    return st.place(raw, x, y, dst)


def main():
    out = D6 / "gcode"; work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    for key in sys.argv[1:] or ("frame", "fit"):   # "slim" = frame and both temples
        base, parts = JOBS[key]
        stls, boxes = [], []
        for i, (stl, turn, x, y, flip) in enumerate(parts):
            dst = work / f"{i}_{stl.name}"
            boxes.append(place(stl, turn, x, y, flip, dst)); stls.append(str(dst))
        st.check_layout(boxes)
        ini = work / f"{base}.ini"
        ini.write_text("\n".join(f"{k} = {v}" for k, v in {**ss.PRINTER, **PRINT, **FILAMENT, **OVERRIDES.get(key, {})}.items()) + "\n")
        tmp = work / f"{base}.gcode"
        r = subprocess.run([str(ss.SLICER), "--load", str(ini), "--merge", "--dont-arrange", "--export-gcode",
                            "--output", str(tmp), *stls], capture_output=True, text=True)
        if r.returncode or not tmp.exists():
            sys.exit(f"slicing {base} failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
        warn = [l for l in (r.stdout + r.stderr).splitlines() if re.search("warn|error|empty|stab|manifold", l, re.I)]
        text = tmp.read_text(errors="ignore")
        for old in out.glob(f"{base}_*.gcode"): old.unlink()
        dest = out / f"{base}_{ss._hm(ss._seconds(text))}.gcode"
        dest.write_text(text)
        print(dest.name, f"{ss._grams(text):.1f} g", "boxes", [tuple(round(v, 1) for v in b) for b in boxes],
              "PROBLEMS:", ss.check(dest) or "none", *warn, sep="\n  ")
    for f in work.iterdir(): f.unlink()
    work.rmdir()


if __name__ == "__main__":
    main()

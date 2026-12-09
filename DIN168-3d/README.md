# DIN168-3d

[![SolidCraft logo](https://raw.githubusercontent.com/tangency-labs/solidcraft/main/assets/branding/logo/solidcraft-mark.svg)](https://solidcraft.io/)

[![Devin logo](https://devin.ai/assets/brand/logos/devin/Devin_Primary_Logo.png)](https://devin.ai/desktop)

Parametric SolidCraft parts for DIN 168 GL round threads: screw-on caps and adapters. The working designs are `DIN168-master.sc` (configuration-table variants) and `DIN168-master-rules.sc` (rule-driven size selection); all dimensions are in millimetres. Drafted with [Devin Desktop](https://devin.ai/desktop) using the official [Devin brand asset](https://devin.ai/brand).

## Size data

The current catalogue source is [Gewindebohrer's DIN 168 round-thread table](https://www.gewindebohrer.de/en/service/thread-standards/round-thread-din-168). This is a secondary technical reference, not the DIN standard itself; GL sizes are discrete bottle-thread designations.

For identifying an unknown container thread (and for the plastic S-series saw threads), use [SCAT Europe's container thread size guide](https://scat-europe.com/en/downloads/container-thread-sizes/) — it lists measured outer/core diameters, pitch, standard and typical brands from GL 28 to S 95, with a caliper measuring guide. Note that GL (glass) threads are round while S (plastic) threads are sawtooth — same outer diameter does not mean interchangeable.

For 3D profile construction, use [ModelsCAD's DIN 168 thread page](https://modelscad.com/thread/thread-single-page-eng) as a secondary modeling source: it reproduces the DIN master profile, diameter/tolerance table, and formulas `b = P·k`, `c = b/2`, `d₂ = d − P[√3/2 + k(1−√3)]`, `R1 = 0.366·b`, with `R2 max` and `k` from the table.

| Size | Male outer diameter, max/min | Male core diameter, max/min | Internal outer diameter, max/min | Internal core diameter, max/min | Pitch |
| --- | ---: | ---: | ---: | ---: | ---: |
| GL36 | 36.00 / 35.30 | 33.30 / 32.60 | 36.55 / 36.15 | 33.85 / 33.45 | 4.00 |
| GL40 | 40.00 / 39.30 | 37.30 / 36.60 | 40.55 / 40.15 | 37.85 / 37.45 | 4.00 |
| GL45 | 45.00 / 44.30 | 42.30 / 41.60 | 45.55 / 45.15 | 42.85 / 42.45 | 4.00 |

## Design notes

- The source describes different flank angles for the male and internal threads (60° and 30°); do not model these as ordinary ISO metric threads.
- DIN tolerance ranges are not print clearances. Keep the material/printer fit offset as a separate parameter and verify the selected values against real mating parts.
- [`container-threads.json`](container-threads.json) is the machine-readable catalogue: a `glass` layer (GL/GLS round threads, DIN 168, full GL8–GL125 bands) and a `plastic` layer (S/B sawtooth threads, DIN 6063 family). Every entry can carry a `comment` with brand/usage notes and a `data_quality` caveat; published anomalies (GL100, DIN45, B83) are preserved and flagged, never silently corrected.
- For an adapter that screws onto a GL36 bottle and receives a GL45 cap, the intended direction is typically internal GL36 on the bottle side and male GL45 on the cap side; make each interface's size and gender explicit.

## Parametric adapter generator

Generate a SolidCraft adapter by selecting catalogue IDs for each interface:

```bash
python3 tools/build_parametric_adapter.py \
  --inner GL36 --outer GL45 --height 20 \
  --name DIN168-GL36in-GL45out-H20
```

This writes `*.sc`, `*.stl`, `*.3mf`, and the reproducible command script under
`tools/generated/`. Use `--list` to show selectable IDs (GL25 has separate
`GL25x3.0` and `GL25x3.5` entries), `--inner-clearance` / `--outer-clearance`
for radial print-fit offsets, and `--inner-starts` / `--outer-starts` only for
nonstandard multi-start variants. Inside the generated SolidCraft file,
`adapter_height` and the clearance/thread-dimension parameters remain editable.

### Configuration-table master model

`--config INNER:OUTER[@HEIGHT]` (repeatable) adds a SolidCraft configuration
table: one named row per size pair, switchable inside the app without
regenerating. `DIN168-master.sc` was built with

```bash
python3 tools/build_parametric_adapter.py \
  --inner GL36 --outer GL45 --height 20 \
  --name DIN168-master \
  --config GL32:GL45 --config GL40:GL45 \
  --config GL36:GL56@24 --config GL45:GL56@24 \
  --config GL25x3.0:GL32@16 --config GL28:GL36@16 \
  --config GL18:GL25x3.0@14 --config GL22:GL28@16
```

Rows drive every size parameter (`inner_bore_r`, pitches, widths, `R2`,
depths, `d2`, leads, `adapter_height`); derived parameters (`R1`, spans,
`wall_thickness`, helix angle) stay formula-based and follow automatically.
Clearance parameters apply on top of every row. Configuration switching is
single-start; multi-start variants still need `--inner-starts`/`--outer-starts`
at generation time.

### Rule-driven master model

`--rules` goes further: the whole `container-threads.json` catalogue is baked
into SolidCraft **configuration rules**. Selector parameters `inner_d`,
`inner_p`, `outer_d`, `outer_p` (GL designation + pitch; pitch disambiguates
GL25x3.0/GL25x3.5) drive everything — each size contributes rules of the form
`inner_d = 36 → inner_core_r/pitch/width/R2/depth`, while formula parameters
(`R1 = 0.366·b`, spans, `d2`, leads, wall thickness) recompute automatically.
Rows then only need the selector numbers, so any valid pair can be added as a
row in the app without regenerating. `DIN168-master-rules.sc` ships **29
configuration rows** covering inner GL8–GL45 × outer GL14–GL50 (all rows
validated at build time by rebuild), and was built with

```bash
python3 tools/build_parametric_adapter.py \
  --inner GL36 --outer GL45 --height 20 \
  --name DIN168-master-rules --rules \
  --config GL36:GL40 --config GL32:GL45 --config GL40:GL45 \
  --config GL32:GL40 --config GL32:GL36 --config GL28:GL36 \
  --config GL36:GL50 --config GL40:GL50 --config GL32:GL50 \
  --config GL45:GL50 --config GL28:GL40 --config GL28:GL50 \
  --config GL28:GL45 --config GL25x3.0:GL45 --config GL25x3.5:GL45 \
  --config GL22:GL45 --config GL20:GL45 --config GL18:GL45 \
  --config GL16:GL45 --config GL14:GL45 --config GL12:GL45 \
  --config GL10:GL45 --config GL8:GL45 --config GL25x3.0:GL32 \
  --config GL16:GL20 --config GL14:GL18 --config GL12:GL16 \
  --config GL10:GL14
```

Constraint rules also restrict the selectors to valid designations/pitches,
`adapter_height` to 6–100 mm, and `wall_thickness` to ≥ 1 mm (rejects
geometrically impossible pairs such as same-size adapters, whose internal
groove root is larger than the male core).

Known limitation: a SolidCraft kernel rebuild bug
([issue #29376](https://github.com/tangency-labs/solidcraft/issues/29376))
refuses rebuilds whose **outer core radius lands at ≳ 26.5 mm** — i.e. male
GL56 and above — even though the same geometry builds cleanly from scratch.
Rows are therefore capped at GL50 outer; any larger pair regenerates fine via
the script. Inner-side (groove-cut) switches are unaffected: the shipped rows
span the full GL8–GL45 internal range.

The generated profiles use the DIN 168 / Duran tangent-arc construction rather
than a smooth approximation: profile width `b = P·k` (table `k` = 0.7, 0.675
or 0.6), height `c = b/2`, large flank radius `R1 = 0.366·b`, and the tabled
pitch-family transition radius `R2` (0.3–0.8 mm). The three arcs are tangent:
small `R2` transition arcs at the opening/crest and the large `R1` arc across
the rounded root/bead. The Duran GL32 drawing confirms this construction:
`R0.99`, `R0.6`, pitch 4 and the GL32 diameter bands match the DIN table.
Standard DIN 168 GL threads are single-start; manufacturer multi-start variants
must be set explicitly. For `n` starts the helix lead is `n·P`, so adjacent
grooves still measure one pitch `P` apart. This is dimensionally faithful, not
a certification or a substitute for print-fit validation; test a short coupon
against the real bottle/cap before production use.

## Inspired models

- [Thingiverse 6827942](https://www.thingiverse.com/thing:6827942) — adapter reference.
- [Thingiverse 4162698](https://www.thingiverse.com/thing:4162698) — GL38-to-GL45 adapter; relevant topology reference.
- [Thingiverse 4550775](https://www.thingiverse.com/thing:4550775) — GL45 screw-cap variants.
- [Printables 611410](https://www.printables.com/model/611410-rundgewinde-din-168-flaschendeckel-mit-gl-40-gewin/files) — GL40 replacement bottle cap.

The listed models are references/inspiration, not automatically incorporated geometry. Check each project's own licence before deriving or reusing its work.

## Modeling approach

Caps/adapters use separate DIN construction profiles for the two genders: a rounded raised 60°-construction bead for the male glass-neck side and a rounded 30°-construction groove for the internal/cap side. Since SolidCraft cannot model round/knuckle profiles natively, each thread is built as a helical sweep of three tangent circular arcs; DIN 168 / SCAT tables drive diameters, pitch and tolerances, while printer clearances remain separate parameters.

## License

Project license: see [LICENSE](../LICENSE) in the repository root.

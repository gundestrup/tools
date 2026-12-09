# AGENTS.md — DIN168-3d

> **Single source of truth for all coding agents working on this project.**
> Tool-specific files reference this document instead of duplicating it.

## References

Global knowledge:
<https://github.com/gundestrup/engineering-memory>

Agents configured with the `knowledge-base` MCP server can also query the
indexed corpus directly (`retrieve_knowledge`, `ask_knowledge`) — prefer it
for "what do we know about X" questions instead of only browsing the repo.

Relevant notes:

- tools/solidcraft.md
- tools/din168-gl-thread-data.md
- tools/artcraft-mcp.md
- tools/agents-md.md
- tools/knowledge-base-mcp-server.md

## Project overview

Parametric 3D-printable DIN 168 GL round-thread parts — screw-on caps and
adapters — modeled in [SolidCraft](https://solidcraft.io/). The user should
eventually pick a size combination (e.g. adapter GL36→GL45, or a GL36 cap)
and get a correctly dimensioned model.

Files:

- `DIN168-master.sc` — parametric adapter with a configuration table of
  size-pair rows (built by `tools/build_parametric_adapter.py --config`).
- `DIN168-master-rules.sc` — rule-driven master: the whole catalogue is
  encoded as configuration rules; rows select `inner_d`/`outer_d` (+pitch
  for GL25), rules drive all dimensions.
- `tools/generated/*.json` — replayable command scripts for the masters.
- `.sc` files are zip containers — never edit by hand, drive them through
  the SolidCraft MCP.
- `container-threads.json` — machine-readable catalogue with `glass`
  (GL/GLS round threads, DIN 168 bands GL8–GL125) and `plastic` (S/B
  sawtooth threads, SCAT measured values) layers; per-entry `comment` and
  `data_quality`. Source of truth for sizes.
- `README.md` — human-facing sources, inspiration links, design notes.

## Commands / Development

- Validate the catalogue after any edit:
  `python3 -m json.tool din168-threads.json > /dev/null`
- SolidCraft MCP: discover with `find_commands` first — never guess command
  ids or params. Build in `batch` calls with `expect`
  (volume/bbox pre-computed); probe risky steps with `dry_run: true` first.
  Use `parameters.change`/`set_parameter` for parametric values, expression
  strings (`"d / 2"`, `"30 deg"`) rather than baked numbers.
- The `solidcraft` MCP can be missing from `mcp_list_servers` yet still
  answer direct calls; a headless session means the desktop app is not
  running and the user can't watch — mention that.

## Modeling strategy (agreed)

- **Functional-fit negative**: model the male (glass-side, '+') thread once;
  derive the cap internal thread as its clearance-offset negative. A boolean
  negative copies the exact flank angle — a 60° thread does NOT become 30°
  by subtraction. DIN 168's 60°/30° are construction parameters of two
  different round profiles, not V angles.
- Internal threads are native in the library: `solid.thread` on inner
  cylindrical faces, or `solid.hole` with a modeled tapped thread — no
  boolean workaround needed for polygonal profiles.
- Knuckle/round form is refused for `modeled: true` everywhere (cosmetic
  only) — so GL profiles go through the helical-sweep route regardless.
- Round-profile geometry now follows the DIN 168 tangent-arc construction,
  cross-checked against the Duran GL32 engineering drawing: `b=P·k`,
  `c=b/2`, `R1=0.366·b`, tabled `R2`, with three tangent circular arcs.
  DIN tables drive diameters/pitch/tolerances; printed fit offsets stay
  separate.

## Conventions

- Millimetres everywhere; GL sizes are discrete designations, not a
  continuous range.
- The JSON catalogue preserves published source values — never silently
  "fix" suspicious numbers; flag them in `data_notes` instead.
- Name interfaces explicitly: side + gender + size (e.g. internal GL36
  bottle side, male GL45 cap side). "GL36-to-GL45" alone is ambiguous.
- Keep DIN standard values and printer/material fit offsets in separate
  parameters.

## Known pitfalls

- `solid.thread` cannot model DIN 168: the `knuckle` series is
  cosmetic-only (modeled cut refused — round form is no polygon), `custom`
  V threads are symmetric polygons at ISO depth (0.866·P radial — wrong
  depth), and the old `form` parameter is removed.
- The 60°/30° flank angles belong to *different mating parts* (glass male
  60°, cap internal 30°) — each part gets its own profile; there is no
  asymmetric-flank problem to solve.
- Helical sweep route is proven: 3D helix via `sketch.equation_curve`,
  a three-arc DIN profile sketch, and `solid.sweep` cut/join. For a
  non-circular profile, set `solid.sweep` `orientation: [0,0,1]`; the
  default perpendicular path frame twists/attenuates the bead radius along
  the helix. Check self-intersection and thread run-in/run-out.
- Plastic S threads are sawtooth (DIN 6063), not round — SolidCraft's
  buttress series (`Custom S<d>x<P>`, `steep_flank`) is asymmetric and may
  fit them natively, unlike GL round threads; verify flank angles before
  relying on it. SCAT plastic values are container measurements (core max
  only, ±0.5 mm manufacturer variation), not tolerance bands.
- DIN tolerance bands are manufacturing limits, **not** print clearances.
  Validate fit with small thread coupons on real mating parts before
  printing full parts.
- GL25 exists twice (pitch 3.0 and 3.5, different core) — select by
  catalogue `id`, not designation. GL100 male outer min (89.80) is
  anomalous in both secondary sources — verify against DIN 168-1 before
  use.
- A matching thread does not imply a leakproof, chemically resistant, or
  pressure-rated part.

## Do NOT

- Do not edit `.sc` files directly or unzip/repack them by hand.
- Do not copy geometry from the Thingiverse/Printables inspiration models
  without checking each project's licence.
- Do not model GL threads as ISO metric threads.
- Do not commit secrets. Project license: AGPLv3 — see `../LICENSE`.

## BUILD HANDOFF — GL45 internal-thread prototype (next session start here)

MCP bridging: if the solidcraft MCP reports a headless session while the app
IS running (`ps aux | grep 'SolidCraft --cli mcp'` shows the bridge), the
session locked headless at startup and will not recover — restart the Devin
session with SolidCraft already open. Verify with `document.inspect`: the
reply must show the app's design, not empty "Untitled".

GL45 internal thread validated numbers (mesh-verified vs DIN 168, mm):
- bore radius = minor/2, mid-tolerance ≈ 21.33 (core Ø 42.45–42.85)
- groove root radius = major/2 ≈ 22.68 (outer Ø 45.15–45.55)
- radial depth ≈ 1.35, pitch 4.0, single start, right-hand
- print-fit clearance is a separate parameter (start ~0.15–0.3 radial)

Prototype construction plan:
1. cap blank: cylinder shell, bore radius as above, axis Z
2. helix path: `sketch.equation_curve` 3D curve, radius ≈ bore_r + ~0.3–0.6,
   pitch 4.0, length = thread length + runout allowance
3. round profile: circle r ≈ 1.0–1.2 in plane normal to helix start, swept
   with `solid.sweep` as CUT — groove opening width ≈ 2 mm, tooth ≈ 2 mm
4. verify with measure + body_topology; iterate profile after a test print
5. exact command syntax: find_commands detail first — MCP errors dump the
   full tool schema (huge); never guess parameters

Mesh measurement state: `tools/measure_stl_thread.py` (envelope, works) and
`tools/extract_thread_profile.py` (helix fold — median-radius version only,
signal muddy, deprioritized). GL45 cap STLs are Y-axis oriented; adapter and
ppd deckel are Z-up.

## PROVEN SWEEP RECIPE (verified working 2026-12-06, DIN168-GL45-prototype.sc)

The helical round-thread sweep WORKS. Exact command sequence:
1. solid.cylinder blank, solid.hole bore (position [0,0,h], diameter=minor)
2. sketch.create3d {name}; sketch.equation_curve in it with
   x "R * cos(t * 360)", y "R * sin(t * 360)", z "z0 + P * t", start 0,
   end <turns> — degrees implicit, deviation ~0.005mm, returns curve id w1
3. construct.plane.along_path — refs MUST be typed:
   path {curve: "w1", sketch: "<sketch-name>"}, t 0 (bare strings fail)
4. sketch.create {plane: <plane-name>}; sketch.circle.center [0,0] r ~1.1
5. solid.sweep {sketch: profile, path_sketch, path: [{curve,sketch}],
   operation: "cut"} — ~5s kernel time; groove volume matched calc to 2%
- MCP file.save is restricted to recovery/tmp folders (--allow-path not
  set): save into the server tmp dir, then shell-cp into the workspace.
- GL45 coupon params used: bore Ø42.65 through, helix R 21.575, z 4+4t,
  3 turns, circle r1.1 -> depth 1.35, groove width ~2.1mm. Coupon
  volume after groove 16220.8 mm3.
- NEXT: parametrize (parameters.change + expressions), thread run-in/out,
  cap top/seat, clearance test print, then GL36/GL40 variants and the
  adapter topology (female GL36 one end, male GL45 other).

## PROVEN RAISED MALE-BEAD SWEEP (verified working 2026-12-07)

Do not model the male/external GL thread by cutting a circular groove into a
major-diameter cylinder: that inverts the shape and leaves broad flat crests.
For a glass-neck male thread, start with the flat neck/core cylinder at the
male minor/core radius and JOIN a raised helical round bead.

Validated GL45 pitch-4 prototype numbers:
- core radius 20.975 (core Ø41.95), bead circle radius 1.35, bead crest
  radius 22.325 (outer Ø44.65), pitch 4.0, single-start right-hand helix
- circular profile centred on the core surface gives visible base width
  2.7 mm = 0.675·P and radial height 1.35 mm
- keep the helix inside the part ends because a joined sweep protrudes past
  them: for height 20 use z `1.35 + 4*t`, t=0..4.325; z `0` exactly and
  maximum z `20` exactly in the exported body
- mesh check: central-band external radius 20.975..22.323 mm (crest Ø44.646;
  0.002 mm tessellation undershoot), no geometry outside z 0..20
- early coupon/adapter files were cleaned out 2026-12-09; regenerate with
  `tools/build_parametric_adapter.py`.

## PARAMETRIC ADAPTER GENERATOR (validated 2026-12-08)

Use `tools/build_parametric_adapter.py` to generate selectable adapters from
`container-threads.json`; do not hand-edit `.sc` files. Examples:

```bash
python3 tools/build_parametric_adapter.py --list
python3 tools/build_parametric_adapter.py \
  --inner GL36 --outer GL45 --height 20 \
  --name DIN168-GL36-GL45-parametric
```

- `--inner` selects the internal/female catalogue id; `--outer` selects the
  external/male id. GL25 has separate `GL25x3.0` and `GL25x3.5` ids.
- `--inner-clearance` adds to the internal bore radius; `--outer-clearance`
  reduces male bead radial height. `--inner-starts`/`--outer-starts` override
  the default single-start DIN construction for manufacturer variants such as
  the Duran `4Gang` cap.
- The generated `.sc` keeps `adapter_height`, clearances, pitch/width/depth,
  `R1`/`R2`/tangent span and `wall_thickness` editable. `adapter_height=24 mm`
  was verified to rebuild and export a 24 mm-high closed body.
- Profile construction: exact tangent circular arcs using DIN/Duran
  dimensions — `b=P·k` (`k` tabled by pitch), `c=b/2`, `R1=0.366·b`, `R2`
  tabled by pitch. For GL/pitch 4 this gives R1=0.9882 mm and R2=0.6 mm;
  extracted Duran GL32 vectors fit radius ≈0.995/0.602 mm and center spacing
  consistent with the same construction. The female/male arc assignment follows
  the DIN internal/external thread figure.
- Multi-start variants use lead `n·P`; phase offsets are `360°/n`, so adjacent
  groove centers remain one pitch `P` apart at a fixed angle. A GL32 4-start
  Duran-style check builds as one closed body and measures groove centers at
  2.43, 6.43, 10.43, 14.43 mm (≈4 mm spacing).
- Along-path sketch plane note: local `+X` points inward toward the axis, so
  outward thread/groove geometry uses negative profile X; positive X is the
  embedded/stem side.
- Validated measurements (files since cleaned out): GL36→GL45 outer crest
  Ø44.650, GL36 bore Ø33.650, closed body, z 0..20; GL18→GL22 outer crest
  Ø21.750, bore Ø16.230, z 0..12. Current masters: `DIN168-master.sc`
  (config-table rows) and `DIN168-master-rules.sc` (rule-driven selection).
  SolidCraft emits mesh-shaping warnings for
  narrow profile faces, but the kernels report closed bodies and measured
  envelopes are correct.

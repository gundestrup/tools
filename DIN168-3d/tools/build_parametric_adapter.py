#!/usr/bin/env python3
"""Build a SolidCraft DIN 168 round-thread adapter from catalogue entries.

The generated SolidCraft model remains parameter-driven: adapter_height and the
thread dimensions can be edited in Parameters after generation. Thread type is
selected by catalogue id at generation time because SolidCraft parameters are
numeric, not enum-valued.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "container-threads.json"
DEFAULT_CLI = Path("/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli")

# DIN 168-1 profile construction. b = P*k, c=b/2, R1=0.366*b;
# R2 is the tabulated maximum crest radius for the pitch family. The rounded
# profile is built as tangent circular arcs, matching the Duran GL32 drawing's
# R0.99/R0.6 geometry instead of using a generic cosine curve.

def k_for_pitch(pitch: float) -> float:
    if pitch <= 2.0:
        return 0.7
    if pitch < 5.0:
        return 0.675
    return 0.6


def r2_for_pitch(pitch: float) -> float:
    if pitch <= 2.0:
        return 0.3
    if pitch <= 2.5:
        return 0.4
    if pitch <= 3.5:
        return 0.5
    if pitch <= 4.0:
        return 0.6
    return 0.8


def load_sizes() -> dict[str, dict]:
    data = json.loads(CATALOGUE.read_text())
    return {entry["id"]: entry for entry in data["glass"]["sizes"]}


def midpoint(band: dict) -> float:
    return (float(band["min"]) + float(band["max"])) / 2.0


def entry(id_: str, side: str) -> dict:
    sizes = load_sizes()
    if id_ not in sizes:
        known = ", ".join(sorted(sizes))
        raise SystemExit(f"unknown {side} catalogue id {id_!r}; use --list. Known: {known}")
    return sizes[id_]


def require_dimensions(e: dict, side: str, kind: str) -> dict:
    key = "internal_thread" if kind == "internal" else "male_thread"
    if key not in e:
        raise SystemExit(f"{side} catalogue id {e['id']} has no {key} dimensions")
    return e[key]


def arc_geometry(width: float, depth: float, pitch: float) -> dict:
    r1 = 0.366 * width
    r2 = r2_for_pitch(pitch)
    radial_gap = depth - r1 - r2
    center_distance = r1 + r2
    span_sq = center_distance**2 - radial_gap**2
    if span_sq <= 0:
        raise SystemExit(
            f"DIN tangent-arc profile impossible for width {width:.4f}, "
            f"depth {depth:.4f}, pitch {pitch:.4f}"
        )
    span = math.sqrt(span_sq)
    return {
        "r1": r1,
        "r2": r2,
        "span": span,
        # Tangency between the large R1 arc and an R2 transition arc.
        "tx": span * r1 / center_distance,
        "ty": r2 + r2 * radial_gap / center_distance,
    }


def expression_point(
    radial: float,
    axial: float,
    *,
    depth: float,
    span: float,
    depth_param: str,
    span_param: str,
) -> list[object]:
    radial_fraction = radial / depth
    axial_fraction = axial / span
    x: object = 0 if abs(radial_fraction) < 1e-10 else f"-{depth_param} * {radial_fraction:.8f}"
    y: object = 0 if abs(axial_fraction) < 1e-10 else f"{span_param} * {axial_fraction:.8f}"
    return [x, y]


def profile_arcs(
    width: float,
    depth: float,
    pitch: float,
    *,
    depth_param: str,
    span_param: str,
    internal: bool,
) -> tuple[list[list[list[object]]], dict]:
    """Return three tangent arcs for the visible DIN thread contour.

    Coordinates are [radial, axial]. Along-path planes point local +X toward the
    adapter axis, so negative radial X protrudes/cuts outward from the path.
    """
    g = arc_geometry(width, depth, pitch)
    r1, r2, span = g["r1"], g["r2"], g["span"]
    radial_gap = depth - r1 - r2
    cd = r1 + r2
    # DIN uses the same R2 -> R1 -> R2 tangent chain for the thread
    # contour on both sides: a large R1 crest/root arc and small R2
    # transitions at the nominal core surface.
    end_radius = r2
    tx, ty = g["tx"], g["ty"]

    left_center = (-span, end_radius)
    right_center = (span, end_radius)

    # Pick a point halfway along each end-transition arc so the three-point
    # arcs follow the short tangent chain rather than the complementary arc.
    end_angle = math.atan2(ty - end_radius, span * end_radius / cd)
    mid_angle = (-math.pi / 2 + end_angle) / 2
    left_transition = (
        left_center[0] + end_radius * math.cos(mid_angle),
        left_center[1] + end_radius * math.sin(mid_angle),
    )
    right_transition = (
        right_center[0] - end_radius * math.cos(mid_angle),
        right_center[1] + end_radius * math.sin(mid_angle),
    )

    # `u` is axial and `v` is radial; points below are ordered (v, u).
    raw_arcs = [
        [
            (0.0, -span),
            (left_transition[1], left_transition[0]),
            (ty, -tx),
        ],
        [
            (ty, -tx),
            (depth, 0.0),
            (ty, tx),
        ],
        [
            (ty, tx),
            (right_transition[1], right_transition[0]),
            (0.0, span),
        ],
    ]
    arcs = [
        [
            expression_point(
                radial,
                axial,
                depth=depth,
                span=span,
                depth_param=depth_param,
                span_param=span_param,
            )
            for radial, axial in raw
        ]
        for raw in raw_arcs
    ]
    return arcs, g


def add_thread(
    commands: list[dict],
    *,
    prefix: str,
    operation: str,
    radius_param: str,
    pitch_param: str,
    span_param: str,
    width: float,
    depth: float,
    pitch: float,
    depth_param: str,
    embed_param: str,
    starts: int,
    internal: bool,
) -> dict:
    arcs, geometry = profile_arcs(
        width,
        depth,
        pitch,
        depth_param=depth_param,
        span_param=span_param,
        internal=internal,
    )
    for start_index in range(starts):
        suffix = "" if starts == 1 else f"-{start_index + 1}"
        helix = f"{prefix}-helix{suffix}"
        plane = f"{prefix}-plane{suffix}"
        profile = f"{prefix}-profile{suffix}"
        phase = 360.0 * start_index / starts
        lead_expr = pitch_param if starts == 1 else f"{pitch_param} * {starts}"
        if internal:
            z_expr = f"-{span_param} + {lead_expr} * t"
            end_expr = f"(adapter_height + 2 * {span_param}) / ({lead_expr})"
        else:
            z_expr = f"{span_param} + {lead_expr} * t"
            end_expr = f"(adapter_height - 2 * {span_param}) / ({lead_expr})"

        commands.extend([
            {"command": "sketch.create3d", "params": {"name": helix}},
            {
                "command": "sketch.equation_curve",
                "params": {
                    "sketch": helix,
                    "x": f"{radius_param} * cos(t * 360 + {phase:g})",
                    "y": f"{radius_param} * sin(t * 360 + {phase:g})",
                    "z": z_expr,
                    "start": 0,
                    "end": end_expr,
                    "tolerance": 0.01,
                },
            },
            {
                "command": "construct.plane.along_path",
                "params": {
                    "name": plane,
                    "path": {"curve": "w1", "sketch": helix},
                    "t": 0,
                },
            },
            {"command": "sketch.create", "params": {"plane": plane, "name": profile}},
        ])

        for arc in arcs:
            commands.append({
                "command": "sketch.arc.three_point",
                "params": {
                    "start": arc[0],
                    "through": arc[1],
                    "end": arc[2],
                    "connect": True,
                },
            })
        commands.extend([
            {
                "command": "sketch.line",
                "params": {
                    "points": [
                        arcs[-1][2],
                        [embed_param, span_param],
                        [embed_param, f"-{span_param}"],
                        arcs[0][0],
                    ],
                    "closed": False,
                    "connect": True,
                },
            },
            {"command": "sketch.finish", "params": {}},
            {
                "command": "solid.sweep",
                "params": {
                    "sketch": profile,
                    "path_sketch": helix,
                    "path": [{"curve": "w1", "sketch": helix}],
                    "operation": operation,
                    "orientation": [0, 0, 1],
                    "name": f"{prefix}-din-arc-profile{suffix}",
                },
            },
        ])
    return geometry


def row_name(inner_id: str, outer_id: str, height: float) -> str:
    return f"{inner_id}in-{outer_id}out-H{height:g}"


def pair_row_values(
    inner: dict,
    outer: dict,
    height: float,
) -> dict:
    """Full configuration-row values (param:<name> -> expression) for a pair.

    Used when rules are not emitted: the row itself carries every leaf
    dimension. Derived parameters stay formula-based and follow on rebuild.
    """
    i = require_dimensions(inner, "config inner", "internal")
    o = require_dimensions(outer, "config outer", "male")
    ip = float(inner["pitch_mm"])
    op = float(outer["pitch_mm"])
    return {
        "param:adapter_height": f"{height:g} mm",
        "param:inner_d": f"{float(inner['nominal_diameter_mm']):g}",
        "param:inner_p": f"{ip:g}",
        "param:outer_d": f"{float(outer['nominal_diameter_mm']):g}",
        "param:outer_p": f"{op:g}",
        "param:inner_pitch": f"{ip:.8f} mm",
        "param:inner_width": f"{k_for_pitch(ip) * ip:.8f} mm",
        "param:inner_r2": f"{r2_for_pitch(ip):.8f} mm",
        "param:inner_depth": f"{(midpoint(i['outer_diameter_mm']) - midpoint(i['core_diameter_mm'])) / 2:.8f} mm",
        "param:inner_core_r": f"{midpoint(i['core_diameter_mm']) / 2:.8f} mm",
        "param:outer_pitch": f"{op:.8f} mm",
        "param:outer_width": f"{k_for_pitch(op) * op:.8f} mm",
        "param:outer_r2": f"{r2_for_pitch(op):.8f} mm",
        "param:outer_depth": f"{(midpoint(o['outer_diameter_mm']) - midpoint(o['core_diameter_mm'])) / 2:.8f} mm - outer_clearance",
        "param:outer_core_r": f"{midpoint(o['core_diameter_mm']) / 2:.8f} mm",
    }


def pair_selector_values(inner: dict, outer: dict, height: float) -> dict:
    """Selector-only row values; config rules fill in all dimensions."""
    return {
        "param:adapter_height": f"{height:g} mm",
        "param:inner_d": f"{float(inner['nominal_diameter_mm']):g}",
        "param:inner_p": f"{float(inner['pitch_mm']):g}",
        "param:outer_d": f"{float(outer['nominal_diameter_mm']):g}",
        "param:outer_p": f"{float(outer['pitch_mm']):g}",
    }


def _eq(parameter: str, expression: str) -> dict:
    return {
        "type": "parameter",
        "parameter": parameter,
        "operator": "eq",
        "expression": expression,
    }


def _drive(parameter: str, expression: str) -> dict:
    return {
        "type": "drive_parameter",
        "parameter": parameter,
        "expression": expression,
    }


def catalogue_rules(sizes: dict[str, dict]) -> list[dict]:
    """Config rules encoding the whole DIN catalogue.

    inner_d / outer_d select by GL designation; GL25's two pitch variants are
    disambiguated with inner_p / outer_p. Each matching rule drives one leaf
    dimension; formula parameters (width-derived R1, spans, depths, d2,
    leads, helix) follow automatically.
    """
    nominals: dict[float, list[dict]] = {}
    for e in sizes.values():
        nominals.setdefault(float(e["nominal_diameter_mm"]), []).append(e)
    ambiguous = {n for n, es in nominals.items() if len(es) > 1}

    rules = []
    for e in sizes.values():
        nom = float(e["nominal_diameter_mm"])
        pitch = float(e["pitch_mm"])
        if "internal_thread" in e:
            d = require_dimensions(e, e["id"], "internal")
            cond = _eq("inner_d", f"{nom:g}")
            if nom in ambiguous:
                cond = {
                    "type": "all",
                    "conditions": [cond, _eq("inner_p", f"{pitch:g}")],
                }
            depth_i = (
                midpoint(d["outer_diameter_mm"]) - midpoint(d["core_diameter_mm"])
            ) / 2
            drives = [
                ("inner_pitch", f"{pitch:.8f} mm", "pitch"),
                ("inner_width", f"{k_for_pitch(pitch) * pitch:.8f} mm", "profile width b"),
                ("inner_r2", f"{r2_for_pitch(pitch):.8f} mm", "transition radius R2"),
                ("inner_depth", f"{depth_i:.8f} mm", "thread depth c"),
                ("inner_core_r", f"{midpoint(d['core_diameter_mm']) / 2:.8f} mm", "core radius D1/2"),
            ]
            for param, expr, what in drives:
                rules.append(
                    {
                        "id": f"inner-{e['id']}-{param.split('_', 1)[1]}",
                        "name": f"inner {e['id']}: {what}",
                        "condition": cond,
                        "effect": _drive(param, expr),
                    }
                )
        if "male_thread" in e:
            d = require_dimensions(e, e["id"], "male")
            cond = _eq("outer_d", f"{nom:g}")
            if nom in ambiguous:
                cond = {
                    "type": "all",
                    "conditions": [cond, _eq("outer_p", f"{pitch:g}")],
                }
            depth_o = (
                midpoint(d["outer_diameter_mm"]) - midpoint(d["core_diameter_mm"])
            ) / 2
            drives = [
                ("outer_pitch", f"{pitch:.8f} mm", "pitch"),
                ("outer_width", f"{k_for_pitch(pitch) * pitch:.8f} mm", "profile width b"),
                ("outer_r2", f"{r2_for_pitch(pitch):.8f} mm", "transition radius R2"),
                ("outer_depth", f"{depth_o:.8f} mm - outer_clearance", "bead height c"),
                ("outer_core_r", f"{midpoint(d['core_diameter_mm']) / 2:.8f} mm", "core radius d1/2"),
            ]
            for param, expr, what in drives:
                rules.append(
                    {
                        "id": f"outer-{e['id']}-{param.split('_', 1)[1]}",
                        "name": f"outer {e['id']}: {what}",
                        "condition": cond,
                        "effect": _drive(param, expr),
                    }
                )
    return rules


# Parameters stored in the configuration table: selectors, rule-driven leaf
# dimensions and user-facing controls. Formula parameters are not columns.
CONFIG_COLUMNS = [
    "adapter_height",
    "inner_clearance",
    "outer_clearance",
    "inner_d",
    "inner_p",
    "outer_d",
    "outer_p",
    "inner_starts",
    "outer_starts",
    "inner_pitch",
    "inner_width",
    "inner_r2",
    "inner_depth",
    "inner_core_r",
    "outer_pitch",
    "outer_width",
    "outer_r2",
    "outer_depth",
    "outer_core_r",
]


def parse_config_specs(specs: list[str]) -> list[tuple[str, str, float]]:
    """Parse INNER:OUTER[@HEIGHT] pair specs for configuration rows."""
    pairs = []
    for spec in specs:
        size_part, _, h = spec.partition("@")
        inner_id, sep, outer_id = size_part.partition(":")
        if not sep or not inner_id or not outer_id:
            raise SystemExit(
                f"bad --config spec {spec!r}; expected INNER:OUTER[@HEIGHT]"
            )
        pairs.append((inner_id, outer_id, float(h) if h else 0.0))
    return pairs


def build_script(args: argparse.Namespace) -> tuple[dict, dict]:
    inner = entry(args.inner, "inner")
    outer = entry(args.outer, "outer")
    inner_dims = require_dimensions(inner, "inner", "internal")
    outer_dims = require_dimensions(outer, "outer", "male")

    inner_starts = args.inner_starts or int(inner.get("starts", 1))
    outer_starts = args.outer_starts or int(outer.get("starts", 1))
    if inner_starts < 1 or outer_starts < 1:
        raise SystemExit("thread starts must be positive integers")

    inner_core_d = midpoint(inner_dims["core_diameter_mm"])
    inner_outer_d = midpoint(inner_dims["outer_diameter_mm"])
    outer_core_d = midpoint(outer_dims["core_diameter_mm"])
    outer_outer_d = midpoint(outer_dims["outer_diameter_mm"])

    inner_bore_r = inner_core_d / 2
    outer_core_r = outer_core_d / 2
    wall = outer_core_r - inner_bore_r
    if wall < args.min_wall:
        raise SystemExit(
            f"selected pair leaves wall thickness {wall:.3f} mm "
            f"(outer core r {outer_core_r:.3f}, inner bore r {inner_bore_r:.3f}); "
            f"minimum requested is {args.min_wall:.3f} mm"
        )

    inner_pitch = float(inner["pitch_mm"])
    outer_pitch = float(outer["pitch_mm"])
    inner_width = k_for_pitch(inner_pitch) * inner_pitch
    outer_width = k_for_pitch(outer_pitch) * outer_pitch
    inner_depth = (inner_outer_d - inner_core_d) / 2
    outer_depth = (outer_outer_d - outer_core_d) / 2
    # DIN figure formula: d2 = d - P[sqrt(3)/2 + k(1 - sqrt(3))], using the
    # nominal external major diameter d (the GL designation diameter).
    sqrt3 = math.sqrt(3)
    outer_d2 = (
        outer_dims["outer_diameter_mm"]["max"]
        - outer_pitch * (sqrt3 / 2 + k_for_pitch(outer_pitch) * (1 - sqrt3))
    )
    outer_lead = outer_pitch * outer_starts
    outer_helix_deg = math.degrees(math.atan(outer_lead / (math.pi * outer_d2)))
    inner_geometry = arc_geometry(inner_width, inner_depth, inner_pitch)
    outer_geometry = arc_geometry(outer_width, outer_depth, outer_pitch)
    if args.height <= 2 * outer_geometry["span"]:
        raise SystemExit(
            f"height {args.height} must exceed twice the outer tangent half-width "
            f"{outer_geometry['span']:.3f} mm"
        )

    commands = [
        {"command": "parameters.add", "params": {"name": "adapter_height", "expression": f"{args.height:g} mm", "favorite": True, "comment": "Overall adapter height"}},
        {"command": "parameters.add", "params": {"name": "inner_clearance", "expression": f"{args.inner_clearance:g} mm", "favorite": True, "comment": "Extra radial clearance on the internal bore"}},
        {"command": "parameters.add", "params": {"name": "outer_clearance", "expression": f"{args.outer_clearance:g} mm", "favorite": True, "comment": "Reduction in male bead radial height for print fit"}},
        {"command": "parameters.add", "params": {"name": "inner_d", "unit": "", "expression": f"{float(inner['nominal_diameter_mm']):g}", "favorite": True, "comment": "GL designation number selecting the internal thread (drives config rules)"}},
        {"command": "parameters.add", "params": {"name": "inner_p", "unit": "", "expression": f"{inner_pitch:g}", "favorite": True, "comment": "Internal pitch selector; distinguishes GL25x3.0/GL25x3.5"}},
        {"command": "parameters.add", "params": {"name": "outer_d", "unit": "", "expression": f"{float(outer['nominal_diameter_mm']):g}", "favorite": True, "comment": "GL designation number selecting the male thread"}},
        {"command": "parameters.add", "params": {"name": "outer_p", "unit": "", "expression": f"{outer_pitch:g}", "favorite": True, "comment": "Male pitch selector; distinguishes GL25x3.0/GL25x3.5"}},
        {"command": "parameters.add", "params": {"name": "inner_starts", "unit": "", "expression": f"{inner_starts:g}", "comment": "Thread starts; geometry is fixed at generation, change only documents the lead"}},
        {"command": "parameters.add", "params": {"name": "outer_starts", "unit": "", "expression": f"{outer_starts:g}", "comment": "Thread starts; geometry is fixed at generation, change only documents the lead"}},
        {"command": "parameters.add", "params": {"name": "inner_core_r", "expression": f"{inner_bore_r:.8f} mm", "comment": "Internal minor/core radius D1/2, catalogue mid-band"}},
        {"command": "parameters.add", "params": {"name": "inner_pitch", "expression": f"{inner_pitch:.8f} mm"}},
        {"command": "parameters.add", "params": {"name": "inner_width", "expression": f"{inner_width:.8f} mm", "comment": f"DIN profile width b = {k_for_pitch(inner_pitch):g} P"}},
        {"command": "parameters.add", "params": {"name": "inner_r2", "expression": f"{r2_for_pitch(inner_pitch):.8f} mm", "comment": "DIN tabulated transition radius R2"}},
        {"command": "parameters.add", "params": {"name": "inner_bore_r", "expression": "inner_core_r + inner_clearance", "comment": "Working bore radius"}},
        {"command": "parameters.add", "params": {"name": "inner_depth", "expression": f"{inner_depth:.8f} mm", "comment": "Radial thread depth c (driven per size by rules)"}},
        {"command": "parameters.add", "params": {"name": "inner_root_r", "expression": "inner_core_r + inner_depth", "comment": "Internal groove root radius D/2 = core + depth"}},
        {"command": "parameters.add", "params": {"name": "inner_r1", "expression": "0.366 * inner_width", "comment": "DIN large flank radius R1"}},
        {"command": "parameters.add", "params": {"name": "inner_span", "expression": "sqrt((inner_r1 + inner_r2)^2 - (inner_depth - inner_r1 - inner_r2)^2)", "comment": "Half the axial width between tangent-arc roots"}},
        {"command": "parameters.add", "params": {"name": "inner_lead", "expression": "inner_pitch * inner_starts", "comment": "Lead = starts x pitch"}},
        {"command": "parameters.add", "params": {"name": "inner_embed", "expression": "0.5 mm"}},
        {"command": "parameters.add", "params": {"name": "outer_core_r", "expression": f"{outer_core_r:.8f} mm", "comment": "Male minor/core radius d1/2, catalogue mid-band"}},
        {"command": "parameters.add", "params": {"name": "outer_nominal_d", "expression": "outer_d * 1 mm", "comment": "GL designation diameter d = selector x 1 mm"}},
        {"command": "parameters.add", "params": {"name": "outer_pitch", "expression": f"{outer_pitch:.8f} mm"}},
        {"command": "parameters.add", "params": {"name": "outer_width", "expression": f"{outer_width:.8f} mm", "comment": f"DIN profile width b = {k_for_pitch(outer_pitch):g} P"}},
        {"command": "parameters.add", "params": {"name": "outer_r2", "expression": f"{r2_for_pitch(outer_pitch):.8f} mm", "comment": "DIN tabulated transition radius R2"}},
        {"command": "parameters.add", "params": {"name": "outer_depth", "expression": f"{outer_depth:.8f} mm - outer_clearance", "comment": "Radial bead height c (driven per size by rules)"}},
        {"command": "parameters.add", "params": {"name": "outer_crest_r", "expression": "outer_core_r + outer_depth", "comment": "Male bead crest radius d/2 = core + depth"}},
        {"command": "parameters.add", "params": {"name": "outer_r1", "expression": "0.366 * outer_width", "comment": "DIN large flank radius R1"}},
        {"command": "parameters.add", "params": {"name": "outer_span", "expression": "sqrt((outer_r1 + outer_r2)^2 - (outer_depth - outer_r1 - outer_r2)^2)", "comment": "Half the axial width between tangent-arc roots"}},
        {"command": "parameters.add", "params": {"name": "outer_d2", "expression": "outer_nominal_d - outer_pitch * 0.8660254 + outer_width * 0.7320508", "comment": "DIN pitch diameter d2 = d - P[sqrt3/2 + k(1-sqrt3)]"}},
        {"command": "parameters.add", "params": {"name": "outer_lead", "expression": "outer_pitch * outer_starts", "comment": "Lead = starts x pitch"}},
        {"command": "parameters.add", "params": {"name": "outer_helix_deg", "expression": "atan(outer_lead / (pi * outer_d2))", "comment": "Helix angle atan(lead / (pi * d2)); atan returns deg"}},
        {"command": "parameters.add", "params": {"name": "outer_embed", "expression": "0.5 mm"}},
        {"command": "parameters.add", "params": {"name": "wall_thickness", "expression": "outer_core_r - inner_bore_r", "comment": "Nominal wall between external core and internal bore"}},
        {
            "command": "solid.cylinder",
            "params": {
                "radius": "outer_core_r",
                "height": "adapter_height",
                "operation": "new",
                "name": f"{outer['id'].lower()}-external-core",
                "body_name": "Adapter",
            },
        },
        {
            "command": "solid.hole",
            "params": {
                "position": [0, 0, "adapter_height"],
                "diameter": "2 * inner_bore_r",
                "name": f"{inner['id'].lower()}-internal-bore",
            },
        },
    ]

    add_thread(
        commands,
        prefix=f"internal-{inner['id'].lower()}",
        operation="cut",
        radius_param="inner_bore_r",
        pitch_param="inner_pitch",
        span_param="inner_span",
        width=inner_width,
        depth=inner_depth,
        pitch=inner_pitch,
        depth_param="inner_depth",
        embed_param="inner_embed",
        starts=inner_starts,
        internal=True,
    )
    add_thread(
        commands,
        prefix=f"external-{outer['id'].lower()}",
        operation="join",
        radius_param="outer_core_r",
        pitch_param="outer_pitch",
        span_param="outer_span",
        width=outer_width,
        depth=outer_depth,
        pitch=outer_pitch,
        depth_param="outer_depth",
        embed_param="outer_embed",
        starts=outer_starts,
        internal=False,
    )

    configurations = []
    rules_count = 0
    if args.rules or args.config:
        sizes = load_sizes()
        specs = parse_config_specs(args.config or [])
        default_name = row_name(args.inner, args.outer, args.height)
        commands.append(
            {
                "command": "config.configure",
                "params": {"params": CONFIG_COLUMNS},
            }
        )
        commands.append(
            {
                "command": "config.row",
                "params": {
                    "name": "Default",
                    "rename": default_name,
                    "reply": "short",
                },
            }
        )
        configurations.append(default_name)

        if args.rules:
            nominals = sorted(
                {float(e["nominal_diameter_mm"]) for e in sizes.values()}
            )
            pitches = sorted({float(e["pitch_mm"]) for e in sizes.values()})
            rules = [
                {
                    "id": "limit-inner-d",
                    "name": "valid inner GL designations",
                    "condition": {"type": "always"},
                    "effect": {
                        "type": "allow_parameter_values",
                        "parameter": "inner_d",
                        "expressions": [f"{n:g}" for n in nominals],
                    },
                    "enforce_on_edit": True,
                },
                {
                    "id": "limit-outer-d",
                    "name": "valid outer GL designations",
                    "condition": {"type": "always"},
                    "effect": {
                        "type": "allow_parameter_values",
                        "parameter": "outer_d",
                        "expressions": [f"{n:g}" for n in nominals],
                    },
                    "enforce_on_edit": True,
                },
                {
                    "id": "limit-inner-p",
                    "name": "valid inner pitches",
                    "condition": {"type": "always"},
                    "effect": {
                        "type": "allow_parameter_values",
                        "parameter": "inner_p",
                        "expressions": [f"{p:g}" for p in pitches],
                    },
                    "enforce_on_edit": True,
                },
                {
                    "id": "limit-outer-p",
                    "name": "valid outer pitches",
                    "condition": {"type": "always"},
                    "effect": {
                        "type": "allow_parameter_values",
                        "parameter": "outer_p",
                        "expressions": [f"{p:g}" for p in pitches],
                    },
                    "enforce_on_edit": True,
                },
                {
                    "id": "range-height",
                    "name": "adapter height range",
                    "condition": {"type": "always"},
                    "effect": {
                        "type": "parameter_range",
                        "parameter": "adapter_height",
                        "minimum": "6 mm",
                        "maximum": "100 mm",
                    },
                    "enforce_on_edit": True,
                },
                {
                    "id": "range-wall",
                    "name": "positive adapter wall",
                    "condition": {"type": "always"},
                    "effect": {
                        "type": "parameter_range",
                        "parameter": "wall_thickness",
                        "minimum": "1 mm",
                        "maximum": "200 mm",
                    },
                    "enforce_on_edit": True,
                },
            ] + catalogue_rules(sizes)
            rules_count = len(rules)
            for chunk_start in range(0, len(rules), 64):
                commands.append(
                    {
                        "command": "config.rule",
                        "params": {"rules": rules[chunk_start : chunk_start + 64]},
                    }
                )

        for inner_id, outer_id, height in specs:
            height = height or args.height
            name = row_name(inner_id, outer_id, height)
            if name in configurations:
                continue
            ci = entry(inner_id, "config inner")
            co = entry(outer_id, "config outer")
            ci_dims = require_dimensions(ci, "config inner", "internal")
            co_dims = require_dimensions(co, "config outer", "male")
            pair_wall = (
                midpoint(co_dims["core_diameter_mm"])
                - midpoint(ci_dims["core_diameter_mm"])
            ) / 2
            pair_span = arc_geometry(
                k_for_pitch(float(co["pitch_mm"])) * float(co["pitch_mm"]),
                (
                    midpoint(co_dims["outer_diameter_mm"])
                    - midpoint(co_dims["core_diameter_mm"])
                )
                / 2,
                float(co["pitch_mm"]),
            )["span"]
            if pair_wall < args.min_wall or height <= 2 * pair_span:
                print(
                    f"skipping {name}: wall {pair_wall:.3f} mm or "
                    f"height {height:g} vs thread half-width {pair_span:.3f} "
                    "mm out of range",
                    file=sys.stderr,
                )
                continue
            values = (
                pair_selector_values(ci, co, height)
                if args.rules
                else pair_row_values(ci, co, height)
            )
            commands.append(
                {
                    "command": "config.row",
                    "params": {
                        "name": name,
                        "from": default_name,
                        "values": values,
                        "reply": "short",
                    },
                }
            )
            configurations.append(name)
        commands.append(
            {"command": "config.activate", "params": {"row": default_name}}
        )

    meta = {
        "inner": inner,
        "outer": outer,
        "dimensions": {
            "inner_bore_r": inner_bore_r,
            "inner_groove_root_r": inner_bore_r + inner_depth,
            "inner_pitch": inner_pitch,
            "inner_lead": inner_pitch * inner_starts,
            "inner_width": inner_width,
            "inner_depth": inner_depth,
            "inner_r1": inner_geometry["r1"],
            "inner_r2": inner_geometry["r2"],
            "inner_span": inner_geometry["span"],
            "inner_starts": inner_starts,
            "outer_core_r": outer_core_r,
            "outer_crest_r": outer_core_r + outer_depth,
            "outer_pitch": outer_pitch,
            "outer_lead": outer_pitch * outer_starts,
            "outer_width": outer_width,
            "outer_depth": outer_depth,
            "outer_d2": outer_d2,
            "outer_helix_deg": outer_helix_deg,
            "outer_r1": outer_geometry["r1"],
            "outer_r2": outer_geometry["r2"],
            "outer_span": outer_geometry["span"],
            "outer_starts": outer_starts,
            "wall_thickness": wall,
        },
        "configurations": configurations,
        "config_rules": rules_count,
    }
    return {"commands": commands}, meta


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inner", default="GL36", help="internal/female catalogue id (default GL36)")
    p.add_argument("--outer", default="GL45", help="external/male catalogue id (default GL45)")
    p.add_argument("--height", type=float, default=20.0, help="adapter height in mm")
    p.add_argument("--inner-clearance", type=float, default=0.0, help="extra internal bore radius clearance in mm")
    p.add_argument("--outer-clearance", type=float, default=0.0, help="male bead radial reduction in mm")
    p.add_argument("--inner-starts", type=int, help="override internal thread start count")
    p.add_argument("--outer-starts", type=int, help="override external thread start count")
    p.add_argument("--min-wall", type=float, default=1.5, help="minimum core-to-bore wall in mm")
    p.add_argument(
        "--config",
        action="append",
        metavar="INNER:OUTER[@HEIGHT]",
        help="add a SolidCraft configuration-table row for another size pair "
        "(repeatable); the generated .sc gains a selectable variant per pair",
    )
    p.add_argument(
        "--rules",
        action="store_true",
        help="encode the whole catalogue as configuration rules: rows then "
        "only select inner_d/outer_d (and pitch for GL25), rules drive every "
        "dimension; also adds allow-lists and a height range",
    )
    p.add_argument("--name", help="output base name (default derived from selection)")
    p.add_argument("--script-out", type=Path, help="where to write the generated command JSON")
    p.add_argument("--out-dir", type=Path, default=ROOT, help="directory for .sc/.stl/.3mf outputs")
    p.add_argument("--cli", type=Path, default=DEFAULT_CLI, help="solidcraft-cli executable")
    p.add_argument("--no-build", action="store_true", help="only write the command JSON")
    p.add_argument("--list", action="store_true", help="list selectable catalogue ids")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if args.list:
        for id_, e in sorted(load_sizes().items()):
            forms = []
            if "internal_thread" in e:
                forms.append("internal")
            if "male_thread" in e:
                forms.append("male")
            starts = e.get("starts", 1)
            print(f"{id_:12} {e['designation']:28} P={e['pitch_mm']:g} starts={starts} [{'/'.join(forms)}]")
        return 0

    script, meta = build_script(args)
    inner_id = args.inner.replace("/", "-")
    outer_id = args.outer.replace("/", "-")
    base = args.name or f"DIN168-{inner_id}-in-{outer_id}-out-H{args.height:g}"
    out_dir = args.out_dir.resolve()
    script_path = args.script_out or (ROOT / "tools" / "generated" / f"{base}.json")
    script_path.parent.mkdir(parents=True, exist_ok=True)
    script_path.write_text(json.dumps(script, indent=2))
    print(f"wrote {script_path}")
    print(json.dumps(meta["dimensions"], indent=2))

    if args.no_build:
        return 0

    sc = out_dir / f"{base}.sc"
    stl = out_dir / f"{base}.stl"
    three_mf = out_dir / f"{base}.3mf"
    cmd = [
        str(args.cli),
        "run",
        str(script_path),
        "--out",
        str(stl),
        "--out",
        str(three_mf),
        "--save",
        str(sc),
        "--param-check",
        "warn",
    ]
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        return proc.returncode
    print(f"wrote {sc}")
    print(f"wrote {stl}")
    print(f"wrote {three_mf}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

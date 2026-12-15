"""Propelo's app icon: a three-blade propeller with the wordmark's full stop at its centre.

Writes, for each colourway, the design contract and the spec that the `app-icon-gen` skill builds from:

    python3 design/app-icon/make_specs.py <output folder>

The mark is pure geometry (no tracing, no font, no bitmap): each blade is the polar curve
r = R * cos(pi * phi / 2w) ** k, swirled towards its tip, and written as cubic Beziers.
"""
import json
import math
import pathlib
import sys

INK, CREAM, YELLOW, LAVENDER = "#151515", "#FAF3E6", "#FCF15C", "#BDB6FC"
CX, CY = 515, 492          # a three-blade shape sits low in its box, so the hub is 20 px above the canvas centre
BLADES, R, HALF_WIDTH, K, SWEEP, CURVE, TILT, HUB, DOT = 3, 338, 52, 0.5, 0.7, 1.3, 18, 104, 46


def blade_points(n=14):
    w, pts = math.radians(HALF_WIDTH), []
    for i in range(n + 1):
        phi = -w + 2 * w * i / n
        r = R * max(0.0, math.cos(math.pi * phi / (2 * w))) ** K
        a = phi + SWEEP * (r / R) ** CURVE - math.pi / 2
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def rotate(pts, deg):
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return [(CX + x * c - y * s, CY + x * s + y * c) for x, y in pts]


def blade_path(pts):
    """Catmull-Rom spline through the points as cubic Beziers; starts and ends at the hub centre."""
    q = [pts[0]] + pts + [pts[-1]]
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d + "Z"


def blades_path():
    return "".join(blade_path(rotate(blade_points(), TILT + 360 * b / BLADES)) for b in range(BLADES))


def bounds():
    pts = [p for b in range(BLADES) for p in rotate(blade_points(200), TILT + 360 * b / BLADES)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return {"x": [math.floor(min(xs)), math.ceil(max(xs))], "y": [math.floor(min(ys)), math.ceil(max(ys))]}


def srgb(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return f"extended-srgb:{r:.5f},{g:.5f},{b:.5f},1.00000"


COLOURWAYS = {
    "propelo-icon-yellow": dict(title="PropeloIconYellow", field=YELLOW, mark=INK, dot=YELLOW, direction="organic-blob-mark",
                                look="the yellow of the fit score, ink propeller, the centre dot in the same yellow"),
    "propelo-icon-lavender": dict(title="PropeloIconLavender", field=LAVENDER, mark=INK, dot=LAVENDER, direction="organic-blob-mark",
                                  look="the lavender of the sponsor badge, ink propeller, the centre dot in the same lavender"),
    "propelo-icon-ink": dict(title="PropeloIconInk", field=INK, mark=CREAM, dot=YELLOW, direction="black-stage-mark",
                             look="flat ink, cream propeller, one yellow centre dot"),
}
FLAT = ["fully opaque fill", "crisp boundary", "no stroke", "no opacity", "no shadow", "no glow"]


def design(c):
    b = bounds()
    return {
        "version": "semantic-icon-design/v0.1", "route": "direct-authored-package",
        "app_context": {"app_name": "Propelo", "category": "job search for people working abroad",
                        "job_to_be_done": "find roles that can take you there and move each application forward",
                        "tone": "confident, warm, plain-spoken"},
        "style": {"direction": c["direction"], "svg_convertibility": "high",
                  "style_notes": f"one flat field, one bold organic mark, one dot: {c['look']}"},
        "icon_intent": {"metaphor": "a propeller: the name, and the thing that moves you forward; its centre is the full stop of the wordmark 'propelo.'",
                        "small_size_readability": "three blades and the dot must read at 32x32; the silhouette at 16x16",
                        "must_feel_like": ["in motion", "friendly", "sure of itself"],
                        "must_not_feel_like": ["a fan or ventilation symbol", "a letter", "a warning sign", "a 3D render"]},
        "layering_policy": {"negative_space_strategy": "overlay-fill-layer", "cutouts_are_layers": True,
                            "description": "The centre dot is a separate opaque circle above the hub, not a hole."},
        "canvas": {"size": 1024, "composition_anchor": "center",
                   "subject_scale": {"width_pct": [0.58, 0.64], "height_pct": [0.56, 0.62]},
                   "safe_area": {"x": [102, 922], "y": [102, 922]},
                   "alignment": f"hub at ({CX}, {CY}): 20 px above centre so the three blades sit evenly in the tile"},
        "background": {"type": "solid", "color": c["field"], "gradient_stops": [],
                       "gradient_policy": {"applies": False, "reason": "solid background"},
                       "composer_fill_target": {"solid": srgb(c["field"])}},
        "layers": [
            {"id": "blades", "order": 1, "role": "foreground symbol", "format_target": "svg", "shape_model": "three rotated copies of one filled organic Bezier blade",
             "description": "three swept blades, each a petal that starts at the hub and curls clockwise towards a rounded tip",
             "fill": c["mark"], "bounds": b, "geometry_constraints": FLAT,
             "must_preserve": ["three identical blades 120 degrees apart", "the same clockwise sweep on each", "rounded tips, no points"],
             "must_not_add": ["a fourth blade", "outline", "rim highlight", "bevel", "true cutout"]},
            {"id": "hub", "order": 2, "role": "joins the blades", "format_target": "svg", "shape_model": "circle",
             "description": "a disc in the blade colour that covers where the blades meet", "fill": c["mark"],
             "bounds": {"x": [CX - HUB, CX + HUB], "y": [CY - HUB, CY + HUB]}, "geometry_constraints": FLAT,
             "must_preserve": ["same fill as the blades"], "must_not_add": ["ring", "shadow"]},
            {"id": "centre-dot", "order": 3, "role": "the wordmark's full stop, as an overlay", "format_target": "svg", "shape_model": "circle overlay",
             "description": "an opaque dot placed above the hub", "fill": c["dot"],
             "bounds": {"x": [CX - DOT, CX + DOT], "y": [CY - DOT, CY + DOT]},
             "geometry_constraints": FLAT + ["separate top layer", "no mask", "no clipPath", "no alpha cutout"],
             "must_preserve": ["a plain dot at the exact centre of the hub"], "must_not_add": ["boolean cutout", "transparent hole", "glow"]}],
        "conversion_constraints": {"target_layer_count": "3 foreground layers on one solid field", "svg_first": True,
                                   "allowed_svg_primitives": ["filled path", "circle", "rect"],
                                   "forbidden_in_svg_assets": ["text", "image", "filter", "clipPath", "mask", "stroke", "opacity", "shadow", "glow", "bevel", "blur", "boolean hole"]},
    }


def spec(slug, c):
    return {
        "name": c["title"], "target_platforms": ["Web", "Android", "iOS", "Chrome extension"], "deliverable_type": "source-package",
        "source_reference": "brief: an original mark for Propelo; no P and no pink needed; colours from the brand palette",
        "brief": f"Propelo's app icon: a three-blade propeller with the wordmark's full stop at its centre. {c['look']}. Flat base layers only; each platform adds its own mask and material.",
        "semantic_review": {"status": "exact-enough", "identity_risk": "low", "route": "semantic-svg",
                            "basis": "an original mark drawn from a formula in this file; no reference image, no existing brand mark, no font",
                            "notes": "Direct semantic authoring from design.json. The owner still chooses the colourway."},
        "source_analysis": {
            "fidelity_target": "three identical swept blades around a hub with a centre dot, bold enough to read at 32 px",
            "identity_risk": "low", "route": "semantic-svg",
            "must_preserve": ["three blades 120 degrees apart with the same clockwise sweep", "rounded blade tips", "centre dot exactly on the hub", "whole mark inside the middle 80% of the canvas"],
            "must_not_add": ["bevel, glow, shadow, shine or any glass effect", "outline or stroke", "a rounded tile mask in the source layers", "text or a letter"],
            "components": [
                {"id": "blades", "layer": "blades", "format": "svg", "spec_constraints": ["three closed subpaths of 14 cubic segments each", "one flat fill"]},
                {"id": "hub", "layer": "hub", "format": "svg", "spec_constraints": [f"one circle, radius {HUB}", "same fill as the blades"]},
                {"id": "centre-dot", "layer": "centre dot", "format": "svg", "spec_constraints": [f"one circle, radius {DOT}", "opaque overlay, not a hole"]}],
            "acceptance_checks": ["reads as a propeller at 1024 and at 32 px", "the centre dot is visible at 32 px", "nothing touches the edge of a circular mask"]},
        "fill": {"solid": srgb(c["field"])},
        "layers": [
            {"name": "background", "svg": f'<rect width="1024" height="1024" fill="{c["field"]}"/>', "composer": {"include": False}},
            {"name": "blades", "svg": f'<path d="{blades_path()}" fill="{c["mark"]}"/>', "composer": {"format": "svg", "reason": "flat geometry stays editable"}},
            {"name": "hub", "svg": f'<circle cx="{CX}" cy="{CY}" r="{HUB}" fill="{c["mark"]}"/>', "composer": {"format": "svg", "reason": "flat circle stays editable"}},
            {"name": "centre dot", "svg": f'<circle cx="{CX}" cy="{CY}" r="{DOT}" fill="{c["dot"]}"/>', "composer": {"format": "svg", "reason": "flat circle stays editable"}}]}


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1])
    for slug, c in COLOURWAYS.items():
        work = out / slug / "tmp" / "work"
        work.mkdir(parents=True, exist_ok=True)
        (work / "design.json").write_text(json.dumps(design(c), indent=2))
        (work / "spec.json").write_text(json.dumps(spec(slug, c), indent=2))
        print(slug, bounds(), "furthest point from the canvas centre:", round(R + math.hypot(CX - 512, CY - 512)))

"""Write one spec per candidate for the app-icon-gen skill. The "p" is Propelo's own glyph, taken from
website/assets/favicon.svg (project-local); the full stop is the one that ends the wordmark "propelo."."""
import json, pathlib, shutil, sys
OUT = pathlib.Path(sys.argv[1]); FAV = pathlib.Path(__file__).resolve().parents[2] / "website" / "assets" / "favicon.svg"
P = "M33 34h10v4.6c3-3.6 7.2-5.6 12.2-5.6 9.6 0 16.8 7.6 16.8 17.6S64.8 68.2 55.2 68.2c-5 0-9.2-2-12.2-5.4V82H33zm21 25.4c5 0 8.6-3.8 8.6-8.8s-3.6-8.8-8.6-8.8-8.6 3.8-8.6 8.8 3.6 8.8 8.6 8.8z"
SCALE = 10.2                              # favicon units (100 box) to the 1024 canvas
DOT_R, DOT_CX, DOT_CY = 5.9, 83.4, 62.3   # in favicon units: sits on the baseline, one stem-width right of the bowl
X0, X1, Y0, Y1 = 33, DOT_CX + DOT_R, 33, 82
TX, TY = 512 + 8 - (X0 + X1) / 2 * SCALE, 512 + 14 - (Y0 + Y1) / 2 * SCALE   # nudged right and down: the bowl carries the weight, so the box centre looks high
def mark(fill): return f'<path transform="translate({TX:.1f} {TY:.1f}) scale({SCALE})" d="{P}" fill="{fill}"/>'
def dot(fill): return f'<circle cx="{TX + DOT_CX * SCALE:.1f}" cy="{TY + DOT_CY * SCALE:.1f}" r="{DOT_R * SCALE:.1f}" fill="{fill}"/>'
CANDS = {
  "propelo-icon-pink": dict(title="PropeloIconPink", bg='<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FF9CC9"/><stop offset="1" stop-color="#FF72AF"/></linearGradient></defs><rect width="1024" height="1024" fill="url(#bg)"/>',
        p="#151515", d="#FFFAF0", look="brand pink field (one hue, lighter at the top), ink p, cream full stop"),
  "propelo-icon-ink": dict(title="PropeloIconInk", bg='<rect width="1024" height="1024" fill="#151515"/>', p="#FAF3E6", d="#FF85BA", look="flat ink field, cream p, brand pink full stop"),
  "propelo-icon-paper": dict(title="PropeloIconPaper", bg='<rect width="1024" height="1024" fill="#FAF3E6"/>', p="#151515", d="#FF85BA", look="flat cream page field, ink p, brand pink full stop"),
}
for slug, c in CANDS.items():
    d = OUT / slug; (d / "tmp" / "work").mkdir(parents=True, exist_ok=True)
    shutil.copy(FAV, d / f"{slug}.origin.svg")
    spec = {
      "name": c["title"],
      "target_platforms": ["Web", "Android", "iOS", "Chrome extension"],
      "deliverable_type": "source-package",
      "source_reference": "website/assets/favicon.svg in the Propelo repository (the current icon: ink p on a pink tile) and the wordmark 'propelo.' used on every page",
      "brief": f"Propelo's app icon: the p from the current icon with the full stop that ends the wordmark. {c['look']}. Flat base layers only; platforms add their own mask and material.",
      "semantic_review": {
        "status": "exact-enough", "identity_risk": "medium", "route": "semantic-svg",
        "basis": "the p is the project's own vector path, placed with one uniform scale and no redrawing; the full stop is a new circle taken from the wordmark, so the owner has to accept the new lockup",
        "notes": "No tracing and no bitmap. The p path is copied unchanged from the project-local favicon. Needs the owner's acceptance because it changes the brand's icon."},
      "source_analysis": {
        "fidelity_target": "keep Propelo's p exactly and add the wordmark's full stop on its baseline",
        "identity_risk": "medium", "route": "semantic-svg",
        "must_preserve": ["the p glyph outline from the current icon, unchanged", "open round counter of the p", "full stop sitting on the baseline of the bowl, to the right of it", "mark inside the middle 80% of the canvas so a round Android mask never cuts it"],
        "must_not_add": ["bevel, glow, shadow, shine or any glass effect in the layers", "rounded tile mask or border in the source layers", "a second letter or any text", "a different typeface for the p"],
        "components": [
          {"id": "p", "layer": "p", "format": "svg", "source_vector": "website/assets/favicon.svg", "source_provenance": "project-local",
           "alignment_basis": f"uniform scale {SCALE} from the 100-unit favicon box; p plus full stop centred on the 1024 canvas, then moved 8 right and 14 down for optical balance", "spec_constraints": ["single compound path with one counter", "one flat fill"]},
          {"id": "full-stop", "layer": "full stop", "format": "svg", "spec_constraints": [f"one circle, radius {DOT_R * SCALE:.1f}, a little wider than the p's stem", "bottom edge on the bowl's baseline", "one flat fill"]}],
        "acceptance_checks": ["the p reads as the same letter as the current icon at 1024 and at 32 px", "the full stop is still visible at 48 px", "nothing touches the edge of a circular mask"]},
      "layers": [
        {"name": "background", "svg": c["bg"], "composer": {"include": False}},
        {"name": "p", "svg": mark(c["p"]), "composer": {"format": "svg", "reason": "flat owned glyph stays editable"}},
        {"name": "full stop", "svg": dot(c["d"]), "composer": {"format": "svg", "reason": "flat circle stays editable"}}]}
    (d / "tmp" / "work" / "spec.json").write_text(json.dumps(spec, indent=2))
    print(slug, f"translate({TX:.1f} {TY:.1f})")

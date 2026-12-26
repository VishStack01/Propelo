"""Print screenshots into a build log as small JPEGs (base64), so they can be looked at from the log alone.   python print_shots.py <folder>"""
import base64, io, sys
from pathlib import Path

from PIL import Image

for f in sorted(Path(sys.argv[1]).glob("*.png")):
    try: im = Image.open(f).convert("RGB")
    except Exception as e: print("SHOT-SKIP", f.name, e); continue  # noqa: BLE001
    im.thumbnail((1000, 760)); b = io.BytesIO(); im.save(b, "JPEG", quality=55); t = base64.b64encode(b.getvalue()).decode()
    print("SHOT-BEGIN", f.stem)
    for i in range(0, len(t), 4000): print("SHOT", t[i:i + 4000])
    print("SHOT-END", f.stem, flush=True)

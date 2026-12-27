"""Build the runtime into a ready-to-run folder and put it where the desktop shell's bundler looks for it.

    python desktop/build_runtime.py        (needs: pip install pyinstaller keyring pypdf sherpa-onnx)

Writes desktop/src-tauri/runtime/: the program propelo-runtime[.exe] and, beside it, the folder of files it needs.

It is a folder, not one self-unpacking file, on purpose. A single file unpacks itself into a temporary folder on
every start, and the system checks those fresh copies each time: measured on the build machines, that made the
runtime take 6.6 s to start on Windows the first time and 36 s on an Intel Mac every time.

For a signed macOS release set PROPELO_CODESIGN_IDENTITY to the Developer ID name, so every file in the folder is
signed as it is collected (not yet exercised: see docs/desktop/release-checklist.md).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "desktop" / "src-tauri" / "runtime"


def copy_plain(src: Path, dest: Path) -> tuple[int, int]:
    """Copy a folder with no links in it: a link to a file becomes the file, a link to a folder is left out.

    The app bundler copies files one by one, so links would not survive it anyway; doing it here keeps the result
    the same on every system and makes what is shipped exactly what was tested.
    """
    files = size = 0
    for cur, dirs, names in os.walk(src, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(cur) / d).is_symlink()]
        target = dest / Path(cur).relative_to(src)
        target.mkdir(parents=True, exist_ok=True)
        for n in names:
            f = Path(cur) / n
            if f.is_symlink() and not f.is_file():
                continue                                    # a link to a folder, or a broken link
            shutil.copy2(f, target / n, follow_symlinks=True)
            files += 1
            size += (target / n).stat().st_size
    return files, size


def slim_speech(out: Path) -> int:
    """The speech engine comes with parts nothing here opens, and with its largest library twice. Which of the two is
    opened differs: PyInstaller points a Mac program at the top folder, and leaves the others looking beside themselves."""
    inner, saved = out / "_internal" / "sherpa_onnx" / "lib", 0
    twice = [f for f in (out / "_internal").glob("*onnxruntime*") if (inner / f.name).exists()]
    spare = [inner / f.name for f in twice] if sys.platform == "darwin" else twice
    for f in {*spare, *(out / "_internal").rglob("*sherpa-onnx-c*-api*")}:
        saved += f.stat().st_size
        f.unlink()
    return saved


def mail_clients(env=os.environ, file: Path = ROOT / "propelo" / "data" / "mail_clients.json") -> list[str]:
    """Put Propelo's registrations with Google and Microsoft in the build, when the release has them. Returns which."""
    doc = json.loads(file.read_text(encoding="utf-8"))
    for kind in ("google", "microsoft"):
        if cid := env.get(f"PROPELO_{kind.upper()}_CLIENT_ID", "").strip():
            doc[kind] = {"id": cid, "secret": env.get(f"PROPELO_{kind.upper()}_CLIENT_SECRET", "").strip()}
    if any(doc[k]["id"] for k in ("google", "microsoft")):
        file.write_text(json.dumps(doc), encoding="utf-8")
    return [k for k in ("google", "microsoft") if doc[k]["id"]]


def main() -> int:
    print("email can be connected with:", ", ".join(mail_clients()) or "nobody yet")
    work = ROOT / "desktop" / ".pyi"
    cmd = [sys.executable, "-m", "PyInstaller", "--onedir", "--clean", "--noconfirm", "--name", "propelo-runtime",
           "--collect-submodules", "keyring", "--copy-metadata", "keyring",
           # The runtime is the standard library, keyring, pypdf (to read a resume), sherpa-onnx (speech to text on this
           # computer; its models are downloaded later, when the person asks) and Propelo's own rules with their data files. Keep the server and everything it needs out of it.
           "--add-data", f"{ROOT / 'propelo' / 'data'}{os.pathsep}propelo/data",
           "--exclude-module", "propelo.cloud", "--exclude-module", "fastapi", "--exclude-module", "uvicorn", "--exclude-module", "playwright",
           "--exclude-module", "tkinter", "--exclude-module", "pytest",
           # pypdf can use these for pictures and locked files. Reading text needs neither, and they are large.
           "--exclude-module", "PIL", "--exclude-module", "numpy", "--exclude-module", "psycopg", "--exclude-module", "lxml", "--exclude-module", "pandas",
           "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work),
           "--paths", str(ROOT)]
    identity = os.environ.get("PROPELO_CODESIGN_IDENTITY", "")
    if sys.platform == "darwin" and identity:
        cmd += ["--codesign-identity", identity]
    subprocess.run(cmd + [str(ROOT / "desktop" / "runtime_entry.py")], check=True, cwd=ROOT)
    if OUT.exists():
        shutil.rmtree(OUT)
    files, size = copy_plain(work / "dist" / "propelo-runtime", OUT)
    size -= slim_speech(OUT)
    exe = OUT / ("propelo-runtime.exe" if sys.platform == "win32" else "propelo-runtime")
    if not exe.is_file():
        print(f"the runtime program is missing from {OUT}", file=sys.stderr)
        return 1
    print(f"{OUT}: {files} files, {size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Build the runtime into one program and put it where the desktop shell's bundler looks for it.

    python desktop/build_runtime.py        (needs: pip install pyinstaller keyring)

Writes desktop/src-tauri/binaries/propelo-runtime-<target triple>[.exe].
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "desktop" / "src-tauri" / "binaries"


def triple() -> str:
    out = subprocess.run(["rustc", "-vV"], capture_output=True, text=True, check=True).stdout
    return next(line.split(": ", 1)[1].strip() for line in out.splitlines() if line.startswith("host: "))


def main() -> int:
    work = ROOT / "desktop" / ".pyi"
    subprocess.run([sys.executable, "-m", "PyInstaller", "--onefile", "--clean", "--noconfirm", "--name", "propelo-runtime",
                    "--collect-submodules", "keyring", "--copy-metadata", "keyring",
                    # The runtime is the standard library, keyring and propelo.llm. Keep the rest of Propelo out of it.
                    "--exclude-module", "propelo.cloud", "--exclude-module", "fastapi", "--exclude-module", "uvicorn", "--exclude-module", "playwright",
                    "--exclude-module", "tkinter", "--exclude-module", "pytest",
                    "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work),
                    "--paths", str(ROOT), str(ROOT / "desktop" / "runtime_entry.py")], check=True, cwd=ROOT)
    exe = ".exe" if sys.platform == "win32" else ""
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"propelo-runtime-{triple()}{exe}"
    shutil.copy2(work / "dist" / f"propelo-runtime{exe}", dest)
    print(f"{dest} ({dest.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

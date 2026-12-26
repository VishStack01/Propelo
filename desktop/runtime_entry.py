"""What the packaged runtime runs. PyInstaller builds this into the `propelo-runtime` program inside the app."""
import sys

from propelo.desktop.runtime import main

if __name__ == "__main__":
    sys.exit(main())

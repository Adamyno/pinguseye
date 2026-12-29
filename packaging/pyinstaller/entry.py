"""PyInstaller belépési pont (nem relatív importtal)."""
import sys

from pinuseye.gui.app import main

if __name__ == "__main__":
    sys.exit(main())

"""Build a single-file CLI from the same sources as the wheel."""

import runpy
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "veilspan"


def build(destination: Path) -> Path:
    version = runpy.run_path(str(PACKAGE / "_version.py"))["__version__"]
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"veilspan-{version}.pyz"
    with ZipFile(target, "w") as archive:
        # Fixed timestamps and permissions keep identical builds byte-for-byte stable.
        def write(name: str, content: str) -> None:
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content, ZIP_DEFLATED, compresslevel=9)

        write("__main__.py", "from veilspan.__main__ import main\nmain()\n")
        for path in sorted(PACKAGE.glob("*.py")):
            write(f"veilspan/{path.name}", path.read_text(encoding="utf-8"))
        for name in ("LICENSE", "NOTICE"):
            write(name, (ROOT / name).read_text(encoding="utf-8"))
    return target


if __name__ == "__main__":
    print(build(ROOT / "dist"))

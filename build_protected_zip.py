"""Build the portable Python CLI using only the standard library."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
MODULES = ("protected_zip", "deflate_trace", "extra_distance", "representation_code", "zip_tail")


def main():
    path = ROOT / "downloads/protected-zip.pyz"
    with ZipFile(path, "w") as archive:
        archive.writestr(ZipInfo("__main__.py"), "from protected_zip import main\nmain()\n")
        for module in MODULES:
            name = module + ".py"
            archive.writestr(ZipInfo(name), (ROOT / name).read_bytes())


if __name__ == "__main__":
    main()

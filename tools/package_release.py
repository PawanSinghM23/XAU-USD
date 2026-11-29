"""Package the verified release inventory; never recursively collect operator files."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools.verify_release import verify


def package(root, destination):
    verify(root)
    files = json.loads((root / "RELEASE-MANIFEST.json").read_bytes())["files"]
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / "XAUUSD_COMPLETE_TRADING_BOT_FINAL.zip"
    with ZipFile(archive, "x") as out:
        for name in sorted([*files, "RELEASE-MANIFEST.json"]):
            content = (root / name).read_bytes()
            if name in files and hashlib.sha256(content).hexdigest() != files[name]:
                raise ValueError(f"Changed release file: {name}")
            out.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED, compresslevel=9)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(package(Path(__file__).resolve().parents[1], parser.parse_args().destination))

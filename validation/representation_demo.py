"""Exercise the public CLI across damage that prevents an ordinary ZIP reader from opening."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

from representation_study import HERE, sha
from representation_code import flip_bits


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument("--zlib")
    ap.add_argument("--seven", default="7z")
    ap.add_argument("--unzip", default="unzip")
    args = ap.parse_args()
    source = (args.cache / "template.docx").resolve()
    raw = source.read_bytes()
    digest = json.loads((HERE / "representation-sources.json").read_text())["template.docx"]["sha256"]
    assert sha(raw) == digest
    command = [sys.executable, str(HERE.parent / "protected_zip.py")]
    options = ["--zlib", args.zlib] if args.zlib else []
    with tempfile.TemporaryDirectory() as temporary:
        tmp = Path(temporary)
        protected, damaged, fixed = [tmp / f"{name}.docx" for name in ("enrolled", "damaged", "fixed")]
        cli = subprocess.run(command + ["enroll", str(source), str(protected), "--whole-file", "--tails-only"]
                             + options, capture_output=True, text=True, check=True)
        info = json.loads(cli.stdout)
        original = protected.read_bytes()
        with ZipFile(protected) as archive:
            directory = archive.start_dir
        end_record = original.rindex(b"PK\x05\x06")
        assert original[directory:directory+4] == b"PK\x01\x02"
        mask = (8*directory, 8*end_record)
        damaged.write_bytes(flip_bits(original, mask))
        try:
            with ZipFile(damaged) as archive:
                archive.infolist()
        except BadZipFile as exc:
            diagnosis = str(exc)
        else:
            raise AssertionError("damaged ZIP unexpectedly opened")
        subprocess.run(command + ["correct", str(damaged), str(fixed), "--whole-file"], check=True)
        assert fixed.read_bytes() == original and len(raw) == len(original)
        readers = {}
        for label, test in (("7-Zip", [args.seven, "t", str(fixed)]),
                            ("Info-ZIP", [args.unzip, "-t", str(fixed)])):
            result = subprocess.run(test, capture_output=True, check=True)
            readers[label] = result.returncode
        # The scorer alone has the old input and expected proof-of-enrollment digest.
        with ZipFile(BytesIO(raw)) as before, ZipFile(fixed) as after:
            assert all(before.read(a) == after.read(b) for a, b in
                       zip(before.infolist(), after.infolist(), strict=True))
        report = dict(bytes=len(raw), upstream_sha256=sha(raw), enrolled_sha256=sha(original),
                      damaged_sha256=sha(damaged.read_bytes()), repaired_sha256=sha(fixed.read_bytes()),
                      encoded_changes=len(info["changed_bits"]), damage=mask,
                      damaged_reader_diagnosis=diagnosis, compatibility_exit_codes=readers)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

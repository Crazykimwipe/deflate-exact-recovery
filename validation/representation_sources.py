"""Fetch the four fixed, public archive fixtures. Never extract or execute package code."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile


def get(url):
    with urlopen(url, timeout=45) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    folder = parser.parse_args().cache
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for project, version, member, name in (
        ("pip", "24.0", None, "pip.whl"),
        ("python-docx", "1.1.2", "docx/templates/default.docx", "template.docx"),
        ("python-pptx", "1.0.2", "pptx/templates/default.pptx", "template.pptx"),
    ):
        release = json.loads(get(f"https://pypi.org/pypi/{project}/{version}/json"))
        wheel, = [r for r in release["urls"] if r["filename"].endswith("none-any.whl")]
        data = get(wheel["url"])
        digest = hashlib.sha256(data).hexdigest()
        if digest != wheel["digests"]["sha256"]:
            raise ValueError("upstream wheel digest mismatch")
        if member:
            with ZipFile(BytesIO(data)) as package:
                data = package.read(member)
        manifest[name] = dict(url=wheel["url"], release_sha256=digest, member=member,
                              sha256=hashlib.sha256(data).hexdigest())
        (folder / name).write_bytes(data)
    url = ("https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/"
           "3.14.0/commons-lang3-3.14.0.jar")
    data = get(url)
    if hashlib.sha1(data).hexdigest() != get(url + ".sha1").decode().split()[0]:
        raise ValueError("upstream Maven digest mismatch")
    manifest["lang.jar"] = dict(url=url, sha256=hashlib.sha256(data).hexdigest())
    (folder / "lang.jar").write_bytes(data)
    (folder / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

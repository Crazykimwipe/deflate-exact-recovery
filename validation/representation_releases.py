"""Fetch the preregistered 24 public release archives from PyPI and Maven Central."""
import argparse
import hashlib
import json
from pathlib import Path
from representation_sources import get

WHEELS = [
    ("packaging", "24.0"), ("six", "1.16.0"), ("idna", "3.7"), ("certifi", "2024.2.2"),
    ("charset-normalizer", "3.3.2"), ("urllib3", "2.2.1"), ("requests", "2.31.0"),
    ("attrs", "23.2.0"), ("click", "8.1.7"), ("Jinja2", "3.1.3"),
    ("itsdangerous", "2.2.0"), ("pyparsing", "3.1.2")]
JARS = [
    ("commons-io", "commons-io", "2.15.1"), ("commons-codec", "commons-codec", "1.16.1"),
    ("org.apache.commons", "commons-compress", "1.26.1"), ("org.apache.commons", "commons-csv", "1.10.0"),
    ("org.slf4j", "slf4j-api", "2.0.12"), ("org.slf4j", "slf4j-nop", "2.0.12"),
    ("org.junit.jupiter", "junit-jupiter-api", "5.10.2"), ("org.opentest4j", "opentest4j", "1.3.0"),
    ("com.google.code.gson", "gson", "2.10.1"), ("org.hamcrest", "hamcrest", "2.2"),
    ("org.apiguardian", "apiguardian-api", "1.1.2"), ("org.reactivestreams", "reactive-streams", "1.0.4")]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    folder = ap.parse_args().cache
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {}
    total = 0
    for project, version in WHEELS:
        release = json.loads(get(f"https://pypi.org/pypi/{project}/{version}/json"))
        wheel, = [r for r in release["urls"] if r["filename"].endswith("none-any.whl")]
        data = get(wheel["url"])
        digest = hashlib.sha256(data).hexdigest()
        assert digest == wheel["digests"]["sha256"]
        name = wheel["filename"]
        manifest[name] = dict(url=wheel["url"], sha256=digest)
        total += len(data)
        assert total <= 250 << 20
        (folder / name).write_bytes(data)
    for group, project, version in JARS:
        name = f"{project}-{version}.jar"
        url = f"https://repo.maven.apache.org/maven2/{group.replace('.', '/')}/{project}/{version}/{name}"
        data = get(url)
        assert hashlib.sha1(data).hexdigest() == get(url + ".sha1").decode().split()[0]
        manifest[name] = dict(url=url, sha256=hashlib.sha256(data).hexdigest())
        total += len(data)
        assert total <= 250 << 20
        (folder / name).write_bytes(data)
    (folder / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print(len(manifest), total)


if __name__ == "__main__":
    main()

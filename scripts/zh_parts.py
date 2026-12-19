"""Produce only the signed app components for the GitHub packaging job."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import subprocess as sp
import tarfile


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def anonymize(entry):
    entry.uid = entry.gid = 0
    entry.uname = entry.gname = ""
    return entry


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("upstream_dmg", type=Path)
    args = p.parse_args()
    root = args.work.resolve()
    stage = root / "image-root"
    app = stage / "Freefall.app"
    commit = (root / "products/commit").read_text().strip()
    if commit != sp.check_output(["git", "rev-parse", "HEAD"], text=True).strip():
        raise SystemExit("Wrong source commit")
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if info["FreefallChannel"] != "davidqiangzi/freefall":
        raise SystemExit("Wrong channel")
    tag = "zh-v" + info["CFBundleShortVersionString"]
    sp.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    details = sp.check_output(["codesign", "-dvvv", app], stderr=sp.STDOUT, text=True)
    cdhash = re.search(r"^CDHash=([a-f0-9]{40})$", details, re.M)[1]
    contents = app / "Contents"
    res = contents / "Resources"
    pkg, = (res / "brain/python/lib").glob("python*/site-packages/freefall")
    cache, = (pkg / "__pycache__").glob("update.*.pyc")
    files = [contents / "Info.plist", contents / "PkgInfo", contents / "_CodeSignature/CodeResources",
             contents / "MacOS/Freefall", res / "LICENSE.txt", res / "model_picks.json",
             res / "zh-Hans.lproj/InfoPlist.strings", res / "Freefall_FreefallCore.bundle/zh-Hans.lproj/Localizable.strings",
             pkg / "update.py", pkg / "update_keys.json", cache, stage / "安装说明.txt", stage / "LICENSE.txt"]
    archive = root / (tag + "-signed-parts.tar.xz")
    with tarfile.open(archive, "x:xz", format=tarfile.GNU_FORMAT) as out:
        for f in files:
            if not f.is_file() or f.resolve() != f or str(Path.home()).encode() in f.read_bytes():
                raise SystemExit(f"Check file {f.name}")
            out.add(f, arcname=str(f.relative_to(stage)), filter=anonymize)
    print(json.dumps(dict(tag=tag, commit=commit, upstream=digest(args.upstream_dmg), parts=digest(archive),
                          binary=digest(contents / "MacOS/Freefall"), cdhash=cdhash), indent=2))


if __name__ == "__main__":
    main()

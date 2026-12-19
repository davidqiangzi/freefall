"""Verify and unpack a GitHub macOS build into a private release directory (Python 3.13)."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import zipfile

REPO = "davidqiangzi/freefall"
ROOT = Path(__file__).resolve().parents[1]


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def api(path):
    return subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/{path}"], cwd=ROOT)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_id", type=int)
    p.add_argument("work", type=Path)
    args = p.parse_args()
    work = args.work.resolve(strict=True)
    require(work.is_dir() and not work.stat().st_mode & 0o077, "Use a private work directory")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    prefix = f"runs/{args.run_id}"
    run = json.loads(api(prefix))
    require(run["conclusion"] == "success" and run["head_sha"] == commit
            and run["head_repository"]["full_name"] == REPO and run["head_branch"] == "codex/macos-zh-hans"
            and run["path"] == ".github/workflows/zh-hans.yml" and run["event"] in ("push", "workflow_dispatch"),
            "Expected a successful zh-hans workflow run at HEAD")
    artifact, = json.loads(api(prefix + "/artifacts"))["artifacts"]
    require(artifact["name"] == "Freefall-zh-arm64" and not artifact["expired"], "Missing build")
    data = api(f"artifacts/{int(artifact['id'])}/zip")
    require(artifact["digest"] == "sha256:" + hashlib.sha256(data).hexdigest(), "ZIP digest mismatch")
    output = work / "products"
    require(not output.exists(), "Refusing to overwrite products")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        archive = Path(tmp) / "ci.zip"
        archive.write_bytes(data)
        with zipfile.ZipFile(archive) as z:
            name, = z.namelist()
            require(name == "Freefall-zh-arm64.tar.gz", "Unexpected ZIP content")
            with z.open(name) as payload, tarfile.open(fileobj=payload, mode="r:gz") as t:
                for member in t:
                    require((member.isdir() or member.isfile()) and
                            (member.name in ("commit", "FreefallApp", "Freefall_FreefallCore.bundle")
                             or member.name.startswith("Freefall_FreefallCore.bundle/")), "Unexpected file")
                products = Path(tmp) / "build"
                t.extractall(products, filter="data")
        require((products / "commit").read_text().strip() == commit, "Wrong source commit")
        subprocess.run(["lipo", "-verify_arch", "arm64", products / "FreefallApp"], check=True)
        products.rename(output)
    print("Verified", commit, artifact["digest"])


if __name__ == "__main__":
    main()

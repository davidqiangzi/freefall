"""Sign the draft DMG digest after cross-checking a reviewed zh-image job. No upload."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_zh import require, sha  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from freefall import update  # noqa: E402

REPO = "davidqiangzi/freefall"


def api(route):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{route}"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("run_id", type=int)
    args = parser.parse_args()
    root = args.work.resolve()
    os.umask(0o077)
    cfg = json.loads((ROOT / "releases/build-zh.json").read_text())
    tag = cfg["tag"]
    commit = (root / "products/commit").read_text().strip()
    require(cfg["commit"] == commit and sha(root / (tag + "-signed-parts.tar.xz")) == cfg["parts"],
            "Wrong source or signed components")
    run = api(f"actions/runs/{args.run_id}")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(run["path"] == ".github/workflows/zh-image.yml" and run["conclusion"] == "success"
            and run["head_sha"] == head and run["head_repository"]["full_name"] == REPO
            and run["head_branch"] == "codex/macos-zh-hans" and run["event"] == "push", "Wrong packaging run")
    release, = [r for r in api("releases?per_page=100") if r["tag_name"] == tag]
    require(release["draft"] and not release["prerelease"] and release["target_commitish"] == commit, "Wrong draft")
    asset, = [a for a in release["assets"] if a["name"] == update.ZH_ASSET and a["state"] == "uploaded"]
    digest = asset["digest"].removeprefix("sha256:")
    log = subprocess.check_output(["gh", "run", "view", str(args.run_id), "-R", REPO, "--log"], text=True)
    require(log.count("CDHash=" + cfg["cdhash"]) >= 2 and digest + "  " + update.ZH_ASSET in log
            and "Image size " + str(asset["size"]) in log and "is VALID" in log, "Image failed verification")
    local = root / "release"
    raw = (local / update.MANIFEST_NAME).read_bytes()
    update.verify_signature(raw, (local / update.SIGNATURE_NAME).read_bytes(), update.load_keys())
    data = json.loads(raw)
    require(data["tag"] == tag and data["notes_url"] == f"https://github.com/{REPO}/releases/tag/{tag}",
            "Wrong local version")
    data["published"] = datetime.now(timezone.utc).isoformat()
    data["assets"]["macos-arm64"].update(size=asset["size"], sha256=digest)
    raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    require(update.parse_manifest(raw).assets["macos-arm64"].name == asset["name"], "Wrong app")
    priv = Path.home() / "Library/Application Support/Freefall-Release/manifest.ed25519"
    require(priv.is_file() and not priv.is_symlink() and not priv.stat().st_mode & 0o077, "Check signing key")
    key = Ed25519PrivateKey.from_private_bytes(priv.read_bytes())
    require(key.public_key().public_bytes_raw() in update.load_keys(), "Wrong signing key")
    sig = base64.b64encode(key.sign(raw)) + b"\n"
    update.verify_signature(raw, sig, update.load_keys())
    out = root / "cloud"
    out.mkdir()
    (out / update.MANIFEST_NAME).write_bytes(raw)
    (out / update.SIGNATURE_NAME).write_bytes(sig)
    sums = {asset["name"]: digest, update.MANIFEST_NAME: hashlib.sha256(raw).hexdigest(),
            update.SIGNATURE_NAME: hashlib.sha256(sig).hexdigest()}
    (out / "SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k, v in sums.items()))
    print("Verified draft", tag, digest, out)


if __name__ == "__main__":
    main()

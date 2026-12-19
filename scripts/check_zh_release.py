"""Verify a release or draft against a tested local DMG, its signing key and source commit."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from freefall import update  # noqa: E402


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--cloud", action="store_true", help="Compare Actions DMG to signed cloud manifest")
    args = p.parse_args()
    root = args.work.resolve(strict=True)
    commit = (root / "products/commit").read_text().strip()
    src = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if args.cloud:
        cfg = json.loads((ROOT / "releases/build-zh.json").read_text())
        require(cfg["commit"] == commit, "Unexpected packaging source revision")
        subprocess.run(["git", "merge-base", "--is-ancestor", commit, src], check=True, cwd=ROOT)
        subprocess.run(["git", "diff", "--quiet", commit, src, "--", "src/freefall", "app/Sources",
                        "app/Resources", "app/Package.swift"], check=True, cwd=ROOT)
    else:
        require(commit == src, "Wrong source revision")
    info = plistlib.loads((ROOT / "app/Resources/Freefall-Info.plist").read_bytes())
    version = info["CFBundleShortVersionString"]
    tag = "zh-v" + version
    repo = "davidqiangzi/freefall"
    require(info["FreefallChannel"] == update.FEED_REPO == repo, "Wrong channel")
    out = root / ("cloud" if args.cloud else "release")
    paths = [out / n for n in (update.ZH_ASSET, update.MANIFEST_NAME, update.SIGNATURE_NAME, "SHA256SUMS")]
    dmg, manifest, signature, sums = paths
    local = paths[1:] if args.cloud else paths
    require(all(f.is_file() and not f.is_symlink() for f in local), "Missing or linked asset")
    raw = manifest.read_bytes()
    update.verify_signature(raw, signature.read_bytes(), update.load_keys())
    data = update.parse_manifest(raw)
    asset = data.assets["macos-arm64"]
    require(data.tag == tag and data.notes_url == f"{update.Feed().releases_page}/tag/{tag}"
            and asset.name == dmg.name,
            "Mismatch in signed manifest")
    if not args.cloud:
        require(asset.size == dmg.stat().st_size and asset.sha256 == sha(dmg), "Wrong local DMG")
    expected = {f.name: sha(f) for f in paths[1:]}
    expected[dmg.name] = asset.sha256
    require(sums.read_text() == "".join(f"{expected[f.name]}  {f.name}\n" for f in paths[:3]), "Invalid checksums")
    releases = json.loads(subprocess.check_output(["gh", "api", f"repos/{repo}/releases?per_page=100"]))
    release, = [r for r in releases if r["tag_name"] == tag]
    require(not release["prerelease"] and release["target_commitish"] == commit, "Wrong target")
    remote = release["assets"]
    require(any(a["name"] == dmg.name and a["size"] == asset.size for a in remote), "Unexpected DMG size")
    require(len(remote) == len(paths) and all(a["state"] == "uploaded" for a in remote)
            and {a["name"]: a.get("digest") for a in remote} == {k: "sha256:" + v for k, v in expected.items()},
            "Unexpected, incomplete or inconsistent GitHub attachments")
    print("Verified", tag, commit, "draft" if release["draft"] else "published", release["id"])


if __name__ == "__main__":
    main()

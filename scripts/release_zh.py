#!/usr/bin/env python3
"""Create a local Chinese DMG and signed update metadata. Never publish implicitly."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def require(ok, why):
    if not ok:
        raise SystemExit(why)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    work = p.parse_args().work.resolve()
    os.umask(0o077)
    root = Path(__file__).resolve().parents[1]
    app = work / "Freefall.app"
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    version = info["CFBundleShortVersionString"]
    tag = "zh-v" + version
    require(info["FreefallChannel"] == "davidqiangzi/freefall", "Unexpected channel")
    require(info == plistlib.loads((root / "app/Resources/Freefall-Info.plist").read_bytes()), "Stale app")
    require((work / "tested-tree").read_text().strip() == subprocess.check_output(
        ["git", "rev-parse", "HEAD:app"], cwd=root, text=True).strip(), "Stale tests")
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    subprocess.run([sys.executable, "-IB", root / "scripts/dmg_brain.py", "leaks", "--app", app], check=True)
    lib = app / "Contents/Resources/brain/python/lib"
    site, = lib.glob("python*/site-packages")
    for name in ("update.py", "update_keys.json"):
        require(sha(site / "freefall" / name) == sha(root / "src/freefall" / name), "Stale update module")
    sys.path.insert(0, str(site))
    from freefall import update
    require(update.FEED_REPO == "davidqiangzi/freefall", "Wrong release repository")
    require(update.parse_version(version) > (0, 3, 0), "Use the fork version")
    priv = Path.home() / "Library/Application Support/Freefall-Release/manifest.ed25519"
    require(priv.is_file() and not priv.is_symlink() and not priv.stat().st_mode & 0o077, "Missing signing key or bad permissions")
    key = Ed25519PrivateKey.from_private_bytes(priv.read_bytes())
    require(key.public_key().public_bytes_raw() in update.load_keys(), "Signing key mismatch")
    stage, out = work / "image-root", work / "release"
    stage.mkdir()
    out.mkdir()
    subprocess.run(["ditto", app, stage / "Freefall.app"], check=True)
    (stage / "Applications").symlink_to("/Applications")
    (stage / "LICENSE.txt").write_bytes((root / "LICENSE").read_bytes())
    (stage / "安装说明.txt").write_text(
        f"Freefall 简体中文版 {version} · Apple Silicon · macOS 14 或更高版本\n"
        "将 Freefall 拖到 Applications 后再打开。请先备份同名旧应用。已安装本分支版本可直接从菜单检查简体中文版更新。\n"
        "这是独立社区构建，未获得 Apple 公证。如果系统拦截，请核实下载来源和校验值。请勿关闭系统安全保护。\n"
        "使用自己的模型账户，按需要授权。屏幕及应用文字可能发送到所选模型服务商。\n"
        f"https://github.com/davidqiangzi/freefall/releases/tag/{tag}\n")
    for f in stage.iterdir():
        if not f.is_symlink():
            f.chmod(0o755 if f.is_dir() else 0o644)
    dmg = out / update.ZH_ASSET
    subprocess.run(["hdiutil", "create", "-srcfolder", stage, "-fs", "HFS+", "-format", "UDZO",
                    "-volname", "Freefall zh-Hans " + version, dmg], check=True)
    subprocess.run(["hdiutil", "verify", dmg], check=True)
    manifest = out / update.MANIFEST_NAME
    sig = out / update.SIGNATURE_NAME
    asset = dict(name=dmg.name, size=dmg.stat().st_size, sha256=sha(dmg), team_id=None)
    data = dict(schema=1, version=version, tag=tag, published=datetime.now(timezone.utc).isoformat(),
                notes_url=f"{update.Feed().releases_page}/tag/{tag}", assets={"macos-arm64": asset})
    manifest.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    sig.write_bytes(base64.b64encode(key.sign(manifest.read_bytes())) + b"\n")
    update.verify_signature(manifest.read_bytes(), sig.read_bytes(), update.load_keys())
    require(update.parse_manifest(manifest.read_bytes()).tag == tag, "Bad manifest")
    (out / "SHA256SUMS").write_text("".join(f"{sha(f)}  {f.name}\n" for f in [dmg, manifest, sig]))
    print("Validated", tag, out)


if __name__ == "__main__":
    main()

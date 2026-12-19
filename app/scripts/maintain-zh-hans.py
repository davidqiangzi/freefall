#!/usr/bin/env python3
"""Check a stable upstream release and prepare a local signed archive. Never install or push."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shlex
import shutil
import subprocess as sp

REPO = "walidboulanouar/freefall"
URL = f"https://github.com/{REPO}"
ROOT = Path(__file__).resolve().parents[2]
LIVE = Path("/Applications/Freefall.app")
APP = ROOT / "app"
TABLE = Path("zh-Hans.lproj/Localizable.strings")
IDENTITY_SCRIPT = "a98dff9700eef28a22ce931837951b98fe29a187873e4b152ab629685ae31690"
ENTITLEMENTS = "31a1ea0155f320dbac6b774be32dcb9e831dc8f574d66cdadddebdb4edba6737"


def check(condition, msg):
    if not condition:
        raise SystemExit(msg)


def output(*cmd):
    return sp.check_output(cmd, cwd=ROOT, text=True).strip()


def run(*cmd, **kwargs):
    sp.run(cmd, cwd=ROOT, check=True, **kwargs)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def release():
    r = json.loads(output("gh", "api", f"repos/{REPO}/releases/latest"))
    tag = r["tag_name"]
    check(not r["draft"] and not r["prerelease"] and re.fullmatch(r"v\d+\.\d+\.\d+", tag),
          "Expected a published stable version")
    ref = f"refs/tags/{tag}"
    refs = {name: commit for commit, name in (l.split() for l in
            output("git", "ls-remote", URL + ".git", ref, ref + "^{}").splitlines())}
    commit = refs.get(ref + "^{}", refs.get(ref, ""))
    check(re.fullmatch("[0-9a-f]{40}", commit), "Missing upstream release tag")
    assets = [a for a in r["assets"] if a["name"] == "Freefall-macOS.dmg"]
    check(len(assets) == 1, "Missing or ambiguous macOS image")
    digest = assets[0].get("digest") or ""
    check(re.fullmatch("sha256:[0-9a-f]{64}", digest), "Missing release asset digest")
    return tag, commit, digest[7:]


def audit():
    f = APP / "Sources/FreefallCore/Resources" / TABLE
    t = json.loads(output("plutil", "-convert", "json", "-o", "-", f))
    count = sum(line.lstrip().startswith('"') for line in f.read_text().splitlines())
    check(len(t) == count and count >= 820, "Duplicate keys or localization regression")
    for key, value in t.items():
        tokens = r"%(?:%|(?:\d+\$)?[0-9.+-]*(?:ll|l|z)?[a-zA-Z@])"
        check(value and re.findall(tokens, key) == re.findall(tokens, value), f"Invalid translation: {key}")
    for path in (APP / "Sources").rglob("*.swift"):
        s = re.sub(r'"\s*\+\s*"', "", path.read_text())
        for k in re.findall(r'\b(?:Lf?|FormHeader)\(\s*"((?:\\.|[^"\\])*)"', s):
            k = re.sub(r'\\u\{(.*?)\}', lambda m: chr(int(m[1], 16)), k)
            k = k.replace('\\"', '"').replace('\\n', '\n')
            check(k in t, f"Missing {path.name}: {k}")
    print(f"{count} localization entries verified")


def requirement(path):
    run("codesign", "--verify", "--strict", "--deep", path)
    lines = sp.check_output(["codesign", "-d", "-r-", path], stderr=sp.STDOUT, text=True)
    m = re.search(r'^designated => (identifier "ai\.freefall\.app" and certificate leaf = H"([a-fA-F0-9]{40})")$',
                  lines, re.M)
    check(m, "Expected an installed Freefall build with a stable local identity")
    return m[1], m[2]


def sign(candidate):
    expected, fingerprint = requirement(LIVE)
    kc = Path.home() / "Library/Keychains/freefall-signing.keychain-db"
    pw = Path.home() / "Library/Application Support/Freefall/signing-keychain.pass"
    check(kc.is_file() and pw.is_file() and not pw.is_symlink() and pw.stat().st_mode & 0o077 == 0,
          "Missing or insecure local signing files. Do not regenerate.")
    script = APP / "scripts/local-identity.sh"
    ent = APP / "Resources/Freefall.entitlements"
    check(sha(script) == IDENTITY_SCRIPT and sha(ent) == ENTITLEMENTS, "Review changed signing policy")
    cert = output("/usr/bin/security", "find-certificate", "-c", "Freefall Local Signing", "-Z", kc)
    check(fingerprint.lower() in cert.lower(), "Local certificate does not match installed app")
    previous = shlex.split(output("/usr/bin/security", "list-keychains", "-d", "user"))
    check(previous, "Empty keychain search list")
    try:
        ident = output(script)
        check(ident.lower() == fingerprint.lower(), "Identity mismatch")
        if str(kc) not in previous:
            run("/usr/bin/security", "list-keychains", "-d", "user", "-s", *previous, kc)
        run("/usr/bin/codesign", "--keychain", kc, "--force", "--options", "runtime", "--timestamp=none",
            "--entitlements", ent, "--sign", ident, candidate)
    finally:
        run("/usr/bin/security", "list-keychains", "-d", "user", "-s", *previous)
    check(requirement(candidate)[0] == expected, "New signature has different designated requirement")
    run("codesign", "--verify", "-R=" + expected, candidate)


def prepare(work, dmg, tag, commit, digest):
    check(not (work / "Freefall.app").exists(), "Use a fresh work directory")
    check(not output("git", "status", "--porcelain", "--", "app/Sources", "app/Tests",
                     "app/Resources", "app/Package.swift", "src/freefall"), "Commit reviewed changes before packaging")
    version = tag[1:]
    info = plistlib.loads((APP / "Resources/Freefall-Info.plist").read_bytes())
    check(info["CFBundleIdentifier"] == "ai.freefall.app" and info["FreefallUpstreamVersion"] == version
          and info["FreefallChannel"] == "davidqiangzi/freefall"
          and "zh-Hans" in info["CFBundleLocalizations"], "Check bundle identity, language and version")
    run("git", "merge-base", "--is-ancestor", commit, "HEAD")
    run("git", "diff", "--exit-code", "--quiet", commit, "HEAD", "--", "src/freefall",
        ":(exclude)src/freefall/update.py", ":(exclude)src/freefall/update_keys.json")
    check((work / "tested-tree").read_text().strip() == output("git", "rev-parse", "HEAD:app"),
          "Re-run build-zh-hans.sh after changing the app")
    audit()
    requirement(LIVE)
    if not dmg:
        dmg = work / "upstream.dmg"
        check(not dmg.exists(), "Image already exists")
        run("curl", "--proto", "=https", "--proto-redir", "=https", "-fLsS", "--retry", "2",
            "-o", dmg, f"{URL}/releases/download/{tag}/Freefall-macOS.dmg")
    check(sha(dmg) == digest, "Release SHA-256 mismatch")
    mount = work / "official-volume"
    mount.mkdir()
    candidate = work / "Freefall.app"
    run("hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", mount, dmg)
    try:
        source = mount / "Freefall.app"
        check(source.is_dir() and not source.is_symlink(), "Expected a single regular app")
        run("codesign", "--verify", "--deep", "--strict", source)
        upstream = plistlib.loads((source / "Contents/Info.plist").read_bytes())
        check(upstream["CFBundleShortVersionString"] == version, "Wrong upstream version")
        for key in ("CFBundleIdentifier", "CFBundleExecutable"):
            check(info[key] == upstream[key], f"Unexpected upstream {key}")
        brain = source / "Contents/Resources/brain"
        meta = json.loads((brain / "manifest.json").read_text())["freefall"]
        check(meta["version"] == version and meta["commit"] == commit, "Wrong backend for this tag")
        res = candidate / "Contents/Resources"
        res.mkdir(parents=True)
        run("ditto", brain, res / "brain")
    finally:
        run("hdiutil", "detach", mount)
    binary = candidate / "Contents/MacOS/Freefall"
    binary.parent.mkdir()
    release_bin = APP / ".build/release"
    ci = work / "products"
    if ci.exists():
        check((ci / "commit").read_text().strip() == output("git", "rev-parse", "HEAD"),
              "GitHub build does not match this checkout")
        release_bin = ci
    run("ditto", release_bin / "FreefallApp", binary)
    run("strip", "-S", binary)
    (candidate / "Contents/PkgInfo").write_bytes(b"APPL????")
    run("ditto", APP / "Resources/Freefall-Info.plist", candidate / "Contents/Info.plist")
    run("ditto", APP / "Resources/AppIcon.icns", res / "AppIcon.icns")
    run("ditto", ROOT / "src/freefall/model_picks.json", res / "model_picks.json")
    run("ditto", APP / "Resources/zh-Hans.lproj", res / "zh-Hans.lproj")
    bundle = "Freefall_FreefallCore.bundle"
    run("ditto", release_bin / bundle, res / bundle)
    check(sha(res / bundle / TABLE) == sha(APP / "Sources/FreefallCore/Resources" / TABLE), "Stale translation")
    run("plutil", "-lint", res / "zh-Hans.lproj/InfoPlist.strings")
    run("ditto", ROOT / "LICENSE", res / "LICENSE.txt")
    pkg, = (res / "brain/python/lib").glob("python*/site-packages/freefall")
    for name in ("update.py", "update_keys.json"):
        dest = pkg / name
        check(dest.is_file() and not dest.is_symlink() and candidate in dest.resolve().parents,
              "Unexpected update module path")
        shutil.copyfile(ROOT / "src/freefall" / name, dest)
    # The official brain ships precompiled bytecode. Regenerate it from the
    # fork's update client with a reproducible filename, never a local path.
    py = res / "brain/python/bin/python3"
    cache = pkg / "__pycache__"
    check(not cache.is_symlink() and candidate in cache.resolve().parents, "Unexpected cache path")
    for stale in cache.glob("update.*.pyc"):
        check(stale.is_file() and not stale.is_symlink(), "Unexpected update module cache")
        stale.rename(work / stale.name)
    run(py, "-IB", "-c", "import py_compile,sys; py_compile.compile(sys.argv[1], "
        "dfile='freefall/update.py', doraise=True, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)",
        pkg / "update.py")
    run(py, "-IB", "-c", "from freefall import update; "
        "assert update.FEED_REPO == 'davidqiangzi/freefall' and update.load_keys()")
    for file in [candidate, *candidate.rglob("*")]:
        if not file.is_symlink():
            file.chmod(0o755 if file.is_dir() or file.stat().st_mode & 0o111 else 0o644)
    sign(candidate)
    env = dict(os.environ, FREEFALL_LANGUAGE="zh-Hans")
    test = work / "self-test"
    check(not test.exists(), "Old self-test results")
    run(binary, "--self-test", test, env=env, timeout=120)
    result = json.loads((test / "result.json").read_text())
    check(result["ok"] and result["brain_bundled"] and result["disclosure_gate_held"]
          and result["demo"] == "done", "Failed isolated self-test")
    run(binary, "--render-onboarding", work / "screens", env=env, timeout=120, stdout=sp.DEVNULL)
    check(len(list((work / "screens").glob("*.png"))) >= 30, "Missing onboarding previews")
    check(requirement(candidate) == requirement(LIVE), "Installed identity changed")
    archive = work / f"Freefall-zh-v{info['CFBundleShortVersionString']}.zip"
    check(not archive.exists(), "Refusing to overwrite output")
    run("ditto", "-ck", "--keepParent", candidate, archive)
    run("unzip", "-tq", archive)
    (work / "SHA256SUMS").write_text(f"{sha(archive)}  {archive.name}\n")
    print("READY", archive, output("git", "rev-parse", "HEAD"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "audit", "prepare"])
    parser.add_argument("--work", type=Path)
    parser.add_argument("--dmg", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == "audit":
        audit()
        return
    tag, commit, digest = release()
    print(tag, commit, digest, flush=True)
    if args.action == "check":
        found = sp.run(["git", "cat-file", "-e", commit], cwd=ROOT, stderr=sp.DEVNULL).returncode == 0
        if found:
            status = sp.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], cwd=ROOT)
            check(status.returncode in (0, 1), "Could not compare history")
            found = not status.returncode
        print("INCLUDED" if found else "REVIEW", flush=True)
        return
    check(args.work and args.work.is_dir() and args.work.is_absolute(), "Supply an absolute --work directory")
    check(args.work.stat().st_uid == os.getuid() and args.work.stat().st_mode & 0o077 == 0,
          "Use a private work directory")
    prepare(args.work.resolve(), args.dmg.resolve() if args.dmg else None, tag, commit, digest)


if __name__ == "__main__":
    main()

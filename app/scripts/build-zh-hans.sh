#!/bin/bash
# Build & test the macOS frontend in a disposable checkout.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:?provide an absolute, private work directory}
[[ "$out" == /* && -d "$out" ]] || exit 2
git diff --quiet HEAD -- app || exit 1
tree=$(git rev-parse HEAD:app)
: > "$out/tested-tree"
opts=(-j 5)
pm=/Library/Developer/CommandLineTools/usr/lib/swift/pm
mod=ManifestAPI/PackageDescription.swiftmodule
arch=$(uname -m)-apple-macos
if [[ "$(xcode-select -p)" == /Library/Developer/CommandLineTools && -f "$pm/$mod/$arch.private.swiftinterface" ]] &&
   grep -q 'Apple Swift version 5.10 ' "$pm/$mod/$arch.private.swiftinterface" &&
   grep -q 'Apple Swift version 6.4' "$pm/$mod/$arch.swiftinterface"; then
    # Stale Swift 5 private interface on some CLT 6.4 installations.
    # Keep the system tools intact and use the shipped public Swift 6 interface.
    export SWIFTPM_CUSTOM_LIBS_DIR
    SWIFTPM_CUSTOM_LIBS_DIR=$(mktemp -d "$out/pm.XXXXXXXX")
    mkdir -p "$SWIFTPM_CUSTOM_LIBS_DIR/$mod"
    cp "$pm/$mod/$arch.swiftinterface" "$SWIFTPM_CUSTOM_LIBS_DIR/$mod/"
    cp "$pm/ManifestAPI/libPackageDescription.dylib" "$SWIFTPM_CUSTOM_LIBS_DIR/ManifestAPI/"
    ln -s "$pm/PluginAPI" "$SWIFTPM_CUSTOM_LIBS_DIR/PluginAPI"
    opts+=(--build-system native)
fi
export SWIFTPM_MODULECACHE_OVERRIDE="$out/ModuleCache" CLANG_MODULE_CACHE_PATH="$out/ModuleCache"
unset FREEFALL_LANGUAGE
swift build --package-path app -c release --product FreefallApp "${opts[@]}" > "$out/build.log" 2>&1
app/scripts/test.sh "${opts[@]}" --no-parallel > "$out/tests.log" 2>&1
grep -E 'Test run with [1-9][0-9]* tests .*passed' "$out/tests.log"
grep -q 'Suite LocalizationTests passed' "$out/tests.log"
test -x app/.build/release/FreefallApp
git diff --quiet HEAD -- app || exit 1
[[ "$(git rev-parse HEAD:app)" == "$tree" ]] || exit 1
printf '%s\n' "$tree" > "$out/tested-tree"

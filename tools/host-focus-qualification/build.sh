#!/usr/bin/env bash
# Disposable Windows x64 only. One exact registry-to-path identity change;
# immutable adapter and original lock are restored even if the build fails.
set -euo pipefail
unset CARGO_ENCODED_RUSTFLAGS
root="$(pwd -P)"
evidence="$root/evidence/provenance"
tools="$root/tools/host-focus-qualification"
project="$root/sources/gpui/prototypes/gpui"
target=x86_64-pc-windows-msvc
name=gpui-pre-windows
version=0.3.15
digest=b0613af77cece0b3ed9086a77a4f799010ff9f0ce2be32766e5eea738a7c1858
mkdir -p "$evidence"
[[ "${GITHUB_ACTIONS:-}" == true && "${GB_TEST_DISPOSABLE_DESKTOP:-}" == 1 && "${RUNNER_OS:-}" == Windows && "${RUNNER_ARCH:-}" == X64 ]]
guard() { python -c 'import shutil; assert shutil.disk_usage(".").free >= 5*1024**3'; }
guard
scratch="$(mktemp -d "$(cygpath -u "$RUNNER_TEMP")/gigaboard-host-focus.XXXXXXXX")"
cd "$scratch"
curl -fsSL --max-time 60 "https://static.crates.io/crates/$name/$name-$version.crate" -o "$name.crate"
printf '%s  %s\n' "$digest" "$name.crate" | sha256sum -c
tar -xf "$name.crate"
sha256sum "$name.crate" > "$evidence/crate-SHA256.txt"
cp "$name-$version/Cargo.toml" "$evidence/upstream-Cargo.toml"
cmp "$name-$version/LICENSE-APACHE" "$tools/LICENSE-APACHE"
cp "$name-$version/LICENSE-APACHE" "$evidence/upstream-LICENSE-APACHE"
cd "$name-$version"
# Pin raw original source independently of the crate archive and both exact
# patches. No changed manifest, version, features, or dependencies.
printf '%s\n' 'f8e96dbdc1b57d174eb75b08bd56d7a424e6a7a687599ba568d082eb68e1ccf7  src/window.rs' 'a146e9dbbe43755561621ce85154a3b6fc601597051ed6925e5f18cdefc230dc  src/events.rs' | sha256sum -c
printf '%s  %s\n' cfb9efa265521e181a8de2826e2979f423035da81c134e3633a4ad78f1e402ff "$tools/gpui-pre-windows-0.3.15-host-focus.patch" 2cd4492b8e3957e8fbf42f62e071819c844443971bfde2af287a9126999098bc "$tools/disposable-focus-receipt.patch" | sha256sum -c
git apply --check "$tools/gpui-pre-windows-0.3.15-host-focus.patch"
git apply "$tools/gpui-pre-windows-0.3.15-host-focus.patch"
git apply --check "$tools/disposable-focus-receipt.patch"
git apply "$tools/disposable-focus-receipt.patch"
cmp Cargo.toml "$evidence/upstream-Cargo.toml"
sha256sum src/window.rs src/events.rs Cargo.toml LICENSE-APACHE > "$evidence/patched-source-SHA256.txt"
sha256sum "$tools/"*.patch > "$evidence/patch-SHA256.txt"
cfg="patch.crates-io.$name.path='$(cygpath -m "$scratch/$name-$version")'"
cd "$project"
# Restore approved raw blob bytes explicitly; checkout's Windows EOL filters
# must not affect the exact baseline Cargo identity.
git show HEAD:prototypes/gpui/Cargo.lock > Cargo.lock
[[ "$(git hash-object --no-filters Cargo.lock)" == 181974767655c8f9be258342fe3ba6b9be113bed ]]
cp Cargo.lock "$evidence/original.lock"
trap 'cp "$evidence/original.lock" "$project/Cargo.lock"' EXIT
cargo +1.100.1 fmt --all --check
cargo +1.100.1 fetch --locked --target "$target"
cargo +1.100.1 metadata --offline --locked --format-version 1 --filter-platform "$target" > "$scratch/original-metadata.json" 2> "$evidence/original-metadata.log"
cmp Cargo.lock "$evidence/original.lock"
python "$tools/validate_overlay.py" prepare "$evidence/original.lock" "$evidence/overlay.lock" "$name" "$version" "$digest" "$evidence/overlay-delta.json"
cp "$evidence/overlay.lock" Cargo.lock
cargo +1.100.1 --config "$cfg" metadata --offline --locked --format-version 1 --filter-platform "$target" > "$scratch/overlay-metadata.json" 2> "$evidence/overlay-metadata.log"
cmp Cargo.lock "$evidence/overlay.lock"
python "$tools/validate_overlay.py" validate "$evidence/original.lock" Cargo.lock "$name" "$version" "$digest" "$evidence/locked-delta.json"
python "$tools/validate_overlay.py" metadata "$scratch/original-metadata.json" "$scratch/overlay-metadata.json" "$name" "$version" "$digest" "$evidence/target-graph.json"
guard
cargo +1.100.1 --config "$cfg" clippy --release --locked --target "$target" --all-targets -- -D warnings
guard
cargo +1.100.1 --config "$cfg" test --release --locked --target "$target"
guard
cargo +1.100.1 --config "$cfg" build --release --locked --target "$target"
guard
cmp Cargo.lock "$evidence/overlay.lock"
python "$tools/validate_overlay.py" validate "$evidence/original.lock" Cargo.lock "$name" "$version" "$digest" "$evidence/final-locked-delta.json"
cp "$evidence/original.lock" Cargo.lock
[[ "$(git hash-object --no-filters Cargo.lock)" == 181974767655c8f9be258342fe3ba6b9be113bed ]]
[[ -z "$(git status --porcelain)" ]]

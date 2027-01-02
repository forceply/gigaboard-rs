#!/usr/bin/env bash
set -euo pipefail
unset CARGO_ENCODED_RUSTFLAGS
root="$GITHUB_WORKSPACE"
evidence="$root/evidence"
scratch="$(mktemp -d "$RUNNER_TEMP/gigaboard-origin.XXXXXXXX")"
chmod 700 "$scratch"
printf 'ORIGIN_SCRATCH=%s\n' "$scratch" >> "$GITHUB_ENV"
mkdir -p "$evidence/provenance"
guard() { [[ "$(df -Pk "$RUNNER_TEMP" | awk 'END {print $4}')" -ge 5242880 ]]; }
build() {
  local log="$1"; shift
  guard
  setsid cargo +"$PILOT_TOOLCHAIN" build --locked --release --target "$PILOT_TARGET" "$@" > "$log" 2>&1 &
  local pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    if ! guard; then kill -TERM -- "-$pid" 2>/dev/null || true; wait "$pid" || true; return 1; fi
    sleep 2
  done
  if ! wait "$pid"; then tail -80 "$log"; return 1; fi
  guard
}
archive() {
  local name="$1" version="$2" digest="$3" patchfile="$4"
  cd "$scratch"
  curl -fsSL --max-time 60 "https://static.crates.io/crates/$name/$name-$version.crate" -o "$name.crate"
  printf '%s  %s\n' "$digest" "$name.crate" | sha256sum -c
  tar -xf "$name.crate"
  sha256sum "$name.crate" >> "$evidence/provenance/crate-SHA256.txt"
  cp "$name-$version/Cargo.toml" "$evidence/provenance/$name-Cargo.toml"
  for f in "$name-$version"/LICENSE*; do [[ -f "$f" ]] && cp "$f" "$evidence/provenance/$name-${f##*/}"; done
  patch --dry-run -d "$name-$version" -p1 < "$root/tools/origin-qualification/$patchfile"
  patch -d "$name-$version" -p1 < "$root/tools/origin-qualification/$patchfile"
  sha256sum "$root/tools/origin-qualification/$patchfile" >> "$evidence/provenance/patch-SHA256.txt"
}
verify_base() {
  local name="$1" revision="$2" tree="$3" lock="$4"
  cd "$root/sources/$name"
  [[ "$(git rev-parse HEAD)" == "$revision" && "$(git rev-parse HEAD^{tree})" == "$tree" ]]
  [[ "$(git hash-object src/lib.rs)" == 7ec1d93c8a3ce60a939cf6c64341bcc2baa61b2a ]]
  [[ "$(git hash-object "prototypes/$name/Cargo.lock")" == "$lock" ]]
  [[ -z "$(git status --porcelain)" ]]
  printf '%s %s %s %s\n' "$name" "$revision" "$tree" "$lock" >> "$evidence/provenance/source.txt"
  cd "prototypes/$name"
  export CARGO_TARGET_DIR="$scratch/target-$name"
  cargo +"$PILOT_TOOLCHAIN" fetch --locked --target "$PILOT_TARGET"
  cp Cargo.lock "$evidence/provenance/$name-original.lock"
  cargo +"$PILOT_TOOLCHAIN" metadata --offline --locked --format-version 1 --filter-platform "$PILOT_TARGET" > "$scratch/$name-original-metadata.json" 2> "$evidence/$name-original-metadata.log"
  cmp Cargo.lock "$evidence/provenance/$name-original.lock"
}
overlay() {
  local name="$1" version="$2" tool="$3" digest="$4"
  # Preserve the exact existing graph; cargo update can re-resolve unrelated
  # broad version ranges. Prepare only the verified source identity change.
  cfg="patch.crates-io.$name.path='$scratch/$name-$version'"
  python3 "$root/tools/origin-qualification/validate_overlay.py" prepare "$evidence/provenance/$tool-original.lock" "$evidence/provenance/$tool-overlay.lock" "$name" "$version" "$digest" "$evidence/provenance/$tool-overlay-delta.json"
  cp "$evidence/provenance/$tool-overlay.lock" Cargo.lock
  # Cargo must independently accept this exact lock, without mutation or
  # dependency resolution drift; the actual release build uses --locked too.
  cargo +"$PILOT_TOOLCHAIN" --config "$cfg" metadata --offline --locked --format-version 1 --filter-platform "$PILOT_TARGET" > "$scratch/$tool-overlay-metadata.json" 2> "$evidence/$tool-overlay-metadata.log"
  cmp Cargo.lock "$evidence/provenance/$tool-overlay.lock"
  python3 "$root/tools/origin-qualification/validate_overlay.py" validate "$evidence/provenance/$tool-original.lock" Cargo.lock "$name" "$version" "$digest" "$evidence/provenance/$tool-locked-delta.json"
  python3 "$root/tools/origin-qualification/validate_overlay.py" metadata "$scratch/$tool-original-metadata.json" "$scratch/$tool-overlay-metadata.json" "$name" "$version" "$digest" "$evidence/provenance/$tool-target-graph.json"
}
archive gpui-pre-linux 0.3.15 e91cb845a791ee8ce6b8b150eb2214eda5ccbf23b84367cc366422e2269754cb gpui-pre-linux-0.3.15-origin.patch
archive accesskit_winit 0.34.3 0f40e0334712f85951a788509caa660b37a55fe92fd497efc5ce246174d74964 accesskit-winit-0.34.3-event-log.patch
verify_base gpui 67702e91d007efd68d70f973ea27ee291b8edc17 68a34841a373e05c6665c529ca371b64341c84f6 181974767655c8f9be258342fe3ba6b9be113bed
cp "$root/tools/origin-qualification/gpui_native_origin.rs" examples/native_origin_witness.rs
build "$evidence/build-gpui-base.log" --example native_origin_witness
cp "$CARGO_TARGET_DIR/$PILOT_TARGET/release/examples/native_origin_witness" "$scratch/gpui-base"
overlay gpui-pre-linux 0.3.15 gpui e91cb845a791ee8ce6b8b150eb2214eda5ccbf23b84367cc366422e2269754cb
build "$evidence/build-gpui-patched.log" --config "$cfg" --example native_origin_witness --bin gigaboard-rs-gpui-prototype
cp "$CARGO_TARGET_DIR/$PILOT_TARGET/release/examples/native_origin_witness" "$scratch/gpui-patched"
cp "$CARGO_TARGET_DIR/$PILOT_TARGET/release/gigaboard-rs-gpui-prototype" "$scratch/gpui-patched-board"
[[ "$CARGO_TARGET_DIR" == "$scratch/target-gpui" ]]
rm -rf -- "$CARGO_TARGET_DIR"
verify_base egui 858c9c786db9fd3cb1facc0165fadc47bf16cf63 98e387bdb318bc2656a392aac483b690f8b70182 3d9befade0d1a16b16d6ada6fc6cf261ead89dc4
mkdir -p examples
cp "$root/tools/witnesses/egui_native_origin.rs" examples/egui_native_origin.rs
overlay accesskit_winit 0.34.3 egui 0f40e0334712f85951a788509caa660b37a55fe92fd497efc5ce246174d74964
build "$evidence/build-egui-observed.log" --config "$cfg" --example egui_native_origin
cp "$CARGO_TARGET_DIR/$PILOT_TARGET/release/examples/egui_native_origin" "$scratch/egui-observed"
[[ "$CARGO_TARGET_DIR" == "$scratch/target-egui" ]]
rm -rf -- "$CARGO_TARGET_DIR"
sha256sum "$scratch"/gpui-base "$scratch"/gpui-patched "$scratch"/gpui-patched-board "$scratch"/egui-observed > "$evidence/provenance/binary-SHA256.txt"
guard

#!/usr/bin/env bash
# Install the fix, monitor, it and build strategy config homes next to the regular oc_local one.
# Shares the regular config through symlinks; copies only each strategy's router override and profile.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
base="$HOME/.config/opencode-v2/opencode"
[ -d "$base" ] || { echo "Missing $base" >&2; exit 1; }

# Copy a strategy file with mode 600; refuse to overwrite a real file that differs.
place() {
  local src="$1" dest="$2"
  if [ -L "$dest" ]; then
    rm "$dest"
  elif [ -e "$dest" ]; then
    if cmp -s "$src" "$dest"; then echo "  unchanged $dest"; return; fi
    echo "Refusing to overwrite $dest: it differs from $src. Move it aside first." >&2
    exit 1
  fi
  install -m 600 "$src" "$dest"
  echo "  copied    $dest"
}

for name in fix monitor it build; do
  target="$HOME/.config/opencode-v2-$name/opencode"
  echo "$name: $target"
  mkdir -p "$target/profiles"
  chmod 700 "$HOME/.config/opencode-v2-$name" "$target" "$target/profiles"
  for entry in "$base"/* "$base"/.[!.]*; do
    [ -e "$entry" ] || continue
    item="$(basename "$entry")"
    case "$item" in
      opencode-model-router.overrides.jsonc|opencode-model-router.state.json|profiles|service.json|*.bak*) continue ;;
    esac
    dest="$target/$item"
    if [ -L "$dest" ]; then
      rm "$dest"
    elif [ -e "$dest" ]; then
      echo "Refusing to replace real file $dest with a symlink. Move it aside first." >&2
      exit 1
    fi
    ln -s "$entry" "$dest"
    echo "  linked    $dest -> $entry"
  done
  place "$here/$name/opencode-model-router.overrides.jsonc" "$target/opencode-model-router.overrides.jsonc"
  place "$here/$name/profile.json" "$target/profiles/$name.json"
done
echo "Done. Apply complex-anthropic/launch.patch and install wrappers/router/server.ts if not done yet."

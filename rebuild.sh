#!/usr/bin/env bash
# Pull remote, sync the live config into this repo, then rebuild NixOS from it.
#
#   ./rebuild.sh                 pull, sync, then nixos-rebuild switch
#   ./rebuild.sh test            pull, sync, then nixos-rebuild test (no boot entry)
#   ./rebuild.sh boot|build      the other nixos-rebuild actions
#   ./rebuild.sh --update        bump nixpkgs in flake.lock first (deliberate)
#   ./rebuild.sh --commit        ...and commit the synced config, if it built
#   ./rebuild.sh --push          ...and push (implies --commit)
#
# Commit/push happen AFTER a successful rebuild on purpose -- a config that
# doesn't build shouldn't land in history. Flake updates are opt-in for the
# same reason: a normal rebuild should not silently drag in a new nixpkgs.
# git pull runs first so another machine's pushed config is in place before
# the live sync overlays machine-local state on top.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$repo"

action="switch"
do_commit=0
do_push=0
do_update=0
for arg in "$@"; do
  case "$arg" in
    switch|test|boot|build|dry-activate) action="$arg" ;;
    --update|-u)                         do_update=1 ;;
    --commit|-c)                         do_commit=1 ;;
    --push|-p)                           do_commit=1; do_push=1 ;;
    *) echo "usage: ${0##*/} [switch|test|boot|build|dry-activate] [--update] [--commit] [--push]" >&2; exit 2 ;;
  esac
done

# The flake output is NOT named after the host: nixos-hp is built from
# nixosConfigurations.nixos-eval (flake.nix). Getting this wrong is the
# "does not provide attribute" error.
attr="${NIXOS_ATTR:-}"
if [ -z "$attr" ]; then
  case "$(hostname)" in
    nixos-hp) attr="nixos-eval" ;;
    nixos-nitro) attr="nixos-nitro" ;;
    *) echo "no flake output mapped for host '$(hostname)' -- set NIXOS_ATTR=..." >&2
       echo "available: $(nix flake show --json 2>/dev/null | jq -r '.nixosConfigurations|keys|join(\", \")' 2>/dev/null || echo '(see flake.nix)')" >&2
       exit 1 ;;
  esac
fi

echo "==> git pull"

# Capture hashes of synced files before pull to detect remote changes
declare -A before_hashes
for file in home/bashrc home/profile home/mouseless/config.yaml noctalia/settings.toml niri/noctalia.kdl; do
  if [ -f "$repo/$file" ]; then
    before_hashes["$file"]=$(sha256sum "$repo/$file" | cut -d' ' -f1)
  fi
done

pull_ok=1
git pull --ff-only --autostash || pull_ok=0

# A conflicting autostash pop doesn't fail the pull -- it leaves conflict
# markers in the working tree and the stash in place. Everything below would
# then copy those markers around (into noctalia's live settings.toml, which
# noctalia can't parse and resets to defaults) or choke on them (flake.lock).
# Stop here instead; nothing has touched the live files yet.
unmerged="$(git diff --name-only --diff-filter=U)"
if [ -n "$unmerged" ]; then
  echo "!!  git pull left unmerged files -- resolve them before rebuilding:" >&2
  printf '      %s\n' $unmerged >&2
  echo "    your local version is still in 'git stash list' (autostash)." >&2
  echo "    e.g. git checkout --ours|--theirs -- <file> && git reset -q, then git stash drop" >&2
  exit 1
fi
[ "$pull_ok" = 1 ] || { echo "!!  git pull failed" >&2; exit 1; }

# Check for conflicts: both remote and local changed
detect_and_handle_conflicts() {
  local repo_file="$1" live_file="$2" before_hash="$3"
  # noctalia's tracked copy is scrubbed of machine-local lines (noctalia/sync.sh),
  # so compare against the scrubbed live file and keep those lines on [r].
  local cmp_file="$live_file" noctalia=0
  if [ "$repo_file" = "$repo/noctalia/settings.toml" ] && [ -f "$live_file" ]; then
    noctalia=1
    cmp_file="$(mktemp)"
    ./noctalia/sync.sh scrubbed > "$cmp_file"
  fi

  if [ ! -f "$repo_file" ]; then return 0; fi

  local after_hash
  after_hash=$(sha256sum "$repo_file" | cut -d' ' -f1)

  # Remote changed in git pull
  if [ "$before_hash" != "$after_hash" ]; then
    # Local also changed?
    if [ -f "$live_file" ] && ! diff -q "$repo_file" "$cmp_file" >/dev/null 2>&1; then
      echo ""
      echo "⚠️  CONFLICT: $(basename "$repo_file") changed both remotely and locally"
      echo ""
      echo "--- Remote (from git)"
      echo "+++ Local (live)"
      diff -u --color=always "$repo_file" "$cmp_file" | head -20
      [ $(diff "$repo_file" "$cmp_file" | wc -l) -gt 20 ] && echo "... (more changes)"
      echo ""

      while true; do
        read -rp "Keep [l]ocal, use [r]emote, [v]iew full diff, or [s]kip? " choice
        case "$choice" in
          l) echo "→ Keeping local version"; return 0 ;;
          r) if grep -q '^<<<<<<< \|^>>>>>>> ' "$repo_file"; then
               echo "!!  $repo_file has conflict markers -- not copying it to $live_file" >&2; exit 1
             fi
             if [ "$noctalia" = 1 ]; then ./noctalia/sync.sh merge; else cp "$repo_file" "$live_file"; fi
             echo "→ Using remote version"; return 0 ;;
          v) diff -u "$repo_file" "$cmp_file" | ${PAGER:-less}; continue ;;
          s) echo "→ Skipping (will not sync)"; return 1 ;;
          *) echo "Invalid choice (l/r/v/s)"; continue ;;
        esac
      done
    fi
  fi
  return 0
}

echo "==> syncing live config into $repo"

# Sync home files with conflict detection
for file in bashrc profile; do
  repo_file="$repo/home/$file"
  live_file="$HOME/.$file"
  if [ -f "$live_file" ]; then
    if detect_and_handle_conflicts "$repo_file" "$live_file" "${before_hashes[home/$file]:-}"; then
      mkdir -p "$repo/home"
      cp "$live_file" "$repo_file"
      echo "pulled  $live_file"
    fi
  fi
done

repo_file="$repo/home/mouseless/config.yaml"
live_file="$HOME/.var/app/net.sonuscape.mouseless/data/mouseless/configs/config.yaml"
if [ -f "$live_file" ]; then
  if detect_and_handle_conflicts "$repo_file" "$live_file" "${before_hashes[home/mouseless/config.yaml]:-}"; then
    cp "$live_file" "$repo_file"
    echo "pulled  $live_file"
  fi
fi

# Sync noctalia with conflict detection
repo_file="$repo/noctalia/settings.toml"
live_file="${XDG_STATE_HOME:-$HOME/.local/state}/noctalia/settings.toml"
if [ -f "$live_file" ]; then
  if detect_and_handle_conflicts "$repo_file" "$live_file" "${before_hashes[noctalia/settings.toml]:-}"; then
    ./noctalia/sync.sh pull
  fi
else
  ./noctalia/sync.sh pull
fi

# Niri config is symlinked, no sync needed
# ~/.config/niri is an mkOutOfStoreSymlink into this repo (home.nix), so the
# niri config needs no sync step -- the live files ARE the tracked ones.

# A dirty tree builds fine (nix uses the working copy of tracked files), but
# UNTRACKED files are silently excluded from the flake -- a new .nix file you
# forgot to `git add` just doesn't exist as far as the build is concerned.
untracked="$(git ls-files --others --exclude-standard)"
if [ -n "$untracked" ]; then
  echo "!!  untracked files -- these are INVISIBLE to the flake build:" >&2
  printf '      %s\n' $untracked >&2
  echo "    git add them first if the build is supposed to see them." >&2
fi

git status --short || true

if [ "$do_update" = 1 ]; then
  echo "==> nix flake update nixpkgs"
  nix flake update nixpkgs
fi

echo "==> nixos-rebuild $action --flake .#$attr"
nixos-rebuild --sudo "$action" --flake ".#$attr"

if [ "$do_commit" = 1 ]; then
  if git diff --quiet && git diff --cached --quiet; then
    echo "==> nothing to commit"
  else
    git add -A
    git commit -m "Sync config ($(date +%Y-%m-%d), rebuilt $action on $(hostname))"
    echo "==> committed"
  fi
  if [ "$do_push" = 1 ]; then
    git push
    echo "==> pushed"
  fi
fi

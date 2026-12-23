#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
base="${XDG_DATA_HOME:-$HOME/.local/share}/rog6-backups"
mkdir -p "$base"
name="rog6-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir "$base/$name"
rex -S rog6 cp snapshot.py ":rog-services/$name.py"
rex -S rog6 run --focus=false --wait -- sh -c '
    set -eu
    umask 077
    cd "$HOME/rog-services"
    python=/nix/store/dq4mi544md92pk74hiz99incqpsi53vr-python3-3.14.10/bin/python3
    "$python" "$1.py" "$1.tar.gz" >"$1.sha256" 2>"$1.err"
' sh "$name"
cd "$base/$name"
rex -S rog6 cp ":rog-services/$name.sha256" .
rex -S rog6 cp ":rog-services/$name.tar.gz" .
sha256sum --check "$name.sha256"
tar -tzf "$name.tar.gz" >files.txt
rex -S rog6 run --focus=false --wait -- sh -c '
    cd "$HOME/rog-services" && /nix/store/ywi10s7z3fa20vwhfcf0a5sp5z9a18vv-coreutils-9.12/bin/rm -- "$1.py" "$1.tar.gz" "$1.sha256" "$1.err"
' sh "$name"
printf '%s\n' "$PWD/$name.tar.gz"

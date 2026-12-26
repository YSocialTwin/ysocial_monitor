#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
[[ $EUID != 0 && $HOME == "$(getent passwd "$EUID" | cut -d: -f6)" ]] || exit 1
/usr/bin/python3 -I -c 'import tomllib'
lib="$HOME/.local/lib/ysocial-ops"
bin="$HOME/.local/bin"
if [[ ${1:-} == --side-by-side ]]; then bin="$lib/bin"; elif (( $# )); then exit 2; fi
cfg="$HOME/.config/ysocial-ops"
source ./aliases.bash
for cmd in "${ysocial_commands[@]}"; do
  if [[ -L $bin/$cmd || -e $bin/$cmd ]] && ! cmp -s dispatch "$bin/$cmd"; then
    echo "Existing command $bin/$cmd. Back it up and move it aside first." >&2
    exit 1
  fi
done
mkdir -p "$lib" "$bin" "$cfg"
install -m 600 control.py storage.py stop.py aliases.bash "$lib/"
if [[ ! -e $cfg/control.toml && ! -L $cfg/control.toml ]]; then
  install -m 600 control.example.toml "$cfg/control.toml"
fi
for cmd in "${ysocial_commands[@]}"; do
  install -m 700 dispatch "$bin/$cmd"
done
echo "Review $cfg/control.toml and add $bin to PATH."

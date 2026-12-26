#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
[[ $EUID != 0 && $HOME == "$(getent passwd "$EUID" | cut -d: -f6)" ]] || exit 1
# Interpreter for the operations scripts (3.11+); the default keeps the system Python.
python=${YSOCIAL_OPS_PYTHON:-/usr/bin/python3}
[[ $python =~ ^/[A-Za-z0-9_./+-]+$ && -x $python ]] || { echo "YSOCIAL_OPS_PYTHON must be an absolute path without spaces." >&2; exit 1; }
"$python" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' || { echo "$python is older than 3.11. Set YSOCIAL_OPS_PYTHON." >&2; exit 1; }
lib="$HOME/.local/lib/ysocial-ops"
bin="$HOME/.local/bin"
if [[ ${1:-} == --side-by-side ]]; then bin="$lib/bin"; elif (( $# )); then exit 2; fi
cfg="$HOME/.config/ysocial-ops"
source ./aliases.bash
# A command is ours if it matches dispatch apart from the interpreter path.
neutral() { sed -E 's|^exec [^ ]+ -I |exec PYTHON -I |' "$1"; }
for cmd in "${ysocial_commands[@]}"; do
  if [[ -L $bin/$cmd || -e $bin/$cmd ]] && [[ $(neutral dispatch) != "$(neutral "$bin/$cmd")" ]]; then
    echo "Existing command $bin/$cmd. Back it up and move it aside first." >&2
    exit 1
  fi
done
mkdir -p "$lib" "$bin" "$cfg"
install -m 600 control.py storage.py stop.py aliases.bash "$lib/"
if [[ ! -e $cfg/control.toml && ! -L $cfg/control.toml ]]; then
  install -m 600 control.example.toml "$cfg/control.toml"
fi
launcher=$(mktemp)
trap 'rm -f "$launcher"' EXIT
sed "s|^exec /usr/bin/python3 |exec $python |" dispatch > "$launcher"
for cmd in "${ysocial_commands[@]}"; do
  install -m 700 "$launcher" "$bin/$cmd"
done
echo "Review $cfg/control.toml and add $bin to PATH."

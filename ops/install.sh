#!/bin/bash
# Install the operations commands (Linux and macOS). Use ../install.sh to install everything.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
fail() { echo "$*" >&2; exit 1; }
os=$(uname)
[[ $os == Linux || $os == Darwin ]] || fail "Only Linux and macOS are supported."
[[ $EUID != 0 ]] || fail "Run as the application account, not as root."
lib="$HOME/.local/lib/ysocial-ops"
bin="$HOME/.local/bin"
check=0
for arg in "$@"; do
  case $arg in
    --side-by-side) bin="$lib/bin" ;;
    --check) check=1 ;;
    *) fail "Usage: install.sh [--side-by-side] [--check]" ;;
  esac
done
cfg="$HOME/.config/ysocial-ops"

suitable() { "$1" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; }
find_python() {
  local c p
  for c in /usr/bin/python3 python3.13 python3.12 python3.11 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    p=$(command -v "$c" || true)
    if [[ -n $p ]] && suitable "$p"; then echo "$p"; return; fi
  done
  return 1
}
# Refuse to overwrite commands that this installer did not write. Nothing has been changed yet.
source ./aliases.bash
foreign=()
for cmd in "${ysocial_commands[@]}"; do
  if [[ -L $bin/$cmd || -e $bin/$cmd ]] && ! grep -qF '.local/lib/ysocial-ops/control.py' "$bin/$cmd" 2>/dev/null; then
    foreign+=("$cmd")
  fi
done
if (( ${#foreign[@]} )); then
  fail "Commands already in $bin and not written by this installer: ${foreign[*]}
Nothing was installed. Move them aside, or run the root install.sh with --side-by-side (keep them) or --monitor-only."
fi
[[ $("${YSOCIAL_OPS_PYTHON:-$(find_python || echo false)}" -I -c 'import os, pwd; print(pwd.getpwuid(os.getuid()).pw_dir)' 2>/dev/null) == "$HOME" ]] \
  || fail "Python 3.11 or newer not found, or HOME is not this account's home directory. Nothing was installed."
if (( check )); then exit 0; fi

# Interpreter of the operations scripts: YSOCIAL_OPS_PYTHON, else the system Python (3.11+).
# macOS has no /proc: the scripts use psutil, installed in a private venv.
python=${YSOCIAL_OPS_PYTHON:-}
if [[ -z $python ]]; then
  found=$(find_python) || fail "Python 3.11 or newer not found. Install it (for example: brew install python@3.12) or set YSOCIAL_OPS_PYTHON."
  if [[ $os == Darwin ]]; then
    python="$lib/venv/bin/python"
    if ! "$python" -I -c 'import psutil' 2>/dev/null; then
      "$found" -m venv "$lib/venv"
      "$python" -m pip install --quiet 'psutil>=6,<8'
    fi
  else
    python=$found
  fi
fi
[[ $python =~ ^/[A-Za-z0-9_./+@-]+$ && -x $python ]] || fail "The Python path must be absolute and without spaces: $python"
suitable "$python" || fail "$python is older than 3.11. Set YSOCIAL_OPS_PYTHON."
if [[ $os == Darwin ]]; then "$python" -I -c 'import psutil' 2>/dev/null || fail "$python has no psutil."; fi
mkdir -p "$lib" "$bin" "$cfg"
install -m 600 control.py storage.py stop.py macos.py aliases.bash "$lib/"
if [[ ! -e $cfg/control.toml && ! -L $cfg/control.toml ]]; then
  install -m 600 control.example.toml "$cfg/control.toml"
fi
launcher=$(mktemp)
trap 'rm -f "$launcher"' EXIT
sed "s|^exec /usr/bin/python3 |exec $python |" dispatch > "$launcher"
for cmd in "${ysocial_commands[@]}"; do
  install -m 700 "$launcher" "$bin/$cmd"
done
if [[ $os == Darwin ]]; then
  # Written next to the scripts; nothing is scheduled until you load it (see README).
  sed "s|@HOME@|$HOME|g" com.ysocialtwin.ysocial-online.plist > "$lib/com.ysocialtwin.ysocial-online.plist"
fi
echo "Installed ${#ysocial_commands[@]} commands in $bin."
echo "Review $cfg/control.toml and add $bin to PATH."

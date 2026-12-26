#!/bin/bash
# Install ysocial-monitor, the operations commands and their aliases (Linux and macOS).
#   bash install.sh [--monitor-only] [--side-by-side] [--no-shell]
set -euo pipefail
cd "$(dirname "$0")"
fail() { echo "$*" >&2; exit 1; }
ops=1 shellrc=1 side=()
for arg in "$@"; do
  case $arg in
    --monitor-only) ops=0 ;;
    --no-shell) shellrc=0 ;;
    --side-by-side) side=(--side-by-side) ;;
    *) fail "Usage: bash install.sh [--monitor-only] [--side-by-side] [--no-shell]" ;;
  esac
done
os=$(uname)
[[ $os == Linux || $os == Darwin ]] || fail "Only Linux and macOS are supported."
[[ $EUID != 0 ]] || fail "Run as your own account, not as root."

suitable() { "$1" -I -c 'import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; }
python=
for c in "${YSOCIAL_PYTHON:-}" python3.13 python3.12 python3.11 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  [[ -n $c ]] || continue
  p=$(command -v "$c" || true)
  if [[ -n $p ]] && suitable "$p"; then python=$p; break; fi
done
[[ -n $python ]] || fail "Python 3.11+ with venv not found (macOS: brew install python@3.12; Debian/Ubuntu: apt install python3-venv). Or set YSOCIAL_PYTHON."

venv="$HOME/.local/share/ysocial-monitor/venv"
bin="$HOME/.local/bin"
link="$bin/ysocial-monitor"
if [[ -e $link || -L $link ]] && [[ $(readlink "$link") != "$venv/bin/ysocial-monitor" ]]; then fail "$link exists and was not created by this installer (pipx?). Remove it first."; fi
"$python" -m venv "$venv"
"$venv/bin/python" -m pip install --quiet .
mkdir -p "$bin"
ln -sfn "$venv/bin/ysocial-monitor" "$link"
echo "Installed ysocial-monitor in $bin."

if (( ops )); then
  if command -v screen >/dev/null; then :; else echo "Warning: GNU Screen is missing; ysocial-start needs it." >&2; fi
  if command -v lsof >/dev/null || [[ -x /usr/sbin/lsof ]]; then :; else echo "Warning: lsof is missing; archiving needs it." >&2; fi
  bash ops/install.sh ${side[@]+"${side[@]}"}
fi

if (( shellrc )); then
  files=()
  case ${SHELL##*/} in
    zsh) files=("${ZDOTDIR:-$HOME}/.zshrc") ;;
    bash) files=("$HOME/.bashrc"); if [[ $os == Darwin ]]; then files+=("$HOME/.bash_profile"); fi ;;
    *) echo "Unknown shell ${SHELL:-}: add $bin to PATH yourself." >&2 ;;
  esac
  for rc in ${files[@]+"${files[@]}"}; do
    if grep -qF '# >>> ysocial >>>' "$rc" 2>/dev/null; then continue; fi
    {
      echo
      echo '# >>> ysocial >>>'
      echo 'export PATH="$HOME/.local/bin:$PATH"'
      if (( ops )); then
        if (( ${#side[@]} )); then echo 'export YSOCIAL_SIDE_BY_SIDE=1'; fi
        echo '[ -r "$HOME/.local/lib/ysocial-ops/aliases.bash" ] && . "$HOME/.local/lib/ysocial-ops/aliases.bash"'
      fi
      echo '# <<< ysocial <<<'
    } >> "$rc"
    echo "Added PATH and aliases to $rc."
  done
fi
echo "Open a new terminal, then: ysocial-monitor --version"

# Source from Bash or zsh. Optional YSOCIAL_ACCOUNT selects the service account.
ysocial_commands=(ysocial ysocial-start ysocial-status ysocial-stop ysocial-restart
  ysocial-storage ysocial-preview ysocial-archive-preview ysocial-archive ysocial-restore
  ysocial-cleanup ysocial-verify ysocial-online ysocial-archive-log)
ysocial_define_aliases() {
  local cmd prefix
  local suffix=.local/bin
  if [[ ${YSOCIAL_SIDE_BY_SIDE:-0} == 1 ]]; then suffix=.local/lib/ysocial-ops/bin; fi
  if [[ -n ${YSOCIAL_ACCOUNT:-} && $YSOCIAL_ACCOUNT != "$(id -un)" ]]; then
    [[ $YSOCIAL_ACCOUNT =~ ^[a-z_][a-z0-9_-]*$ ]] || return 1
    local dir
    eval "dir=~$YSOCIAL_ACCOUNT"  # the name is validated above; works without getent
    [[ $dir == /* ]] || return 1
    printf -v prefix 'sudo -u %q -H -- %q' "$YSOCIAL_ACCOUNT" "$dir/$suffix"
  else
    printf -v prefix %q "$HOME/$suffix"
  fi
  for cmd in "${ysocial_commands[@]}"; do
    alias "$cmd=$prefix/$cmd"
  done
}
ysocial_define_aliases

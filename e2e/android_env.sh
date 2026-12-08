# Read the documented Android settings as literal KEY=VALUE lines.
load_android_env() {
  [ -f "$1" ] || return 0

  while IFS= read -r android_env_line || [ -n "$android_env_line" ]; do
    case "$android_env_line" in
      ''|\#*) ;;
      ADB_SERVER_SOCKET=*|ANDROID_EMULATOR_SERIAL=*|MAESTRO_HOST=*)
        export "$android_env_line"
        ;;
      *)
        printf 'Invalid Android setting in %s\n' "$1" >&2
        return 1
        ;;
    esac
  done < "$1"
}

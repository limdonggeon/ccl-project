#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
case " $* " in
  *" --cpu "*|*" --help "*|*" -h "*|*" --hardware "*) ;;
  *) if [[ -f /opt/upmem-env.sh ]]; then source /opt/upmem-env.sh; fi ;;
esac
exec python3 -B -m scripts.benchmark "$@"

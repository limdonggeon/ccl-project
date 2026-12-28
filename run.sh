#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-smoke}
case "$mode" in
    smoke|benchmark) ;;
    *) echo "Usage: $0 [smoke|benchmark]" >&2; exit 2 ;;
esac
mkdir -p results
out=$(mktemp -d "results/${mode}_$(date +%Y%m%d_%H%M%S)_XXXXXX")
echo "Output: $out"
{
    uname -a
    python3 --version
    git rev-parse HEAD 2>/dev/null || echo "No git revision"
    cp "configs/$mode.json" "$out/config.json"
    python3 -m scripts.benchmark "$out/config.json" "$out"
} 2>&1 | tee "$out/run.log"

#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob

root=$(cd "$(dirname "$0")/.." && pwd)
dist=$(cd "${1:-dist}" && pwd)
wheels=("$dist"/*.whl)
sdists=("$dist"/*.tar.gz)
if [[ ${#wheels[@]} != 1 || ${#sdists[@]} != 1 ]]; then
  echo "Expected exactly one wheel and one source distribution in $dist." >&2
  exit 1
fi

python - "${wheels[0]}" "${sdists[0]}" <<'PY'
import sys
from pathlib import Path
from packaging.utils import parse_sdist_filename, parse_wheel_filename

wheel_name, wheel_version, *_ = parse_wheel_filename(Path(sys.argv[1]).name)
sdist_name, sdist_version = parse_sdist_filename(Path(sys.argv[2]).name)
if (wheel_name, wheel_version) != (sdist_name, sdist_version) or wheel_name != "stock-fetcher":
    sys.exit("Wheel and source distribution must identify the same stock-fetcher release.")
PY
python -m twine check --strict "${wheels[0]}" "${sdists[0]}"

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"
# Several tests add ../src to sys.path. Copy just the tests so that path is empty.
cp -R "$root/tests" tests

for profile in base cli mcp all sdist; do
  echo "Testing installed distribution: $profile"
  python -m venv "$profile"
  bin="$scratch/$profile/bin"
  requirement="${wheels[0]}"
  case "$profile" in
    sdist) requirement="${sdists[0]}" ;;
    cli|mcp|all) requirement+="[$profile]" ;;
  esac
  "$bin/python" -m pip install --disable-pip-version-check "$requirement"
  "$bin/python" -m pip check

  case "$profile" in
    base|sdist) "$bin/python" -I tests/sdk_wheel_smoke.py ;;
    cli|all) "$bin/python" -I tests/cli_installed_smoke.py "$bin/stock-fetcher" ;;
  esac
  if [[ "$profile" == mcp || "$profile" == all ]]; then
    "$bin/python" -I tests/mcp_stdio_smoke.py
  fi
done

all_python="$scratch/all/bin/python"
"$all_python" -m pip install --disable-pip-version-check vcrpy
"$all_python" -I tests/mcp_stdio_smoke.py tests/fixtures/vcr_cassettes/wikimedia_search.yaml
"$all_python" -I -m unittest discover -s tests -v

#!/usr/bin/env bash
# Steps of the monthly county refresh (.github/workflows/county-refresh.yml), kept here so the workflow can run
# them again when main moves during the hour-long run.
#   county_refresh.sh rebuild SRC ASOF   rebuild the county data and every page that uses it
#   county_refresh.sh check              every check a pull request gets
set -euo pipefail
case "${1:-}" in
  rebuild)
    python3 scripts/county_data.py "$2" --asof "$3"
    python3 scripts/ohio_map.py
    python3 scripts/christmas_data.py
    python3 scripts/ymt_build.py
    python3 scripts/coverage.py
    ;;
  check)
    python3 scripts/validate.py
    python3 scripts/build.py --check
    python3 scripts/ymt_validate.py
    python3 scripts/ymt_build.py --check
    python3 scripts/prerender_ohio.py --check
    python3 scripts/ohio_visuals.py --check
    python3 scripts/ohio_i18n.py --check
    python3 scripts/home_extras.py --check
    python3 scripts/ohio_map.py --check
    python3 scripts/christmas_data.py --check
    python3 -m unittest discover tests
    npm test
    ;;
  *)
    echo "usage: $0 rebuild SRC ASOF | check" >&2
    exit 2
    ;;
esac

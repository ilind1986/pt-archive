#!/bin/sh
# Rebuild everything from sources. Usage: ./run_pipeline.sh [--offline] [from] [to]
# --offline reuses cached Scryfall/wiki downloads in cache/.
set -e
cd "$(dirname "$0")"
OFF=""; [ "$1" = "--offline" ] && OFF="--offline" && shift
FROM=${1:-1996}; TO=${2:-2028}
python3 -I scripts/fetch_scryfall.py $OFF
python3 -I scripts/parse_events.py > /dev/null
python3 -I scripts/parse_bans.py
python3 -I scripts/auto_formats.py
python3 -I scripts/parse_decks.py "$FROM" "$TO"
python3 -I scripts/fetch_mtgtop8.py $OFF "$FROM" "$TO"
python3 -I scripts/fetch_magicgg.py $OFF
python3 -I scripts/fetch_wizards.py $OFF
python3 -I scripts/add_transcribed.py
python3 -I scripts/fetch_day2_magicgg.py $OFF
python3 -I scripts/build_players.py
python3 -I scripts/build_brackets.py "$FROM" "$TO"
python3 -I scripts/build_pools.py "$FROM" "$TO"
python3 -I scripts/test_legality.py
python3 -I scripts/build_stats.py
python3 -I scripts/build_day2.py
python3 -I scripts/export_site.py
python3 -I scripts/build_trivia.py
python3 -I scripts/build_api.py

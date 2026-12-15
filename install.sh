#!/bin/sh
set -eu

usage() {
    echo 'Usage: ./install.sh german|english|classic32|hd|hd32|mp32 SOURCE_EXE NEW_DIRECTORY [free|rgb]' >&2
    echo 'The hd, hd32 and mp32 editions default to rgb and also accept free.' >&2
    echo 'The rgb profile includes 2× map sprites in GRAFIK2.' >&2
    exit 2
}

if [ "$#" -lt 3 ] || [ "$#" -gt 4 ]; then
    usage
fi

runtime=build.sh
default_profile=free
case "$1" in
    german) executable=HOLIDAY.EXE ;;
    english) executable=HOLIDAYE.EXE ;;
    classic32) executable=HOLIDAY32.EXE; runtime=build32.sh ;;
    hd) executable=HOLIDAYHD.EXE; default_profile=rgb ;;
    hd32) executable=HOLIDAY32HD.EXE; runtime=build32.sh; default_profile=rgb ;;
    mp32) executable=HOLIDAY32MP.EXE; runtime=build32.sh; default_profile=rgb ;;
    *) usage ;;
esac
profile=${4-$default_profile}
case "$1:$profile" in
    *:free|hd:rgb|hd32:rgb|mp32:rgb) ;;
    *) usage ;;
esac

if [ ! -f "$2" ] || [ ! -s "$2" ]; then
    echo "Source-built executable is missing or empty: $2" >&2
    exit 1
fi
header_offset=$(od -An -j 60 -N4 -tu4 --endian=little -- "$2" 2>/dev/null) || header_offset=0
magic=$(od -An -N2 -tx1 -- "$2")
signature=$(od -An -j "$((header_offset))" -N6 -tx1 -- "$2" 2>/dev/null) || signature=
case "$runtime:$magic:$signature" in
    'build.sh: 4d 5a: 4e 45 '*|'build32.sh: 4d 5a: 50 45 00 00 4c 01') ;;
    *) echo "Expected a source-built $executable with the matching Windows executable format: $2" >&2; exit 1 ;;
esac

root=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
destination_parent=$(CDPATH='' cd -- "$(dirname -- "$3")" && pwd)
destination="$destination_parent/$(basename -- "$3")"
if [ -e "$destination" ] || [ -L "$destination" ]; then
    echo "Destination already exists: $destination" >&2
    exit 1
fi

stage=$(mktemp -d "$destination_parent/.holiday-install.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
mkdir "$stage/game"
cp -R -- "$root/pack/." "$stage/game/"
if [ "$1" != german ]; then
    cp -R -- "$root/english-overlay/." "$stage/game/"
fi
case "$1" in
    classic32|hd|hd32|mp32) python3 "$root/scripts/hd.py" "$stage/game" "$executable" "$profile" ;;
esac
if [ -n "${HOLIDAY_TEXT_DE:-}${HOLIDAY_TEXT_EN:-}" ]; then
    python3 "$root/scripts/original_text.py" "$stage/game" "$1"
fi
cp -- "$2" "$stage/game/$executable"
"$root/runtime/$runtime" "$stage/runtime"
cp -- "$stage/runtime/WAVEMIX.DLL" "$stage/game/WAVEMIX.DLL"
printf '%s\r\n' ".\\" 0 0 H H > "$stage/game/setup.dat"
mv -T -n -- "$stage/game" "$destination"
if [ -d "$stage/game" ]; then
    echo "Destination already exists: $destination" >&2
    exit 1
fi
printf 'Installed %s in %s\n' "$executable" "$destination"

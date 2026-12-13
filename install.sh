#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    echo 'Usage: ./install.sh german|english|hd SOURCE_EXE NEW_DIRECTORY' >&2
    exit 2
fi

case "$1" in
    german) executable=HOLIDAY.EXE ;;
    english) executable=HOLIDAYE.EXE ;;
    hd) executable=HOLIDAYHD.EXE ;;
    *) echo 'Choose german, english or hd.' >&2; exit 2 ;;
esac

if [ ! -f "$2" ] || [ ! -s "$2" ]; then
    echo "Source-built executable is missing or empty: $2" >&2
    exit 1
fi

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
if [ "$1" = hd ]; then
    python3 "$root/scripts/hd.py" "$stage/game"
fi
cp -- "$2" "$stage/game/$executable"
"$root/runtime/build.sh" "$stage/runtime"
cp -- "$stage/runtime/WAVEMIX.DLL" "$stage/game/WAVEMIX.DLL"
printf '%s\r\n' '.\' 0 0 H H > "$stage/game/setup.dat"
mv -T -n -- "$stage/game" "$destination"
if [ -d "$stage/game" ]; then
    echo "Destination already exists: $destination" >&2
    exit 1
fi
printf 'Installed %s in %s\n' "$executable" "$destination"

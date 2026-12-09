#!/bin/sh
set -eu
source_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
output_dir=${1:-"$source_dir/build"}
mkdir -p "$output_dir"
output_dir=$(CDPATH='' cd -- "$output_dir" && pwd)
docker run --rm --network none \
  -v "$source_dir:/source:ro" -v "$output_dir:/work" \
  --entrypoint sh rebrew/delphi:1.0-win16 -c '
set -eu
. /usr/local/lib/rebrew/wrapper-common.sh
compile_dir=$(mktemp -d)
trap '"'"'rm -rf "$compile_dir"'"'"' EXIT
cp -r /opt/delphi10/. "$compile_dir/"
cp /source/WAVEMIX.DPR "$compile_dir/"
printf "/m\n/cw\n/rC:\\DELPHI\\LIB\n/uC:\\DELPHI\\LIB\n/iC:\\DELPHI\\LIB\n" > "$compile_dir/DCC.CFG"
rebrew_dosbox_run "$compile_dir" "C:\DCC.EXE -B WAVEMIX.DPR > C:\DCCOUT.TXT"
rebrew_dosbox_collect "$compile_dir" DCCOUT.TXT dccout.txt WAVEMIX.DLL WAVEMIX.DLL "DCC produced no DLL"
'

#!/bin/sh
set -eu

source_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
sdk=$(CDPATH='' cd -- "${DELPHI32:?Set DELPHI32 to the Delphi Win32 SDK directory}" && pwd)
output_dir=${1:-"$source_dir/build/win32"}
mkdir -p "$output_dir"
output_dir=$(CDPATH='' cd -- "$output_dir" && pwd)

stage=$(mktemp -d "$output_dir/.wavemix.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cp "$source_dir/WAVEMIX.DPR" "$stage/"
cd "$stage"
export WINEDEBUG="${WINEDEBUG:--all}"
library_path=$(winepath -w "$sdk/LIB/Obj")
wine "$sdk/BIN/DCC32.EXE" -Q -B "-U$library_path" "-\$H-" "-\$A-" WAVEMIX.DPR
mv WAVEMIX.dll "$output_dir/WAVEMIX.DLL"

#!/bin/sh
# 回路図、基板、製造用のデータを作り直す。使い方: sh gen/build.sh （プロジェクトのフォルダで実行）
set -e
here=$(cd "$(dirname "$0")" && pwd)
proj=$(cd "$here/.." && pwd)
python3 "$here/gen_sch.py" "$proj"
python3 "$here/gen_pcb.py" "$proj"
python3 "$here/fab.py" "$proj"
kicad-cli sch export pdf -o "$proj/doc/schematic.pdf" "$proj/tokei-awase-board.kicad_sch"
python3 "$here/render.py" "$proj/tokei-awase-board.kicad_pcb" "$proj/doc/board_back.png" back
python3 "$here/render.py" "$proj/tokei-awase-board.kicad_pcb" "$proj/doc/board_front.png" front
python3 "$here/overview.py" "$proj/doc/board_front.png" "$proj/doc/board_back.png" "$proj/doc/board_overview.png"
python3 "$here/assembly.py" "$proj/tokei-awase-board.kicad_pcb" "$proj/fab/tokei-awase-board_cpl.csv" "$proj/doc/assembly_back.png"

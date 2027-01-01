#!/bin/sh
# 配置 → 自動配線 → GNDベタ → DRC
set -eu
cd "$(dirname "$0")"
JAR=build/freerouting-2.6.0.jar
SHA=a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729
[ -f "$JAR" ] || curl -sfL -o "$JAR" https://github.com/freerouting/freerouting/releases/download/v2.6.0/freerouting-2.6.0.jar
echo "$SHA  $JAR" | sha256sum -c -
./kicad.sh python3 tools/gen_schematic.py
./kicad.sh kicad-cli sch export netlist -o build/net.net pc-power-card.kicad_sch
./kicad.sh python3 tools/gen_pcb.py place
rm -f build/board.ses
docker run --rm --network none -e HOME=/tmp -v "$PWD/build:/w" -w /w eclipse-temurin:25-jre \
  timeout 240 java -Djava.awt.headless=true -jar /w/freerouting-2.6.0.jar --gui.enabled=false -de board.dsn -do board.ses -mp 30 > build/route.log 2>&1 || true
[ -f build/board.ses ] || { tail -20 build/route.log; exit 1; }
./kicad.sh python3 tools/gen_pcb.py finish
./kicad.sh kicad-cli pcb drc --severity-all --schematic-parity -o build/drc.rpt pc-power-card.kicad_pcb
# エラーがあれば失敗にする（警告は build/drc.rpt を見る）
./kicad.sh kicad-cli pcb drc --severity-error --schematic-parity --exit-code-violations -o build/drc-errors.rpt pc-power-card.kicad_pcb

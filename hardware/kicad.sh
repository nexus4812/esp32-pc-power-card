#!/bin/sh
# 固定したバージョンのKiCadをDockerで動かす
# 例: ./kicad.sh kicad-cli sch erc pc-power-card.kicad_sch
set -eu
cd "$(dirname "$0")"
if docker info --format '{{.SecurityOptions}}' | grep -q rootless; then
  user=0:0
else
  user="$(id -u):$(id -g)"
fi
# 標準ライブラリの一覧を入れてから実行する
exec docker run --rm --user "$user" -e HOME=/tmp -v "$PWD:/work" -w /work \
  --entrypoint sh kicad/kicad:10.0.9 -c '
    mkdir -p /tmp/.config/kicad/10.0
    cp /usr/share/kicad/template/*-lib-table /tmp/.config/kicad/10.0/
    exec "$@"' sh "$@"

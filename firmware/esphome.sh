#!/bin/sh
# 固定したバージョンのESPHomeをDockerで動かす
# 例: ./esphome.sh config pc-power.yaml
set -eu
cd "$(dirname "$0")"
mkdir -p .esphome/cache .esphome/home
# rootlessのDockerでは、コンテナ内のrootが実行ユーザーに対応する
if docker info --format '{{.SecurityOptions}}' | grep -q rootless; then
  user=0:0
else
  user="$(id -u):$(id -g)"
fi
exec docker run --rm --user "$user" \
  -e HOME=/config/.esphome/home \
  -v "$PWD:/config" -v "$PWD/.esphome/cache:/cache" \
  esphome/esphome:2026.12.3 "$@"

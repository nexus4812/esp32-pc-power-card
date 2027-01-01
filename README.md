# esp32-pc-power-card

OSが固まっていても、外出先から自宅PCをON / 強制OFF / リセットするためのカード。
背景、決定事項、今後の工程は [docs/HANDOFF.md](docs/HANDOFF.md)、AIエージェント向けの決まりは [AGENTS.md](AGENTS.md) を参照。

**状態**: ファームウェアはコンパイルまで確認済み。実機では未確認。基板は初版の設計まで完了、未発注。

## ビルド

Dockerが必要。ESPHomeは `firmware/esphome.sh` が固定バージョンで動かす。

```sh
cd firmware
cp secrets.example.yaml secrets.yaml   # 中身を自分の値に書き換える
./esphome.sh config pc-power.yaml
./esphome.sh compile pc-power.yaml
```

`secrets.yaml` と `.esphome/` には秘密情報が入るため、コミットしない。

## HTTP API

Digest認証が必要。URLはESPHome 2026.12.3のソースで確認したもので、**実機では未確認**。

| 操作 | 呼び方 | AIからの実行 |
|---|---|---|
| PCの電源状態 | `GET /binary_sensor/PC%20Power` | 自由 |
| PCの22番ポートの応答 | `GET /binary_sensor/PC%20SSH` | 自由 |
| 電源ON | `POST /button/Power%20On/press` | 自由（PCがOFFのときだけ有効） |
| 準備 | `POST /button/Arm/press` | 毎回、人の承認が必要 |
| リセット | `POST /button/Reset/press` | 毎回、人の承認が必要 |
| 強制OFF | `POST /button/Force%20Off/press` | 毎回、人の承認が必要 |

- リセットと強制OFFは、「準備」から10秒以内だけ有効。1回実行すると準備は解除される。
- **無視された操作にも200が返る。** 成功したかどうかは電源状態を見て判断する。
- 押している間と、その後2秒は、ほかの操作を無視する。

## 基板

設計の根拠は [hardware/DESIGN.md](hardware/DESIGN.md) を参照。KiCad 10の`hardware/pc-power-card.kicad_pro`を開く。

```sh
cd hardware
./kicad.sh kicad-cli sch erc --severity-all -o build/erc.rpt pc-power-card.kicad_sch
./kicad.sh kicad-cli pcb drc --severity-all --schematic-parity -o build/drc.rpt pc-power-card.kicad_pcb
./route.sh   # 回路や配置を変えたときだけ。生成から自動配線までやり直す
```

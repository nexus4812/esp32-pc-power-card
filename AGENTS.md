# AGENTS.md

このリポジトリで作業するAIエージェント向けの決まり。
背景、決定事項、工程は `docs/HANDOFF.md`、ビルド方法とAPIは `README.md` を参照。

## Git

- ブランチは切らず、`main`で直接作業する
- コミットとプッシュはエージェントに任されている。区切りのよいところで、確認を求めずに行う
- **このリポジトリは公開されている。** SSID、パスワード、auth key、実際のIPアドレス、メールアドレスなどは、コード、文書、コミットメッセージのどこにも書かない。コミット前に差分を確認する
- `secrets.yaml`と`.esphome/`は絶対にコミットしない（ビルド結果にも秘密情報が入る）

## 安全

- この作業は操作対象のPCの上で行っている。再起動、電源断、ネットワーク設定の変更は、実行前に必ずユーザーに確認する
- 起動、再起動、書き込み、停電復帰のときにボタンを押さないことを最優先にする
- 自動リセットは実装しない
- 実機のリセットと強制OFFは、毎回ユーザーの承認を得てから実行する

## ファームウェア

- `firmware/`を変更したら、`./esphome.sh config pc-power.yaml`と`./esphome.sh compile pc-power.yaml`を通してからコミットする
- ESPHomeとesphome-tailscaleのバージョンは固定している。上げるときは動作を確認する

## ハードウェア

- 回路は`hardware/tools/gen_schematic.py`を直して生成する。`.kicad_sch`を直接編集しない
- 部品の配置は`hardware/tools/gen_pcb.py`を直し、`hardware/route.sh`で配線し直す
- 変更したらERCとDRCを通し、`hardware/DESIGN.md`も合わせて直す
- PCIE-Switchにはライセンスの記載がない。回路図やコードをコピーせず、考え方だけを参考にする

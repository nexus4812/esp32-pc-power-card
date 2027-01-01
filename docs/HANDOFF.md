# 引き継ぎ資料: PC遠隔電源カード

作成: 2027-01-01 / 更新: 2027-01-01（試作を省く進め方に変更、工程0の設定を追加）

## 1. 目的

外出先から、OSが固まっていても自宅デスクトップPCを ON / 強制OFF / リセットでき、状態を確認できるようにする。
ESP32-S3をPCIe x1形状のカードに載せ、Tailscaleに直接参加させる。

## 2. 対象PC

- OS: Ubuntu / マザーボード: ASRock B450M Pro4（AM4、確定。再確認不要）
- Tailscale経由のSSHは設定済み。スマホのテザリングから接続を確認済み
- **この開発作業は対象PCの上で行う。** 再起動、電源断、ネットワーク設定の変更は作業中のセッションと遠隔接続を切る。実行前に必ずユーザーに確認する

## 3. 決定事項

| 項目 | 決定 | 理由 |
|---|---|---|
| マイコン | Seeed XIAO ESP32S3（Senseではない無印、ピンなし） | PSRAM 8MB、技適取得済み、外部アンテナ、小型でカードにそのまま載る |
| ファームウェア | ESPHome（ESP-IDF） | web_serverで画面とAPIが揃う |
| API仕様 | OpenAPIは作らない。YAMLとREADMEの表で足りる | 操作が少なく、二重管理になる |
| 接続 | esphome-tailscaleで直接tailnetに参加 | ポート開放も中継機も不要 |
| 操作 | ブラウザ。将来はAIからHTTP APIでも操作する。Home Assistantは使わない | 単体で完結させる |
| 給電 | スロットの3.3Vauxが主、USB-Cが予備と書き込み用 | ケース内で完結する |
| 設置 | PCIE1（最上段のx1スロット）。金具用の穴を開け、付けるかどうかは後で選べる | グラボと干渉しにくい |
| アンテナ | 初版はXIAO付属のものだけ。弱ければ金具と外付けを足す | まず簡単な形で試す |
| PC状態の判定 | スロットの通常3.3V | LEDの配線が不要 |
| 試作 | ブレッドボード試作は省き、XIAO単体で確認してから基板へ | 大きいリスクはブレッドボードでは防げない |

検討して外したもの: Wake-on-LAN（フリーズ時に無効）、ラズパイ（品薄、別途電源が必要）、ESP32-H2（Wi-Fiなし）、ESP32-S3-DevKitC-1-N8R8（販売終了）。

## 4. 要件

### 機能
- 電源ON: 0.2秒押す。**PCがOFFのときだけ有効**
- 強制OFF: 約6秒押す。確認あり
- リセット: 0.2秒押す。確認あり
- 「確認あり」は「Arm」を押してから10秒以内の実行だけを受け付ける形で実装
- 状態表示: 電源のON/OFF、PCの22番ポートの応答
- HTTP APIで状態を返す
- 後回し: 操作履歴、PCから送るCPU温度など、最終更新時刻
- 通常のシャットダウンはSSHで行う。**自動リセットは実装しない**（誤判定が危険）

### 安全（最優先）
- 起動、再起動、書き込み、停電復帰のときに絶対にボタンを押さない（出力はHIGHで押す。外付けプルダウンを付ける）
- 押す時間はESP32側で管理し、通信が切れても必ず離す
- 同時押しと連打を無視する
- ケース本来のボタンは並列でそのまま使える
- 操作画面にパスワードを付け、インターネットに公開しない

### 対象外
BIOS画面の操作、LUKSの入力、画面の確認、複数台への対応

## 5. ハードウェア情報

### PANEL1（公式マニュアル v1.1、27ページで確認）
```
上段: PLED+   PLED-   PWRBTN#  GND     （ピンなし）
下段: HDLED+  HDLED-  GND      RESET#  GND
      ↑1番ピン
```
基板の右下の角。PCIE1から遠いので、ケーブルは約50cmを見込む。

### PCIeスロット
- B10: 3.3Vaux（PCが切れていても出る想定。**未実測**）
- B8 / A9 / A10: 通常の3.3V（PCがONのときだけ）
- 3.3Vauxの規格上限は375mA（起動機能が有効なとき。無効なら20mA）

### BIOS設定（未実施。現地で画面を見て行う）
- Deep Sleep: Disabled
- PCIE Devices Power On: Enabled
- Restore on AC/Power Loss: Power On

### GPIO割り当て（実機では未検証）
| 用途 | XIAO | GPIO |
|---|---|---|
| PC状態の入力 | D3 | 4 |
| 電源ボタン | D4 | 5 |
| リセット | D5 | 6 |

D2（GPIO3）は起動モードに関わるピンなので避ける。

## 6. 未解決のリスク

1. **S3を3.3Vauxで動かした実例は見つかっていない。** 送信時のピークは約355mAで、上限に対して余裕が小さい。回路図では電流制限IC（最大約371mA）の後ろに1000µFを置いて対策した（`hardware/DESIGN.md`）。**3.3Vauxに直接つなげる容量は150µFまで**なので、大きなコンデンサをスロットに直結しない。足りなければ送信出力を下げる
2. **esphome-tailscaleは公開されて間もない非公式ソフト。** XIAOは動作確認済みリストにない。だめならTailscaleの入口だけ別の機器に任せる
3. 3.3VauxとUSB給電の**同時接続による逆流**。回路図ではLM66100で対策した。実物では未確認
4. ESP32をグラボの背面近くに置くことになるので、絶縁と高さに注意

## 7. 進め方と合格条件

- [x] **0. 設定作成**: `esphome config`と`compile`を通す（部品なしで可能）
- [ ] **1. XIAO単体**: USB給電。テザリングのスマホから画面を開き、操作できる
- [ ] **2. 放置テスト**: 3日間動かし、ルーターの再起動からも自力で復帰する
- [ ] **3. 基板設計**: KiCadで設計する（1、2と並行してよい）
  - [x] 回路図（ERCのエラーと警告は0）
  - [x] 部品配置と配線（DRCのエラーは0）
  - [ ] `hardware/DESIGN.md`の「発注の前に確認すること」
- [ ] **4. 発注**: 2に合格してから、JLCPCBなどにPCBAで発注。XIAOは手持ちを後から載せる
- [ ] **5. 基板単体の確認**: PCに挿す前に、USB給電と確認用LEDで行う
  - 電源のショートがないことをテスターで確認する
  - 電源を20回抜き差ししてもLEDが一度も光らない
  - 押している最中にWi-Fiを切っても時間どおりに消える
- [ ] **6. 実機**: 3.3Vauxの電圧と安定性を確認し、3操作が各10回連続で成功する
  - 接続前にPCのコンセントを抜く。極性はテスターで確認する（＋側をコレクタへ）

### 基板に入れる保険
- 3.3VauxがだめでもUSB給電で動くようにする
- 3.3Vauxをジャンパーで切り離せるようにする
- 確認用LEDと測定用の端子を付ける
- 電源とリセットの出力に10kΩの外付けプルダウンを付ける

## 8. 買う物

- Seeed XIAO ESP32S3 × 1（無印、ピンなし、アンテナ付属）: [秋月](https://akizukidenshi.com/catalog/g/g118078/) / [Amazon](https://www.amazon.co.jp/-/en/Seeed-Studio-ESP32S3-Supports-Arduino/dp/B0BYSB66S5)
- データ通信対応のUSB-Cケーブル、テスター（なければ）

## 9. 参考資料

| 資料 | 使いどころ |
|---|---|
| [PCIE-Switch](https://github.com/lingex/PCIE-Switch) | **回路の考え方の参考。** Wi-Fi + 3.3Vaux、USB切り替え、B8での状態判定。電源ボタンのみでリセットなし |
| [PCIe-PC-Power-Control-ESP32-H2](https://github.com/scavenrage/PCIe-PC-Power-Control-ESP32-H2) | リセット回路、ケースボタンとの並列接続、基板の発注条件 |
| [ESPHomePCPowerControl](https://github.com/Erriez/ESPHomePCPowerControlHomeAssistant) | ESPHomeでの短押しと長押し |
| [esphome-tailscale](https://github.com/Csontikka/esphome-tailscale) | Tailscale参加 |
| [B450M Pro4マニュアル](https://download.asrock.com/Manual/B450M%20Pro4.pdf) | ピン配置、BIOS |

ライセンス（2027-01-01確認）: H2版のハードウェアはCERN-OHL-P v2、ファームウェアはMIT。ESPHomePCPowerControlとesphome-tailscaleはMIT。
**PCIE-Switchにはライセンスの記載がない**ので、回路図やコードをそのままコピーせず、考え方だけを参考にして設計し直す。

## 10. リポジトリの決まり

- `firmware/`: ESPHomeの設定 / `hardware/`: KiCad
- `secrets.yaml`と`.esphome/`は**コミットしない**。`secrets.example.yaml`だけを置く

# RTK基準局モニター（鳥取大学・兵庫県立大学）

鳥取大学および兵庫県立大学の RTK-GNSS 基準局（Ntrip 配信）の稼働状況を定期監視し、GitHub Pages 上に公開するリポジトリです。

- **公開モニターページ**: https://1nakatan.github.io/tottori-rtk-monitor/

## 監視対象の基準局情報

各基準局の詳細や最新のお知らせ・注意事項については、それぞれの公式情報サイトをご確認ください。

| 基準局 | 設置場所 | サーバアドレス | ポート | マウントポイント（監視対象） | 公式情報サイト |
| --- | --- | --- | --- | --- | --- |
| **鳥取大学** | 湖山キャンパス 工学部機械棟屋上（鳥取市） | `gnss.mp.tottori-u.ac.jp` | `80` | `TTRU-RTCM3` | [鳥取大学RTK基準局](https://sites.google.com/tottori-u.ac.jp/rtk-info) |
| **兵庫県立大学** | 姫路工学キャンパス 6号館屋上（姫路市） | `160.15.13.32` | `80` | `UH-RTCM3` | [知能計測制御研 RTK-GNSS 用基準局](https://www.eng.u-hyogo.ac.jp/mse/mse13/research_rtk.html) |

### 1. 鳥取大学 RTK-GNSS 基準局

- **公式情報サイト**: https://sites.google.com/tottori-u.ac.jp/rtk-info
- **運用開始**: 2018年4月
- **設置場所**: 鳥取大学湖山キャンパス（鳥取市湖山町南4丁目101番地）工学部機械棟屋上
- **有効範囲の目安**: 湖山キャンパスを中心とするおおよそ半径 10 km 圏内
- **受信機 / アンテナ**: u-blox 社製 ZED-F9P（2周波） / JC Antenna 社製 JCA228F
- **基準局座標**: 北緯 35.51626651 度，東経 134.17209955 度，楕円体高 66.262 m（ジオイド高 35.7799 m）
- **配信設定**:
  - サーバアドレス: `gnss.mp.tottori-u.ac.jp`
  - 配信プロトコル / ポート: Ntrip / `80`
  - 認証ユーザ名 / パスワード: なし / なし
  - 更新頻度: 1 Hz
  - マウントポイント `TTRU-RTCM3`（監視対象）: RTCM_V3（1005, 1077, 1087, 1097, 1127, 1230）／対応衛星: GPS, GLONASS, Galileo, BeiDou
  - マウントポイント `TTRU-RAW`（参考）: UBX-RXM-RAWX, UBX-RXM-SFRBX／対応衛星: GPS, GLONASS, Galileo, QZSS, BeiDou

### 2. 兵庫県立大学 RTK-GNSS 基準局（知能計測制御研究室）

- **公式情報サイト**: https://www.eng.u-hyogo.ac.jp/mse/mse13/research_rtk.html
- **運用開始**: 2021年2月10日
- **設置場所**: 兵庫県立大学姫路工学キャンパス（兵庫県姫路市書写 2167）6号館屋上
- **有効範囲の目安**: 姫路工学キャンパスを中心とする半径 10 km 圏内
- **受信機 / アンテナ**: u-blox 社製 ZED-F9P（2周波） / Tallysman 社製 VP6250
- **基準局座標**: 北緯 34.87671383 度，東経 134.649385996 度，楕円体高 111.4738 m
- **配信設定**（鳥取大学 制御・ロボティクス研究室運用のサーバを利用して配信）:
  - サーバアドレス: `160.15.13.32`
  - 配信プロトコル / ポート: Ntrip / `80`
  - 認証ユーザ名 / パスワード: なし / なし
  - 更新周期: 1 Hz
  - マウントポイント `UH-RTCM3`（監視対象）: RTCM3（1005, 1077, 1087, 1097, 1127, 1230）／対応衛星: GPS, GLONASS, Galileo, BeiDou

## 監視の仕組み

毎時17分頃に GitHub の標準 Linux ランナーが Ntrip v1 で `TTRU-RTCM3` と `UH-RTCM3` を各最大30秒受信します。公開ページには各基準局の位置と最新の受信結果を表示します。CRC が有効な観測メッセージ（1077、1087、1097、1127）が1件以上あれば受信成功です。初回失敗時は5秒後に再試行し、その結果もページに公開します。ページは最終確認から2時間で更新遅延を表示します。公開ファイルは静的 HTML と最新の統計 JSON です。

## セットアップ

リポジトリのルートに展開し、GitHub の `Settings → Pages → Build and deployment → Source` を `GitHub Actions` に設定します。デフォルトブランチに配置後、Actions の「Monitor Tottori RTK and publish」で `Run workflow` を選びます。公開 URL は実行結果の `github-pages` 環境に表示されます。

# 鳥取大学 RTK基準局の稼働状況

リポジトリのルートに展開し、GitHubの Settings → Pages → Build and deployment → Source を GitHub Actions に設定します。デフォルトブランチに配置後、Actions の「Monitor Tottori RTK and publish」で Run workflow を選びます。公開URLは実行結果の github-pages 環境に表示されます。

毎時17分頃にGitHubの標準Linuxランナーが Ntrip v1 で TTRU-RTCM3 と UH-RTCM3 を各最大30秒受信します。公開ページには各基準局の位置と最新の受信結果を表示します。CRCが有効な観測メッセージ（1077、1087、1097、1127）が1件以上あれば受信成功です。初回失敗時は5秒後に再試行し、その結果もページに公開します。ページは最終確認から2時間で更新遅延を表示します。公開ファイルは静的HTMLと最新の統計JSONです。

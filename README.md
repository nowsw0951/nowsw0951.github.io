# YuruPuz Studio 公式サイト

YuruPuz Studioのゲームを紹介する、GitHub Pages向けの静的サイトです。
「ミチコがバイトでシェイプアップ」と「みちすじパズル ～みちコネ～」の配信先へ案内します。
ルートは英語、`jp/`は日本語です。

## ページ構成

| 内容 | 英語 | 日本語 |
|---|---|---|
| スタジオ・作品一覧 | `/` | `/jp/` |
| ミチコ：紹介・遊び方 | `/mbos/` | `/jp/mbos/` |
| ミチコ：アイテムガイド | `/mbos/guide/` | `/jp/mbos/guide/` |
| ミチコ：攻略ヒント | `/mbos/tips/` | `/jp/mbos/tips/` |
| みちすじパズル：作品紹介 | `/michisuji/` | `/jp/michisuji/` |
| みちすじパズル：プレスキット | `/michisuji-presskit/` | `/jp/michisuji-presskit/` |

みちすじパズルの表示用WebP・MP4は `assets/michisuji/` に、掲載用の原寸画像・GIF・フルHD映像・紹介文は `michisuji-presskit/assets/` にあります。一括ZIPには同じ画像・GIF・テキストと、日英西の720p映像を収録しています。更新時はZIP本体と日英のリンク、容量表記、`.gitignore` の対象ファイルを合わせて変更してください。

## ローカルで確認

```powershell
python -m http.server 8081 --bind 127.0.0.1
```

`http://127.0.0.1:8081/jp/`を開きます。リンクをサイトルートから指定しているため、HTTPサーバーで確認してください。

## 編集・画像の差し替え

- `assets/home.css`：スタジオトップと共通スタイル。
- `assets/mbos.css`：ミチコの紹介・アイテムガイド・攻略ページのスタイル。
- `assets/mbos.js`：アイテム検索、項目への直接リンク、同じ節を保つ言語切り替え。
- `scripts/build_mbos.py`：Python標準ライブラリーによる日英6ページの生成処理。
- `scripts/mbos-media.json`：日英カバー・ゲーム画面の配置先、代替テキスト、キャプション。

生成済みHTMLを同梱しているため、GitHub Pagesや閲覧時のビルドは不要です。
本文を変更して再生成する場合は、別管理の制作用資料をローカルの`docs/`に配置してから、`python scripts/build_mbos.py`を実行します。
生成済みHTMLへの直接編集は再生成で上書きされます。

画像は`assets/mbos/`に配置しています。日英のゲーム画面は`assets/mbos/screenshots/`、カバーは`assets/mbos/marketing/`です。
別のファイル名やキャプションを使う場合は、`scripts/mbos-media.json`を更新して再生成してください。
画像の縦横比は維持し、クリックで原寸を表示します。

## 公開対象

GitHub Pagesは`main`のルートを配信します。
制作用資料、資料同期用スクリプト、ローカル検証・バックアップはGitの対象に含めません。
`_config.yml`でも制作用フォルダーとスクリプトをサイト出力から除外しています。
ゲームのクレジットは各言語の紹介ページに掲載しています。

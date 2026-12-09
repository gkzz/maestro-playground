# GitHub Actions

## CI

PR では `Lint` を実行します。`Test` と `E2E` は `docs/**` と Markdown ファイルだけを変更した PR では起動しません。

`Lint` では workflow、shell script、Maestro flow などの構文を確認します。

`Test` ではスクリーンショットレポート生成処理の Python 単体テストを実行します。対象ファイルを変更した PR、`main` への push、手動実行で起動します。

PR の `E2E` では Android 17 で `unicode` を日本語・英語で実行します（2ジョブ）。月曜 05:23（日本時間）の週次実行では Android 17 と iOS 27.0（iPhone 18 Pro）を日本語・英語で検証します（4ジョブ）。macOS ランナーの割り当てが不安定なため、当面 iOS の自動実行は週次に限ります。[GitHub Community の報告](https://github.com/orgs/community/discussions/211885)

手動実行（`workflow_dispatch`）の既定は Android 17 と iOS 27 の日本語です。`platform` に `all` / `android` / `ios` を指定すると、選択したプラットフォームで `settings` / `wikipedia` / `unicode` の3フローを実行します。`ios_configuration` では iOS 27.0 または iOS 26.2（iPhone 17 Pro）を選べます。どちらも日本語（`ja`）と英語（`en`）に対応します。

Maestro CLI のバージョン、Emulator / Simulator の設定、Settings / Wikipedia のフロー、アプリのダウンロード・インストール処理を変更した場合は、マージ前に同じブランチから `platform: all` で手動実行し、全6フローの成功を確認します。

CI の構成については [ARCHITECTURE.md](./ARCHITECTURE.md) の `CI` を参照してください。

Maestro のテスト結果はローカルと同じ `artifacts/maestro/<platform>/<flow>` に出力します。CI での保存方法については [ARCHITECTURE.md](./ARCHITECTURE.md) の `Artifacts` を参照してください。

## Flutter の更新 PR

Renovate は mise の標準対応を使い、Flutter の安定版バージョンと lockfile を同時に更新します。Flutter の自動マージは無効です。

Flutter の更新 PR では Android の `unicode` を自動実行します。iOS は同じブランチから `platform: ios` で手動実行し、両プラットフォームの成功を確認してからマージします。Flutter の更新に伴って必要な SDK / NDK が変わった場合は、その PR で設定も調整します。

手動実行では `android_configuration` で Android 17（API `37.0`、`google_apis_ps16k`）または Android 16（API `36`、`google_apis`）を選びます。どちらも日本語（`ja`）と英語（`en`）に対応します。アプリのビルドにはどちらも compile SDK 36 を使います。Emulator 本体の固定と Renovate による管理は、別の PR で扱います。

## Unicode フローの画像比較

日本語の基準画像は [Android 16 CI 実行 #41563686593](https://github.com/gkzz/maestro-playground/actions/runs/41563686593) と
[iOS 26 CI 実行 #41559360999](https://github.com/gkzz/maestro-playground/actions/runs/41559360999) のキャプチャから作成しました。
CI の `unicode` ジョブは、OS バージョンとロケールに対応する基準画像を使います。PR と週次実行では基準画像が必須です。手動実行で対応する画像がない場合は撮影のみを行います。基準画像の作成手順は [開発ガイド](DEVELOPMENT.md) を参照してください。
CI では、既存の Emulator / Simulator のセットアップで `E2E_LOCALE` を適用します。
ローカルでのキャプチャと比較の手順は [DEVELOPMENT.md](./DEVELOPMENT.md) を参照してください。

## 画像比較サマリー

E2E は、mise の設定とロックファイルで固定した公式 Maestro CLI 2.13.0 を使います。PR・週次・手動実行では、テストジョブが終わると同じリビジョンの `Screenshot report` workflow が Job Summary を生成します。OS・バージョン・ロケールごとに、`assertScreenshot` の結果、設定したしきい値、元の E2E artifact のダウンロードリンクを表示します。

基準画像がなく、Maestro が比較をスキップした場合は未比較と表示します。`commands.json` や実行結果を取得できない場合はサマリーに理由を表示し、レポートジョブを失敗させます。画像比較の失敗は元の E2E ジョブでも確認できます。

GitHub にログインし、閲覧権限のある E2E 実行を開きます。Job Summary で対象の OS・バージョン・ロケールのリンクを選ぶと、Maestro artifact を ZIP で取得できます。保持期間は1日です。

### ZIP の収録内容

Android 17・日本語の `maestro-android-unicode-17-ja.zip` を展開した例です。
収録内容は OS、ロケール、テストの実行結果によって異なります。途中で失敗した実行の ZIP には、生成済みのファイルだけが入ります。

```text
.
├── android/
│   ├── commands.json
│   ├── logs/
│   │   ├── device-logcat.txt
│   │   └── maestro.log
│   ├── manifest.json
│   └── takeScreenshot/
│       ├── android-unicode-field-ja.png
│       └── android-unicode-input-ja.png
├── android-unicode-field-ja-baseline-state.txt
└── maestro.log
```

- `commands.json` は Maestro のコマンド実行結果。Job Summary はここからアサーションの結果と設定しきい値を読み取る。
- `takeScreenshot/` はフロー内で撮影した画像の保存先。Maestro が差分画像（`*_diff.png`）を生成した場合は ZIP にも収録する。基準画像はアップロード時に除外する。
- `*-baseline-state.txt` の `present` は基準画像あり、`absent` は基準画像なしを示す。`absent` の場合、Job Summary は `commands.json` で比較のスキップも確認してから未比較と表示する。状態ファイルがない場合、複数ある場合、値が不正な場合は結果を取得できない旨を表示する。
- `android/manifest.json` は Maestro が出力したファイルの一覧。`android/logs/maestro.log` はその一覧に記録される実行ログで、`android/logs/device-logcat.txt` は端末ログ。
- ZIP 直下の `maestro.log` は、Android CI が `deviceInfo` 取得中のデバイスサーバー切断を検出し、再実行を判断する際に参照するログ。

サマリーに表示するしきい値は、比較を合格とするための設定値です。実測一致率と、`assertScreenshot` が比較に使った実画像の取得は [Issue #79](https://github.com/gkzz/maestro-playground/issues/79) で扱います。

Android の CI は、今回の Maestro ログに `deviceInfo` 取得中のデバイスサーバー切断が記録されていた場合、同じフローを1回だけ再実行します。実行前に既存のログを `maestro-previous-run.log` に退避し、再実行時は初回のログを `maestro-first-attempt.log` として artifact に残します。

初回失敗時の UI 階層に Pixel Launcher または System UI の応答停止ダイアログが記録されていた場合は、ダイアログが消えたことを UI 階層で確認してから、同じフローを1回だけ再実行します。初回のログ、スクリーンショット、UI 階層は `first-attempt-maestro-android-*` artifact に保存します。ダイアログが残る場合や、通常の要素未検出や画像の不一致が起きた場合は、初回の結果を返します。

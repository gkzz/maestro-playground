# GitHub Actions

## CI

PR では `Lint` を実行します。`Test` と `E2E` は `docs/**` と Markdown ファイルだけを変更した PR では起動しません。

`Lint` では workflow、shell script、Maestro flow などの構文を確認します。

`Test` ではスクリーンショットレポート生成処理の Python 単体テストを実行します。対象ファイルを変更した PR、`main` への push、手動実行で起動します。

PR の `E2E` では、Android 17 と iOS 27.0（iPhone 18 Pro）で `unicode` を日本語・英語で実行します（4ジョブ）。週次実行は月曜 05:23（日本時間）に Android 16/17 と iOS 26/27 を日本語・英語で検証します（8ジョブ）。手動実行（`workflow_dispatch`）の既定は Android 17 と iOS 27 の日本語です。`platform` に `all` / `android` / `ios` を指定すると、選択したプラットフォームで `settings` / `wikipedia` / `unicode` の3フローを実行します。`ios_configuration` では iOS 27.0 または iOS 26.2（iPhone 17 Pro）を選べます。どちらも日本語（`ja`）と英語（`en`）に対応します。

Maestro CLI のバージョン、Emulator / Simulator の設定、Settings / Wikipedia のフロー、アプリのダウンロード・インストール処理を変更した場合は、マージ前に同じブランチから `platform: all` で手動実行し、全6フローの成功を確認します。

CI の構成については [ARCHITECTURE.md](./ARCHITECTURE.md) の `CI` を参照してください。

Maestro のテスト結果はローカルと同じ `artifacts/maestro/<platform>/<flow>` に出力します。CI での保存方法については [ARCHITECTURE.md](./ARCHITECTURE.md) の `Artifacts` を参照してください。

## Flutter の更新 PR

Renovate は mise の標準対応を使い、Flutter の安定版バージョンと lockfile を同時に更新します。Flutter の自動マージは無効です。

Flutter の更新 PR でも、Android / iOS の `unicode` を自動実行します。両 OS の成功を確認してからマージします。Flutter の更新に伴って必要な SDK / NDK が変わった場合は、その PR で設定も調整します。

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
│   ├── commands.json // コマンド実行結果。Job Summary はアサーション結果と設定しきい値を参照。
│   ├── logs/
│   │   ├── device-logcat.txt // 端末ログ。
│   │   └── maestro.log // manifest.json に記載される実行ログ。
│   ├── manifest.json // Maestro の出力ファイル一覧。
│   └── takeScreenshot/ // フローの撮影画像。
│       ├── android-unicode-field-ja.png
│       └── android-unicode-input-ja.png
├── android-unicode-field-ja-baseline-state.txt // 基準画像の有無（present / absent）。
└── maestro.log // Android CI がデバイスサーバー切断による再実行の判定に使うログ。
```

**注釈**

- `commands.json` の比較しきい値
  - `commands.json` から読み取るしきい値は、比較を合格とするための設定値です。
    - 実測一致率と、`assertScreenshot` が比較に使った実画像の取得は [Issue #79](https://github.com/gkzz/maestro-playground/issues/79) で扱います。
- `takeScreenshot/` に入る画像
  - 「東京」を保存してアプリを再起動し、`Input/Keyboard` を開き直して入力欄に「東京」が表示されることを確認した直後に撮影します。[Android の Unicode フロー](../.maestro/unicode/android.yml#L19-L30)
  - `android-unicode-field-ja.png` は `cropOn` で切り出した `textInput` の入力欄です。
  - `android-unicode-input-ja.png` は画面全体です。
  - Maestro が差分画像（`*_diff.png`）を生成した場合は、ここに収録します。基準画像はアップロード時に除外します。
- `android-unicode-field-ja-baseline-state.txt` と Job Summary の表示
  - Job Summary は、状態ファイルが `absent` で、`commands.json` で比較のスキップを確認できた場合に「未比較」と表示します。
  - 状態ファイルが欠落・重複している場合や値が不正な場合は、結果を取得できない旨を表示します。
- ZIP 直下の `maestro.log` と Android CI の再実行
  - 今回の Maestro ログに `deviceInfo` 取得中のデバイスサーバー切断が記録されていた場合、同じフローを1回だけ再実行します。
  - 実行前に既存のログを `maestro-previous-run.log` に退避し、再実行時は初回のログを `maestro-first-attempt.log` として artifact に残します。
- Android CI の応答停止時の再実行
  - 初回失敗時の UI 階層に Pixel Launcher または System UI の応答停止ダイアログが記録されていた場合は、ダイアログが消えたことを UI 階層で確認してから、同じフローを1回だけ再実行します。
  - 初回のログ、スクリーンショット、UI 階層は `first-attempt-maestro-android-*` artifact に保存します。ダイアログが残る場合や、通常の要素未検出や画像の不一致が起きた場合は、初回の結果を返します。

#### ZIP 内のファイル例

`android/commands.json` の `assertScreenshotCommand` には、比較しきい値 `99.5` と切り出し対象の `textInput` が記録されています。対応する実行結果は `"status" : "COMPLETED"` です。

```text
    "assertScreenshotCommand" : {
      "path" : "${SCREENSHOT_BASELINE}",
      "thresholdPercentage" : "99.5",
      "cropOn" : {
        "idRegex" : "textInput",
```

`android/takeScreenshot/` に収録された画像です。

| `android-unicode-field-ja.png` | `android-unicode-input-ja.png` |
| --- | --- |
| <img src="images/maestro-android-unicode-17-ja/android-unicode-field-ja.png" alt="東京と表示された入力欄" width="320"> | <img src="images/maestro-android-unicode-17-ja/android-unicode-input-ja.png" alt="入力欄に東京が表示された Android アプリの全画面" width="180"> |

`android-unicode-field-ja-baseline-state.txt` の内容は `present` です。

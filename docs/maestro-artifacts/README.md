# Maestro artifact ZIP の収録内容

Android 17・日本語の実行で生成された `maestro-android-unicode-17-ja.zip` の例です。収録内容は OS、ロケール、実行結果によって変わります。途中で失敗した場合は、生成済みのファイルだけが入ります。

```text
.
├── android/
│   ├── commands.json // コマンドの実行結果
│   ├── logs/
│   │   ├── device-logcat.txt // 端末ログ
│   │   └── maestro.log // Maestro の実行ログ
│   ├── manifest.json // Maestro の出力ファイル一覧
│   └── takeScreenshot/
│       ├── android-unicode-field-ja.png
│       └── android-unicode-input-ja.png
├── android-unicode-field-ja-baseline-state.txt // 基準画像の有無（present / absent）
└── maestro.log // Android CI が切断時の再実行判定に使うログ
```

## 比較結果としきい値

Job Summary は `android/commands.json` から比較結果と合格しきい値を読み取ります。この例では、`metadata.status` は `COMPLETED` で、Job Summary には `PASS` と表示されます。しきい値と切り出し対象は次のように記録されます。

```text
    "assertScreenshotCommand" : {
      "path" : "${SCREENSHOT_BASELINE}",
      "thresholdPercentage" : "99.5",
      "cropOn" : {
        "idRegex" : "textInput",
```

Job Summary の `Match` 列には、しきい値を下回ったときに Maestro が記録した実測一致率を表示します。成功時や画像サイズの不一致など、実測値を取得できない場合は `N/A` と表示します。`Threshold` 列には合格しきい値を表示します。

## 撮影画像

「東京」を保存してアプリを再起動します。`Input/Keyboard` を開き直し、入力欄に「東京」が表示されたことを確認してから2枚を撮影します。[Android の Unicode フロー](../../.maestro/unicode/android.yml#L19-L30)

| `android-unicode-field-ja.png` | `android-unicode-input-ja.png` |
| --- | --- |
| `cropOn` で切り出した `textInput` の入力欄 | 画面全体 |
| <img src="images/maestro-android-unicode-17-ja/android-unicode-field-ja.png" alt="東京と表示された入力欄" width="320"> | <img src="images/maestro-android-unicode-17-ja/android-unicode-input-ja.png" alt="入力欄に東京が表示された Android アプリの全画面" width="180"> |

比較に失敗したときの差分画像は `android/assert-screenshot/` に入ります。基準画像はアップロード時に除外します。

## 実測一致率と比較に使った画像

Android 17・英語、Maestro CLI 2.13.0 で Unicode Flow を実行しました。合格しきい値は 99.5% です。

| CI の実行 | `android/commands.json` の結果 | 実測一致率 |
| --- | --- | --- |
| [通常の基準画像](https://github.com/gkzz/maestro-playground/actions/runs/49925160908) | `assertScreenshotCommand` が `COMPLETED` | 記録なし |
| [同じサイズの黒い画像](https://github.com/gkzz/maestro-playground/actions/runs/50076498947) | `assertScreenshotCommand` が `FAILED` | 0.0% |
| [基準画像なし](https://github.com/gkzz/maestro-playground/actions/runs/50076517923) | `runFlowCommand` が `SKIPPED`。比較の実行記録なし | 未比較 |

成功時は `thresholdPercentage` に設定値の `"99.5"` が残ります。実測一致率は `commands.json` と両方の `maestro.log` のいずれにもありません。画像サイズが異なる場合は、[CLI の実装](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.13.0/maestro-orchestra/src/main/java/maestro/orchestra/Orchestra.kt#L758-L785) ではサイズの不一致を報告し、実測値を返しません。

### 不一致時の出力

検証用ブランチで基準画像と同じサイズの黒い PNG を生成し、`E2E_SCREENSHOT_BASELINE` に指定しました。Android ジョブは想定どおり失敗し、レポートジョブは成功しました。

`android/commands.json` では、`assertScreenshotCommand` の `metadata.error.message` に `threshold not met, current: 0.0%` と記録されました。親の `runFlowCommand` にも同じエラーがあるため、集計時は比較コマンドだけを対象にします。

標準出力、ZIP 直下の `maestro.log`、`android/logs/maestro.log` にも `current: 0.0%` がありました。標準エラーにはありませんでした。標準出力と標準エラーを個別に保存したのは検証用ブランチだけです。

`android/manifest.json` に記録された PNG は次の5枚です。比較に使った入力欄の実画像そのものは含まれていません。

| 種別 | `android/` からの相対パス | 内容 |
| --- | --- | --- |
| `SCREENSHOT_DIFF` | `assert-screenshot/step-018-assertScreenshot-diff.png` | 入力欄の差分（996 × 147） |
| `SCREENSHOT` | `screenshots/step-018-assertScreenshot.png`、`screenshots/step-017-runFlow.png` | 失敗時の全画面（1080 × 2424） |
| `TAKE_SCREENSHOT` | `takeScreenshot/android-unicode-field-en.png`、`takeScreenshot/android-unicode-input-en.png` | 比較前に撮影した入力欄と全画面 |

### Maestro CLI のバージョンと差分画像の保存先

[2.11.0](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.11.0/maestro-orchestra/src/main/java/maestro/orchestra/Orchestra.kt#L705) は基準画像と同じディレクトリに `*_diff.png` を保存します。[2.12.0](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.12.0/maestro-orchestra/src/main/java/maestro/orchestra/Orchestra.kt#L744-L750) では実行結果のバンドルに差分画像を保存する処理が加わりました。バンドルがない場合は従来の保存先を使います。

バンドル内の差分画像の保存先は [2.12.0](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.12.0/maestro-orchestra/src/main/kotlin/maestro/orchestra/debug/BundleLayout.kt#L49)、[2.13.0](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.13.0/maestro-orchestra/src/main/kotlin/maestro/orchestra/debug/BundleLayout.kt#L49)、[2.14.0](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.14.0/maestro-orchestra/src/main/kotlin/maestro/orchestra/debug/BundleLayout.kt#L49) で共通の `assert-screenshot/` です。

### 比較用の一時画像と代替手段

[ScreenshotMatch.kt](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.13.0/maestro-orchestra/src/main/java/maestro/orchestra/ScreenshotMatch.kt#L24-L70) は同じサイズの画像の一致率を計算します。[Orchestra.kt](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.13.0/maestro-orchestra/src/main/java/maestro/orchestra/Orchestra.kt#L720-L780) は成功すると値を出力せずに戻ります。Maestro は比較用の画像を一時 PNG として保存します。`deleteOnExit()` で、JVM の正常終了時にこのファイルを削除するよう登録します。実画像をそのまま artifact に保存する処理はありません。

成功例の `android/manifest.json` にある PNG は `TAKE_SCREENSHOT` の2枚だけです。ログでは入力欄の撮影が 23:05:58.081 に完了し、比較が 23:05:58.102 に始まっています。入力欄の PNG と比較時の画像が同一とは限りません。

成功時も含めて公式の実測値と比較画像を保存するには、Maestro 側でコマンドのメタデータと artifact への出力を追加する方法があります。Pillow で別撮りの入力欄を比較する場合は、Job Summary に「独自計算」と明記し、Maestro の合否判定とは分けて表示します。

## 基準画像の状態

英語版の検証では、CI の作業用コピーから既定の基準画像を外しました。状態ファイルは `absent` で、PNG は別撮りの2枚だけでした。手動実行では基準画像が任意のため、Android ジョブは成功しました。[mise タスク](../../.config/mise/config.toml) では `E2E_REQUIRE_SCREENSHOT_BASELINE=true` の場合、基準画像がないと Flow 終了後に失敗します。

冒頭で紹介した日本語版の ZIP では、`android-unicode-field-ja-baseline-state.txt` は `present`（基準画像あり）です。`absent`（基準画像なし）の場合は、`commands.json` でも比較のスキップを確認できれば Job Summary に「未比較」と表示します。状態ファイルの欠落、重複、不正な値があれば、結果を取得できない旨を表示します。

## Android CI の再実行

### デバイスサーバーの切断

ZIP 直下の `maestro.log` に `deviceInfo` 取得中の切断が記録されていれば、同じフローを1回だけ再実行します。実行前のログは `maestro-previous-run.log` に退避します。再実行時は、初回のログを `maestro-first-attempt.log` として残します。

### Pixel Launcher または System UI の応答停止

初回失敗時の UI 階層に応答停止ダイアログがあれば、消えたことを確認してから同じフローを1回だけ再実行します。初回のログ、スクリーンショット、UI 階層は `first-attempt-maestro-android-*` artifact に保存します。ダイアログが残る場合、通常の要素未検出、画像の不一致では、初回の結果を返します。

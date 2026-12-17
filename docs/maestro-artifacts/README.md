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

実測一致率と `assertScreenshot` が比較に使った実画像の取得は、[Issue #79](https://github.com/gkzz/maestro-playground/issues/79) で扱います。

## 撮影画像

「東京」を保存してアプリを再起動します。`Input/Keyboard` を開き直し、入力欄に「東京」が表示されたことを確認してから2枚を撮影します。[Android の Unicode フロー](../../.maestro/unicode/android.yml#L19-L30)

| `android-unicode-field-ja.png` | `android-unicode-input-ja.png` |
| --- | --- |
| `cropOn` で切り出した `textInput` の入力欄 | 画面全体 |
| <img src="images/maestro-android-unicode-17-ja/android-unicode-field-ja.png" alt="東京と表示された入力欄" width="320"> | <img src="images/maestro-android-unicode-17-ja/android-unicode-input-ja.png" alt="入力欄に東京が表示された Android アプリの全画面" width="180"> |

Maestro が差分画像（`*_diff.png`）を生成した場合は、`takeScreenshot/` に入ります。基準画像はアップロード時に除外します。

## 実測一致率と比較に使った画像

[調査 #79](https://github.com/gkzz/maestro-playground/issues/79) では、[Android 17・英語の成功例](https://github.com/gkzz/maestro-playground/actions/runs/49925160908) の `maestro-android-unicode-17-en` を確認しました。ZIP 直下の `maestro.log` に記録された Maestro CLI は 2.13.0 です。

| 条件 | 分かったこと | 根拠 |
| --- | --- | --- |
| 比較成功 | `android/commands.json` に `metadata.status = COMPLETED` と `thresholdPercentage = "99.5"` があり、実測一致率はありません。ZIP 内の両方の `maestro.log` にも実測値はありません。 | CI の artifact |
| 同じサイズでしきい値未満 | 例外メッセージに `current: …%` が入り、差分画像を生成します。 | CLI の実装 |
| 画像サイズが異なる | サイズの不一致を報告します。実測一致率はありません。 | CLI の実装 |
| 基準画像なし | Unicode Flow が比較をスキップします。`E2E_REQUIRE_SCREENSHOT_BASELINE=true` なら Flow 終了後にタスクが失敗します。 | [Flow](../../.maestro/unicode/android.yml) と [mise タスク](../../.config/mise/config.toml) |

[ScreenshotMatch.kt](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.13.0/maestro-orchestra/src/main/java/maestro/orchestra/ScreenshotMatch.kt#L24-L70) は同じサイズの画像の一致率を計算します。[Orchestra.kt](https://github.com/mobile-dev-inc/Maestro/blob/cli-2.13.0/maestro-orchestra/src/main/java/maestro/orchestra/Orchestra.kt#L720-L780) は成功すると値を出力せずに戻ります。Maestro は比較用の画像を一時 PNG として保存します。`deleteOnExit()` で、JVM の正常終了時にこのファイルを削除するよう登録します。実画像をそのまま artifact に保存する処理はありません。

成功例の `android/manifest.json` にある PNG は `TAKE_SCREENSHOT` の2枚だけです。ログでは入力欄の撮影が 23:05:58.081 に完了し、比較が 23:05:58.102 に始まっています。入力欄の PNG と比較時の画像が同一とは限りません。

### CI での追加確認

不一致と基準画像なしの実行結果は未確認です。Android 17・英語の基準画像を複製し、サイズを変えずに画像全体を黒で塗りつぶします。加工した画像のパスを `E2E_SCREENSHOT_BASELINE` に指定します。Unicode Flow を実行し、一致率が合格しきい値の 99.5% を下回ることを確認します。標準出力・標準エラー、両ログ、`commands.json` のどこに `current:` が残るかを調べます。`manifest.json` の PNG 一覧も確認します。基準画像なしの確認では、環境変数が空でも既定の画像が選ばれるため、CI の作業用コピーから対象の基準画像を外します。

成功時も含めて公式の実測値と比較画像を保存するには、Maestro 側でコマンドのメタデータと artifact への出力を追加する方法があります。Pillow で別撮りの入力欄を比較する場合は、Job Summary に「独自計算」と明記し、Maestro の合否判定とは分けて表示します。

## 基準画像の状態

冒頭で紹介した日本語版の ZIP では、`android-unicode-field-ja-baseline-state.txt` は `present`（基準画像あり）です。`absent`（基準画像なし）の場合は、`commands.json` でも比較のスキップを確認できれば Job Summary に「未比較」と表示します。状態ファイルの欠落、重複、不正な値があれば、結果を取得できない旨を表示します。

## Android CI の再実行

### デバイスサーバーの切断

ZIP 直下の `maestro.log` に `deviceInfo` 取得中の切断が記録されていれば、同じフローを1回だけ再実行します。実行前のログは `maestro-previous-run.log` に退避します。再実行時は、初回のログを `maestro-first-attempt.log` として残します。

### Pixel Launcher または System UI の応答停止

初回失敗時の UI 階層に応答停止ダイアログがあれば、消えたことを確認してから同じフローを1回だけ再実行します。初回のログ、スクリーンショット、UI 階層は `first-attempt-maestro-android-*` artifact に保存します。ダイアログが残る場合、通常の要素未検出、画像の不一致では、初回の結果を返します。

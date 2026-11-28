# Architecture

## Repository Overview

ローカルと CI で同じバージョンの `maestro-cli` を使用し、Maestro の実行とテスト環境のセットアップで同じ処理を利用できる構成にしています。

Maestro の実行コマンドや引数は [.config/mise/config.toml](../.config/mise/config.toml) の task にまとめています。

ローカルでは Makefile を入口として mise task やセットアップスクリプトを呼び出し、CI では GitHub Actions から直接呼び出します。

Android Emulator / iOS Simulator のセットアップ処理の実体は [.config/mise/config.toml](../.config/mise/config.toml) や [Makefile](../Makefile) には含めず、[utils/setup/](../utils/setup/) のスクリプトにまとめています。ローカルでは Makefile の target からそれらのスクリプトを呼び出します。

> [!NOTE]
> iOS の実行は macOS 環境が必要です（Linux / Windows / WSL では非対応）。CI では GitHub Actions (macOS runner) を使用します。

```mermaid
flowchart TB
  developer[Developer]
  ci[GitHub Actions]

  make[Makefile]
  mise[.config/mise/config.toml]
  flows[.maestro flows]
  setup[utils/setup/android and utils/setup/ios scripts]
  local[local/android.env]
  apps[e2e app scripts]
  artifacts[artifacts/maestro]

  developer --> make
  make --> mise
  make --> setup
  make --> apps

  ci --> mise
  ci --> setup
  ci --> apps

  local -. Android only .-> mise
  local -. Android only .-> apps

  mise --> flows
  mise --> artifacts
```

## Using mise Tasks in Local and CI

Maestro の実行コマンドや引数は [.config/mise/config.toml](../.config/mise/config.toml) の task にまとめています。

ローカルでは [Makefile](../Makefile) をラッパーとして使い、用途ごとの target から mise task を呼び出します。

CI では [e2e.yml](../.github/workflows/e2e.yml) から mise task を直接実行し、flow などの値は job や matrix から渡します。

```mermaid
flowchart TB
  mise[.config/mise/config.toml<br/>Maestro tasks]

  subgraph Local
    developer[Developer]
    make[Makefile]

    developer --> make --> mise
  end

  subgraph CI
    workflow[e2e.yml]
    workflow --> mise
  end

  mise --> maestro[Maestro CLI]
```

## Runtime Setup

セットアップ処理の実体は [utils/setup/android/](../utils/setup/android/) と [utils/setup/ios/](../utils/setup/ios/) に置きます。

ローカルでは [Makefile](../Makefile) の target を入口にします。

```mermaid
flowchart TB
  developer[Developer]
  make[Makefile]
  androidSdk[utils/setup/android/android-sdk.sh]
  androidAvd[utils/setup/android/android-avd.sh]
  androidEmulator[utils/setup/android/android-emulator.sh]
  iosSimulator[utils/setup/ios/ios-simulator.sh]

  developer --> make
  make --> androidSdk
  make --> androidAvd
  make --> androidEmulator
  make --> iosSimulator
```

## CI

Pull Request では `Lint` を実行します。`Test` と `E2E` は `docs/**` と Markdown ファイルだけを変更した PR では起動しません。

### Workflows

```mermaid
flowchart TB
  pr[Pull Request]
  dispatch[workflow_dispatch: platform・OS・ロケールを選択]
  schedule[週次実行]

  subgraph lint[Lint]
    actionlint[actionlint]
    shell[shell-check-syntax]
    syntax[maestro-check-syntax]
    renovate[renovate-validate-config]
  end

  subgraph test[Test]
    screenshotTests[スクリーンショットレポートの Python 単体テスト]
  end

  subgraph e2e[E2E]
    androidSettings[Android / settings]
    androidWikipedia[Android / wikipedia]
    androidUnicode[Android / unicode]
  end

  subgraph iosE2E[E2E: iOS]
    iosSettings[iOS / settings]
    iosWikipedia[iOS / wikipedia]
    iosUnicode[iOS / unicode]
  end

  pr --> lint
  pr --> test
  pr -->|Android 17 / ja・en| androidUnicode
  pr -->|iOS 27 / ja・en| iosUnicode
  schedule -->|Android 16・17 / ja・en| androidUnicode
  schedule -->|iOS 26・27 / ja・en| iosUnicode
  dispatch -->|all / android| e2e
  dispatch -->|all / ios| iosE2E
```

`Lint` では workflow、shell script、Maestro flow などの構文を確認します。

`Test` は対象ファイルを変更した PR、`main` への push、手動実行で起動します。

PR の `E2E` は Android 17 と iOS 27 で、`ja` と `en` の `unicode` フローを実行します。週次実行では Android 16 / 17 と iOS 26 / 27 を対象に、各 OS バージョンで両ロケールの `unicode` フローを実行します。

手動実行では `platform` で `all` / `android` / `ios` を選び、`android_configuration` と `ios_configuration` で各プラットフォームの OS バージョンとロケールを指定します。選択したプラットフォームで `settings`、`wikipedia`、`unicode` の3フローを実行します。

### Runtime Setup in CI

```mermaid
flowchart LR
  subgraph Android
    androidAction[setup-android-emulator]
    androidSdk[android-sdk.sh]
    androidAvd[android-avd.sh]
    androidEmulator[android-emulator.sh]

    sdkStep[Setup Android SDK: make setup-android-sdk]
    flutterBuild[unicode のみ: Flutter 準備・APK ビルド]
    install[アプリインストール: wikipedia / unicode]
    test[Maestro E2E]

    sdkStep --> androidSdk
    androidSdk -->|unicode| flutterBuild --> androidAction
    androidSdk -->|settings / wikipedia| androidAction
    androidAction --> androidAvd --> androidEmulator
    androidEmulator -->|wikipedia / unicode| install --> test
    androidEmulator -->|settings| test
  end

  subgraph iOS
    iosAction[setup-ios-simulator]
    iosSimulator[ios-simulator.sh]

    iosAction --> iosSimulator
  end
```

Android SDK のインストールは `setup-android-emulator` composite action から独立したステップです。`android-sdk.sh` が Platform 36 と API 36 の `google_apis;x86_64` system image を用意し、`unicode` の場合だけ `NDK_VERSION=28.2.13676358` で NDK もインストールします。SDK 管理は公式の Android CLI の `android --sdk=... sdk install` に移行しています。CI では `setup/android-cli-install.sh` が公式配布の Linux x86_64 バイナリを取得します。AVD 作成は API と root 対応の `google_apis` image を明示するため、固定した Command-line Tools 22.0 の `avdmanager` を使用します。新 CLI の `android emulator create` が選択する Play Store image は `adb root` に対応せず、日本語切り替えに使えません。SDK コマンドには同じ SDK ディレクトリを渡し、`ANDROID_HOME` / `ANDROID_SDK_ROOT` と SDK の `PATH` を後続ステップに引き継ぎます。

`unicode` は Java 17.0.21+9 を準備し、SDK / NDK セットアップ後に `.config/flutter/mise.toml` で固定した Flutter を用意して `make build-demo-app` で APK をビルドします。その後、composite action が `android-avd.sh` と `android-emulator.sh` を順に呼び出します。起動後に APK をインストールして Maestro を実行します。`wikipedia` は配布済み APK を取得・インストールし、`settings` は OS 標準アプリを使用します。

iOS の `unicode` は Flutter デモアプリを Simulator 向けにビルドしてから `setup-ios-simulator` を実行し、アプリのインストール後に Maestro を実行します。iOS のセットアップは従来どおり composite action が `ios-simulator.sh` を呼び出します。

### Artifacts

```mermaid id="d5b2ya"
flowchart LR
  subgraph Android
    androidFlow[Maestro flow]
    androidArtifacts[artifacts/maestro/android/flow]

    androidFlow --> androidArtifacts
  end

  subgraph iOS
    iosFlow[Maestro flow]
    iosArtifacts[artifacts/maestro/ios/flow]

    iosFlow --> iosArtifacts
  end

  androidArtifacts --> upload[actions/upload-artifact]
  iosArtifacts --> upload
```

Maestro のテスト結果は `artifacts/maestro/<platform>/<flow>` に出力し、CI では `actions/upload-artifact` を使って保存します。

ローカルでのセットアップやテストの実行方法については [DEVELOPMENT.md](./DEVELOPMENT.md) を参照します。

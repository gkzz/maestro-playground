# maestro-playground

[![Lint](https://github.com/gkzz/maestro-playground/actions/workflows/lint.yml/badge.svg)](https://github.com/gkzz/maestro-playground/actions/workflows/lint.yml)
[![E2E](https://github.com/gkzz/maestro-playground/actions/workflows/e2e.yml/badge.svg)](https://github.com/gkzz/maestro-playground/actions/workflows/e2e.yml)

Maestro で iOS Simulator / Android Emulator を操作するための最小サンプルです。

Maestro Flow から OS 標準の「設定」アプリと、追加のテスト対象アプリを起動する検証用リポジトリです。追加アプリは [mobile-dev-inc/Maestro](https://github.com/mobile-dev-inc/Maestro/tree/main/e2e) の E2E と同じ配布済みアプリを [e2e/manifest.txt](e2e/manifest.txt) から取得します。

## File tree

```
.
├── .github
│   ├── actions
│   │   ├── setup-android-emulator
│   │   ├── setup-ios-simulator
│   │   └── setup-mise
│   └── workflows
│       ├── e2e.yml
│       ├── lint.yml
│       └── test.yml
├── .gitignore
├── .maestro
│   ├── settings
│   │   ├── android.yml
│   │   └── ios.yml
│   ├── unicode
│   │   ├── android.yml
│   │   └── ios.yml
│   └── wikipedia
│       ├── android.yml
│       └── ios.yml
├── e2e
│   ├── build_demo_app
│   ├── download_apps
│   ├── install_apps
│   └── manifest.txt
├── docs
│   ├── ARCHITECTURE.md
│   ├── DEVELOPMENT.md
│   └── README.md
├── utils
│   └── setup
│       ├── android
│       │   ├── android-avd.sh
│       │   ├── android-emulator.sh
│       │   └── android-sdk.sh
│       └── ios
│           └── ios-simulator.sh
├── .config
│   ├── flutter
│   │   ├── mise.lock
│   │   └── mise.toml
│   └── mise
│       ├── config.toml
│       └── mise.lock
├── setup
│   ├── android-cli-install.sh
│   ├── flutter-install.sh
│   └── mise-install.sh
├── Makefile
├── README.md
└── renovate.json5
```

## Getting started

Makefile 経由で [.config/mise/config.toml](.config/mise/config.toml) に定義された Maestro CLI をインストールします。
インストール対象を `maestro` に限定し、リポジトリの `mise.lock` に従ってインストールします。ホームの mise 設定による lockfile の警告が出る場合がありますが、他のツールはインストールしません。

```sh
make install
```

Android Emulator を起動してから実行します。WSL から Windows 側の Android Emulator / adb server に接続する場合は、git 管理外の `local/android.env` を作成します。

```sh
mkdir -p local
cat > local/android.env <<'EOF'
ADB_SERVER_SOCKET=tcp:127.0.0.1:5037
MAESTRO_HOST=127.0.0.1
EOF
```

`MAESTRO_HOST` が不要な環境では省略できます。`local/` は git 管理外です。

Linux 上で Android SDK と Emulator もセットアップする場合は、Makefile の target を使います。

[公式手順](https://developer.android.com/tools/agents/android-cli/download)で Android CLI をインストールし、同じシェルで `ANDROID_HOME` と `ANDROID_SDK_ROOT` を同じ SDK ディレクトリに設定してください。SDK の選択順は `ANDROID_SDK_ROOT`、`ANDROID_HOME`、`/usr/local/lib/android/sdk` です。SDK ステップは `android sdk install` で Command-line Tools 22.0、Platform 36 と Android 17 の `google_apis_ps16k;x86_64` system image をインストールします。AVD 作成は固定した Command-line Tools 22.0 の `avdmanager` を使います。新 CLI の `android emulator create` は API / image を指定できず、標準の Play Store image は日本語切り替えに必要な `adb root` を使えないためです。ローカルでは子プロセスの環境変数は親シェルに反映されないため、SDK の `platform-tools` と `emulator` も `PATH` に追加してください。

```sh
API_LEVEL=37.0 ARCH=x86_64 TARGET=google_apis_ps16k make setup-android-sdk
API_LEVEL=37.0 ARCH=x86_64 TARGET=google_apis_ps16k PROFILE=pixel_9 make setup-android-avd
API_LEVEL=37.0 EMULATOR_PORT=5554 make boot-android-emulator
```

```sh
make download-android-apps
make install-android-apps
make test-android-settings
make test-android-wikipedia
```

iOS Simulator を起動してから実行します。

```sh
export DEVELOPER_DIR=/Applications/Xcode_27.app/Contents/Developer
RUNTIME_NAME="iOS 27.0" DEVICE_TYPE_NAME="iPhone 18 Pro" make setup-ios-simulator
make download-ios-apps
make install-ios-apps
make test-ios-settings
make test-ios-wikipedia
```

全 flow の syntax check は次で実行できます。

```sh
make check-syntax
```

この PR で目指す構成は [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) に、ローカルでの実行手順は [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) にまとめています。

## Test target apps

- `settings/android.yml`: Android OS Settings (`com.android.settings`)
- `settings/ios.yml`: iOS Settings (`com.apple.Preferences`)
- `wikipedia/android.yml`: Wikipedia Android app (`org.wikipedia`)
- `wikipedia/ios.yml`: Wikipedia iOS app (`org.wikimedia.wikipedia`)

`e2e/apps/` はダウンロード済みアプリ置き場で、git 管理外です。

## Artifacts

CI や失敗調査でログとキャプチャを残したい場合は、mise task が `--test-output-dir` と `--debug-output` を同じディレクトリに向けます。

```sh
make test-android
```

```sh
make test-ios
```

[.config/mise/config.toml](.config/mise/config.toml) で管理している Maestro CLI では、主な artifact は次のファイルとディレクトリに出力されます。

- `maestro.log`: Maestro 実行ログ
- `manifest.json`: artifact 一覧
- `commands.json`: 各ステップの実行結果と、そのステップが出力した artifact
- `takeScreenshot/`: Flow の `takeScreenshot` で保存したキャプチャ
- `screenshots/`: 失敗ステップなど Maestro が自動保存したキャプチャ

レポートが必要な場合は、[.config/mise/config.toml](.config/mise/config.toml) の task に `--format` と `--output` を追加します。

```sh
make test-android
```

## Flutter Unicode input

Build the upstream [Flutter demo app](https://github.com/mobile-dev-inc/Maestro/tree/4413a3325bef192044c0a9a094364dafe1f285a0/e2e/demo_app)
with the Flutter version pinned in [`.config/flutter/mise.toml`](.config/flutter/mise.toml),
Java 17.0.21+9 and Android Platform 36. The SDK setup installs Build Tools
36.0.0 for the demo app's Android Gradle Plugin 9.1.1. Set `NDK_VERSION`
to explicitly install the build NDK; settings and Wikipedia do not require it.
Install the locked Flutter SDK with `make install-flutter`.
After SDK setup, build the APK, start the emulator and install the app:

```sh
API_LEVEL=37.0 ARCH=x86_64 TARGET=google_apis_ps16k NDK_VERSION=28.2.13676358 make setup-android-sdk
make build-demo-app
API_LEVEL=37.0 ARCH=x86_64 TARGET=google_apis_ps16k PROFILE=pixel_9 make setup-android-avd
API_LEVEL=37.0 E2E_LOCALE=en EMULATOR_PORT=5554 make boot-android-emulator
make install-android-apps
ANDROID_VERSION=17 E2E_LOCALE=en make test-android-unicode
```

On macOS, use the same pinned Flutter SDK, Xcode and CocoaPods to build for iOS Simulator.
Start the simulator before installing the app:

```sh
export DEVELOPER_DIR=/Applications/Xcode_27.app/Contents/Developer
export IOS_VERSION=27
export E2E_LOCALE=en
make build-demo-app-ios
RUNTIME_NAME="iOS 27.0" DEVICE_TYPE_NAME="iPhone 18 Pro" make setup-ios-simulator
make install-ios-apps
make test-ios-unicode
```

Flutter is managed by mise using [`.config/flutter/mise.toml`](.config/flutter/mise.toml).
Its separate config keeps Flutter optional for settings and Wikipedia jobs.
`make install-flutter` and CI use `mise install --locked flutter`; the accompanying
`mise.lock` pins official SDK archive URLs and SHA-256 checksums for Linux x64 and
macOS arm64. Build targets select this SDK through `mise exec --locked flutter`.
Direct script invocation rejects a mismatched version before downloading the demo app.
Android CI uses Temurin 17.0.21+9.

Renovate updates the Flutter version and mise lockfile together and never auto-merges
Flutter updates. Before merging, require all three Android flows to pass and
manually dispatch `ios` to verify all three iOS flows on the update branch.
If an update changes Flutter's SDK / NDK requirements, adjust those pins in the same PR.
Emulator binary pinning and Renovate management are deferred to a separate PR.

The source revision is pinned in `e2e/build_demo_app`. Android and iOS builds use
the build settings from that revision. Verify compatibility with the pinned Flutter
SDK when updating either the source revision or Flutter.

Source and app output go to
ignored `local/` and `e2e/apps/` directories. No upstream Actions artifact is required.
The flow opens `Input/Keyboard`, inputs `東京` with `inputText`, and checks the
`textInput` field by ID and exact text, then checks `copyTextFrom` for exact equality.
This tests direct Unicode input, not Japanese keyboard composition or conversion.
`copyTextFrom` reads into Maestro memory; it does not verify the system clipboard.

## E2E workflow

| Trigger | Unicode coverage | Baseline |
| --- | --- | --- |
| Pull request | Android 17, in Japanese and English (2 jobs) | Required |
| Weekly, Monday at 05:23 JST | Android 17 and iOS 27.0, in Japanese and English (4 jobs) | Required |
| Manual | Selected OS and locale on each selected platform | Optional |

For a manual run, open **E2E → Run workflow**, select the branch and platform
(`all`, `android` or `ios`), and use `android_configuration` and
`ios_configuration` to choose a version and locale. The defaults are Android 17
and iOS 27.0 in Japanese. Android 16 and iOS 26.2 are available for manual runs.
Each selected platform runs Settings, Wikipedia and Unicode.

| Android version | Emulator API | System image |
| --- | --- | --- |
| 17 | `37.0` | `google_apis_ps16k` |
| 16 | `36` | `google_apis` |

Manual runs with different Android versions can run concurrently. The demo app
build uses compile SDK 36 for both versions.

To reproduce Android 16 locally, use `API_LEVEL=36` and `TARGET=google_apis` in
the setup commands above. For local Unicode runs, set `ANDROID_VERSION` to the
version of the running emulator (`16` or `17`).
The Unicode flow selects a [baseline by OS version and locale](docs/DEVELOPMENT.md).
Manual runs capture the screenshot and skip comparison when the matching
baseline is missing. Set `E2E_REQUIRE_SCREENSHOT_BASELINE=true` to require a
baseline during local Unicode runs. PR and weekly artifacts use
`maestro-<platform>-unicode-<os_version>-<locale>`. Manual runs use
`maestro-<platform>-unicode`.

The default local suites remain settings and Wikipedia; select
`ANDROID_VERSION=17 E2E_LOCALE=en make test-android-unicode` or
`IOS_VERSION=27 E2E_LOCALE=en make test-ios-unicode` explicitly.


## GitHub Actions dependencies

Action versions and resolved commits are managed with Renovate and `actions.lock`.
See [the update guide](docs/actions-lock.md) for manual updates and verification.

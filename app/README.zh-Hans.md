# Freefall macOS 简体中文界面

基于 Freefall 0.3.0 和[上游 PR #874](https://github.com/walidboulanouar/freefall/pull/874) 适配。保留英文原文作为回退，覆盖菜单、命令框、设置、首次设置、权限说明、任务历史和浮层提示。

## 选择语言

在 macOS「系统设置 → 通用 → 语言与地区 → 应用程序」中为 Freefall 选择简体中文，然后彻底退出并重新打开。也可以在退出应用后执行以下命令，仅修改 Freefall 的语言。

```sh
defaults write ai.freefall.app AppleLanguages -array zh-Hans en
```

恢复跟随系统时，在应用语言列表中移除 Freefall，或在退出后执行 `defaults delete ai.freefall.app AppleLanguages`。开发时可用进程环境变量 `FREEFALL_LANGUAGE=zh-Hans` 或 `FREEFALL_LANGUAGE=en` 临时覆盖语言。

语音识别语言可在「设置 → 语音」单独选择。界面翻译不会修改服务商标识、授权记录、快捷键或发给后台的命令。无需调用模型的即时命令仍使用英文，例如 `scroll down`。用户输入、模型回复、第三方错误和旧记录保留原文。

## 开发与验证

在仓库根目录运行以下命令。打包完整后台与语音依赖的步骤见[主项目说明](../README.md)。

```sh
app/scripts/test.sh --no-parallel
app/scripts/bundle.sh
FREEFALL_LANGUAGE=zh-Hans app/build/Freefall.app/Contents/MacOS/Freefall --render-onboarding "$(mktemp -d)"
```

打包时须保留 `Contents/Resources/Freefall_FreefallCore.bundle/zh-Hans.lproj/Localizable.strings` 和 `Contents/Resources/zh-Hans.lproj/InfoPlist.strings`。测试使用独立的钥匙串服务，渲染使用模拟账户与临时设置。使用临时签名重新构建后，macOS 可能要求重新授权麦克风、辅助功能或屏幕录制。安装上游发行版可能覆盖此分支的界面修改。

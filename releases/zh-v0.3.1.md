## Freefall 简体中文版 0.3.1

适用于 Apple Silicon 芯片的 Mac，需 macOS 14 或更高版本。社区维护，基于上游 v0.3.0 和 PR #874 的本地化工作。

### 下载与安装

请在下方 Assets 下载 **Freefall-zh-Hans-macOS-arm64.dmg**。双击打开，确认已备份同名旧版本，再将 Freefall 拖入 Applications。可下载 SHA256SUMS 核对文件。源代码压缩包不含可运行的应用。

本版由 GitHub Actions 编译，使用维护者的固定本机证书签名，未获 Apple Developer ID 签名和公证，macOS 可能拦截首次打开。请核实来源并保持系统安全保护开启。账户、模型和权限需自行配置。使用云端模型时，屏幕内容、应用文字和指令可能发给所选服务商。

### 本版改动

- 默认简体中文，覆盖菜单、设置、首次使用、历史和操作提示。识别语言可在「设置 → 语音」单独设置。
- 菜单「检查简体中文版更新…」只使用 davidqiangzi/freefall 的 zh-v 正式版。旧版 0.3.0 用户首次升级请直接下载本页 DMG。
- 开启每日检查后只提示新版本。点击「安装并重启」才会下载并验证更新清单签名、文件摘要、程序身份和中文资源。任务进行期间暂缓安装。重启后检查应用和后台，保留上一版本以便回退。
- 现有设置与历史保留在用户目录。升级沿用相同的签名身份，换设备或系统策略变化仍可能需要授权。

[维护说明](https://github.com/davidqiangzi/freefall/blob/codex/macos-zh-hans/app/README.zh-Hans.md) · [上游项目](https://github.com/walidboulanouar/freefall) · [MIT 许可证](https://github.com/davidqiangzi/freefall/blob/zh-v0.3.1/LICENSE)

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

## 跟进上游稳定版

维护对象为 `codex/macos-zh-hans`。调度器在本机运行，仓库内的脚本只负责检查、测试和准备候选包。它们没有推送或安装命令。使用独立的临时克隆，不在日常开发目录合并。

### 1. 检查与合并

在克隆根目录运行 `python3 app/scripts/maintain-zh-hans.py check`。它读取官方最新正式 Release，解析带注释的标签，输出版本、上游提交、官方 macOS 镜像摘要和分支状态。

- `INCLUDED` 表示当前分支已包含该发布提交，通常无需更新。
- `REVIEW` 表示需要核实。只获取官方仓库对应的稳定标签，确认提交与检查结果一致，版本号高于分支版本，并且与上一稳定版有连续历史。同版本标签被移动、版本倒退或身份不明时暂停。
- 保留汉化分支的提交历史。以普通合并引入对应发布提交，不强推、不重置远端。保留 fork 自己的 GitHub 工作流设置。先检查构建脚本、依赖、权限声明、数据迁移和所有冲突。审查上游新增英文界面文案，补齐简体中文，保留协议值、模型标识、快捷键和授权逻辑。切勿盲选整个冲突文件的一侧。
- 在临时克隆本地提交候选结果。新版本的后台使用同版官方镜像，必须与标签提交、版本及官方 SHA-256 一致。若后台源码需要本地修改，当前打包流程应停下重新评估。

### 2. 构建与检查

前提是 Apple Silicon Mac、Git、已登录的 GitHub CLI、Swift 工具链和已安装的 Freefall 本机固定签名版。使用原有的 Freefall 专用钥匙串，不把证书、私钥、口令、配置、日志和安装包提交到 Git。使用上游本机签名方案时，保管好专用钥匙串及其口令文件。签名身份或授权声明发生变化时先停止。

```bash
set -e
work=$(mktemp -d)
python3 app/scripts/maintain-zh-hans.py audit
app/scripts/build-zh-hans.sh "$work"
python3 app/scripts/maintain-zh-hans.py prepare --work "$work"
(cd "$work" && shasum -a 256 -c SHA256SUMS)
```

若已有完整官方镜像，可在 prepare 后追加 `--dmg /绝对路径/Freefall-macOS.dmg`，仍会验证摘要。测试会检查现有译文、格式参数及静态调用。人工或代理需另查新增硬编码字符串、实际页面与截断。检查 `$work/screens` 中的深浅色引导预览，确认自检返回 `ok`，并核对测试跳过项。签名验证采用当前已安装应用的指定要求，禁止退回临时签名。

### 3. 发布候选与安装边界

1. 将通过检查的 zip、SHA256SUMS 和版本记录复制到用户的 `~/Library/Application Support/Freefall-Updates/<版本>-<提交>/`，不要覆盖其他包。仅在全部验证通过后，以普通快进推送更新自己的汉化分支，核对远端提交。分支有并发修改时停下重试。
2. 通知使用者版本、改动、测试结果、候选路径与风险，等待明确安装确认。准备候选包时不退出、不替换当前应用，不更改其偏好、登录状态或系统权限。
3. 获得指定版本的安装确认后，重新核验包摘要、签名、应用标识和指定要求，确认无运行中任务，备份旧程序与设置，再切换。重启复核中文界面、真实模型、语音、快捷键、历史和三项授权。发生问题保留诊断并用旧程序回退，避免覆盖新增数据。

官方“检查更新”下载的通用版可能覆盖本地修改。每次构建都应使用同一本机签名。macOS 升级、权限策略变更、证书丢失或更换设备仍可能要求重新授权。

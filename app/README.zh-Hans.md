# Freefall macOS 简体中文版

基于[上游 PR #874](https://github.com/walidboulanouar/freefall/pull/874) 适配。当前分支默认显示简体中文，保留英文回退。语音识别语言在「设置 → 语音」单独选择，系统的应用语言设置优先。输入内容、模型回复、旧记录和第三方错误保留原文。

## 安装与更新

从[简体中文版 Releases](https://github.com/davidqiangzi/freefall/releases) 选择最新的 zh-v 正式版。下载 Freefall-zh-Hans-macOS-arm64.dmg，核对 SHA256SUMS。适用于 Apple Silicon、macOS 14 及以上。本社区构建使用维护者固定本机证书，未获 Apple 公证，系统可能拦截。请先备份同名旧应用，保留系统安全保护。首次使用请自行配置账户并按需授权。

从 0.3.1 起，菜单「检查简体中文版更新…」只认本仓库的 zh-v 正式版。每日检查可选，仅提醒。选择「安装并重启」后，应用下载并校验签名清单、摘要、版本、程序身份、中文资源和签名。任务执行期间暂缓安装。重启后检查应用和后台，保留前版以便回退。系统策略变化、换证或换设备仍可能需要授权。0.3.0 的检查入口尚未切换，请从本仓库手动下载首版。

## 版本管理

只维护 codex/macos-zh-hans。使用独立临时克隆，在仓库根目录执行。每版同步维护如下信息。

- FreefallUpstreamVersion 对应官方 vX.Y.Z、pyproject.toml 与后台协议版本。
- CFBundleShortVersionString 是中文版独立版本号，CFBundleVersion 是递增构建号。FreefallChannel 固定为 davidqiangzi/freefall。
- 在 releases/zh-vX.Y.Z.md 记录变化和兼容性。保留历史，不移动已发布标签，不复用版本。中文版标签使用 zh-v 前缀，避开通用版的 v 开头工作流。

运行 python3 app/scripts/maintain-zh-hans.py check 核对官方稳定版、标签实际提交和镜像 SHA-256。INCLUDED 且无待处理失败时结束。REVIEW 时仅合并已核实且高于 FreefallUpstreamVersion 的官方稳定版，核对连续历史。审查新代码、工作流、签名策略、权限、依赖和数据迁移。保留本分支更新逻辑与中文资源，补译新界面。只允许替换原版后台的 update.py 和 update_keys.json。遇到标签移动、身份变更或不明冲突先停下调查。

## 编译与签名

需要 Apple Silicon Mac、Git、已登录的 GitHub CLI、Swift 工具链和维护者的两套本机密钥。应用签名使用已安装版本的指定要求与专用钥匙串。清单使用独立 Ed25519 私钥，公钥随包发布。密钥缺失时请找回原件。禁止将私钥、口令、配置、日志提交到 Git 或上传至 Actions。

```bash
set -e
work=$(mktemp -d)
py=/Applications/Freefall.app/Contents/Resources/brain/python/bin/python3
python3 app/scripts/maintain-zh-hans.py audit
"$py" -IB tests/test_zh_updates.py
app/scripts/build-zh-hans.sh "$work"
```

审查并提交候选源码，确认干净且已通过上述测试。普通快进推送至汉化分支，核对远端提交。应用、更新模块或版本说明变化会触发工作流 zh-hans.yml。在 [Actions](https://github.com/davidqiangzi/freefall/actions) 确认同一提交编译通过。执行 `"$py" -IB scripts/fetch_zh.py 运行编号 "$work"` 下载 Freefall-zh-arm64 产物，自动核对提交、工作流、ZIP 摘要和架构。此目录须包含 commit、FreefallApp 和 Freefall_FreefallCore.bundle。仅本地开发允许不提供 products 并复用本地构建。

```bash
test "$(cat "$work/products/commit")" = "$(git rev-parse HEAD)"
python3 app/scripts/maintain-zh-hans.py prepare --work "$work"
"$py" -IB scripts/release_zh.py "$work"
(cd "$work/release" && shasum -a 256 -c SHA256SUMS)
version=$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' app/Resources/Freefall-Info.plist)
export FREEFALL_ZH_TEST_IMAGE="$work/release/Freefall-zh-Hans-macOS-arm64.dmg"
export FREEFALL_ZH_TEST_VERSION="$version"
opts=()
if compgen -G "$work/pm.*" >/dev/null; then
  export SWIFTPM_CUSTOM_LIBS_DIR="$(ls -td "$work"/pm.* | head -1)"
  export SWIFTPM_MODULECACHE_OVERRIDE="$work/ModuleCache" CLANG_MODULE_CACHE_PATH="$work/ModuleCache"
  opts+=(--build-system native)
fi
app/scripts/test.sh "${opts[@]}" --no-parallel --filter ChineseUpdateTests
```

若有已下载的官方镜像，可在 prepare 后追加 --dmg 及绝对路径，仍会核对摘要。复核自检、跳过项和 screens 下深浅色预览。升版演练使用本机旧版的临时副本，检查挂载、替换、备份和模拟启动健康回报。不会替换本机应用。

## 发布

仅向 GitHub Release 上传 release 目录中的四个文件，保留独立版本候选备份。先取得该版本的发布许可，再以经过验证的完整提交为目标创建草稿，核对四个附件的 GitHub SHA-256 与本地文件一致后发布。发布后从公开地址检查旧版能发现并下载、当前版本不会重复更新。安装需要独立确认。

```bash
repo=davidqiangzi/freefall
tag=zh-v$version
gh release create "$tag" --repo "$repo" --target "$(git rev-parse HEAD)" --draft \
  --title "Freefall 简体中文版 $version" --notes-file "releases/$tag.md" \
  "$work/release/"{Freefall-zh-Hans-macOS-arm64.dmg,freefall-update.json,freefall-update.json.sig,SHA256SUMS}
"$py" -IB scripts/check_zh_release.py "$work"
# 完成核对并得到发布许可后执行
gh release edit "$tag" --repo "$repo" --draft=false --latest
```

## 在 GitHub 封装 DMG

大文件上传困难时，可让 GitHub 的 macOS 运行器组装同一份签名应用。此流程与直接上传完整 DMG 二选一。提前确认发布范围和代码审查结果。

1. 在上述测试完成的原提交执行 `"$py" -IB scripts/zh_parts.py "$work" "$work/upstream.dmg" > "$work/build-zh.json"`。如使用现有官方镜像，请代入该镜像路径。核对官方摘要、签名应用摘要和组件文件列表。
2. 在相同完整提交上创建空白 Release 草稿。只向此草稿暂存生成的 `zh-v版本-signed-parts.tar.xz`。核对上传摘要后将 build-zh.json 复制到 releases 目录并单独提交、推送。zh-image.yml 会挂载核验过的上游镜像，组合已签名文件，封装并重新挂载检查，再将 DMG 附到草稿。
3. 复核本次工作流代码、运行日志、签名和镜像摘要。在封装提交上执行 `"$py" -IB scripts/sign_zh_image.py "$work" 运行编号`，只在本机签署更新清单。上传 cloud 目录内的三个校验文件，移除草稿里的临时组件包。不同封装产生不同摘要，禁止混用本地候选清单。
4. 执行 `"$py" -IB scripts/check_zh_release.py "$work" --cloud` 核对最终四个附件。确认目标版本及发布授权后公开。更新 releases/published-zh.json 与 README 版本记录，推送后查看 verify-zh.yml。该工作流用仓库的只读额度取得实际版本列表，使用发布包自带的客户端匿名下载并比较完整镜像。

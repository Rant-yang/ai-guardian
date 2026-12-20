# AI Guardian · Windows 朋友内测

用你平时的 Agent 继续手头的工作就好。想听听你用起来是否顺手，提醒是否清楚，有没有打扰你。

1. 完整解压到准备保留的目录，首次双击 **Install.cmd**。需要 Python 3.11–3.13、WebView2 和首次安装时的网络。以后双击 **Guardian.vbs**。
2. 打开 **管理接入与模式 → 只读扫描本机 Agent**，勾选常用客户端。点击 **预览全局接入**，核对配置位置与模式，推荐选「陪伴观察」，再确认接入。
3. 保存工作，按平时的方式重开 Agent，按需确认客户端的信任提示。继续做自己的项目即可。可以打开「桌面悬浮」，在工作时观察悬浮球。

接入会修改当前用户的客户端配置，可能影响多个项目。改写已有配置前会备份。Guardian 在本机检查支持的工具动作，Agent 原有模型和计费方式不变。

[按图查看扫描、勾选和接入状态](docs/quick-start.md) · [反馈问题](https://github.com/Rant-yang/ai-guardian/issues/new)

## 需要时再看

- **有新版本？** 在「接入与覆盖 → 版本更新」检查新版，可选每天提醒。06 / 07 老用户在全新解压包里先双击 **Update.cmd**，选择原安装目录并确认。请先结束任务与审批，更新时后台会短暂停止。
- **重启后想直接看到球？** 在「接入与覆盖」开启「登录后自动启动悬浮球」，默认关闭。关闭网页不影响后台，关闭球后没有桌面提醒。
- **没看到动作？** 纯聊天可能没有调用工具。打开「接入能力与诊断」，看最近同步时间和本次启动后的检查、回执。工具检查不能证明执行成功。
- **想反馈？** 告诉我用了哪款 Agent、哪一步不顺手就好。不要发送聊天内容、密钥、配置或 .local 文件夹。
- **想结束试用？** 保存工作并退出客户端。在管理页勾选要移除的客户端，预览撤销接入并确认，再重新打开客户端。删除安装目录前请先关闭自启动、撤销全部接入，关闭 Guardian 窗口并双击 Stop.cmd 确认停服。遇到冲突请保留安装目录，参见[维护说明](docs/maintenance.md)。

本地内测包未签名，遇到系统拦截请停止并反馈，保留系统防护。以下核验仅用于从 GitHub Actions 下载的版本。

## 核对下载来源（可选）

使用 GitHub Actions 预览包时，登录 GitHub，打开 [Windows preview](https://github.com/Rant-yang/ai-guardian/actions/workflows/windows-preview.yml)，选 main 分支**全部通过**的记录。下载 Artifacts 中的 `AI-Guardian-Windows`，先解开外层。对内层 `AI-Guardian-Windows.zip` 运行以下命令，将结果与该次运行 Summary 里的 SHA-256 逐字核对。不同就停止安装。

```powershell
Get-FileHash .\AI-Guardian-Windows.zip -Algorithm SHA256
```

已安装 GitHub CLI 的用户还可以用[来源证明](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)核对仓库与构建流程。

```powershell
gh attestation verify .\AI-Guardian-Windows.zip -R Rant-yang/ai-guardian --signer-workflow Rant-yang/ai-guardian/.github/workflows/windows-preview.yml
```

该证明只覆盖对应的内层 ZIP。仓库的 Code → Download ZIP 是另一份源码压缩包。预览版还没有 Windows 发布者签名，遇到系统拦截请记录提示并停止，不用关闭系统防护。确认来源后完整解压内层 ZIP。

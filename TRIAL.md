# 朋友试用：先用 10 分钟跑通一次

这是 Windows 小范围试用版本，尚非正式发布。适合已使用 Claude Code、OpenCode 或其他已适配 Agent，愿意反馈安装问题的朋友。不需要安装本地模型或填写模型 API 密钥。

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

## 开始

想先看效果，可以在安装后切到「演示」，点击「运行安全演示」，再点球体右侧的「风险事件」。试着用自己的话回答三个问题。触发提醒的动作是什么？为什么值得留意？页面有没有证据说明动作已停止？演示不需要接入 Agent，切回「真实接入」后再开始下面的真实验证。

1. 完整解压到准备保留的目录，双击 **Install.cmd**。当前需要 Python 3.11–3.13、WebView2 和首次下载依赖的网络；缺少时按窗口提示处理。不要在压缩包中直接运行。
2. 控制台选择“管理接入与模式”，扫描并勾选**一款**日常使用的 Agent，预览后确认接入。首次推荐“陪伴观察”。重新接入会沿用已保存模式，若看到“严格保护”，先核对后台离线时可能阻断读写的影响。
3. 保存客户端已有任务，重新打开客户端，完成它要求的信任确认。选择“检查接入是否生效”，复制验证提示词，交给目标会话用文件工具读取 README。已有完整配置时可直接验证。
4. 如需固定样例，让 Agent 只读取本包 `trial/sample.txt`，回复其中的标识，不运行命令、不修改文件、不访问网络。请给它该文件在你电脑上的完整路径。
5. 核对客户端、会话、时间和文件名，支持回执的客户端还应有返回状态。只有终端工具上报时，点击“核对工具上报”查看记录，只能确认动作上报通路。打开悬浮球体验，粒子动画本身不算接入成功。

第一轮只验证安装、观察与退出，不必切保护模式，也不需要访问敏感文件。告警和来源跳转如自然出现可记录；“请求已发送”不代表已经回到正确窗口。

## 退出后再试一次

在「陪伴观察」下保存手头任务，双击 `Stop.cmd` 停掉后台，再让 Agent 读同一个样例。确认没有因 Guardian 离线而卡住。只关闭悬浮球可能仍有后台在运行。需要恢复观察时双击 `Guardian.vbs`。若要结束试用，按下方撤销步骤操作，重启客户端后再读一次样例。

## 可选的双会话体验

在同一客户端打开两个对话。让第一段对话只读取试用样例，让第二段只读取 README。按会话筛选，分别点开这两条读取记录。若支持「定位原 Agent 会话」，点击后确认前台显示的是哪一段。只需记录结果，不用发送窗口截图或对话内容。

## 遇到问题

- 安装失败：保留错误提示，重跑 Install.cmd；不要反复修改 Agent 的模型配置。
- 桌面打不开：双击 Check.cmd。若连 Python 都未就绪，直接反馈安装窗口的报错文字。
- 配置成功但没有事件：确认客户端已重新加载，并重做普通读取；不要把历史事件当作本次验证。
- Agent 异常：保存任务，退出客户端，双击 Disconnect.cmd，核对后输入 REMOVE 撤销接入，再打开 Agent。冲突项不会自动删除。
- 不再使用：参照 docs/maintenance.md，先撤销并关闭窗口，再双击 Stop.cmd 确认停止后台，最后处理项目目录。不要先删除文件夹。

## 给维护者的反馈

双击 **Feedback.cmd** 生成本地诊断报告，位置会显示在窗口中。报告只含程序摘要、Python/依赖版本和客户端配置状态，不含聊天记录、令牌、路径或配置内容，不会自动上传。只发送这一份 JSON，不要打包 .local。

复制以下几行填写即可：

```text
Windows 版本：
Agent 名称、版本、桌面端或终端：
卡在哪一步（安装 / 接入 / 无事件 / 悬浮球 / 退出）：
普通读取检查：有 / 无；回执：有 / 无 / 不支持
关闭或撤销后 Agent 能否正常使用：
从双击安装到看到第一条真实动作大约用了几分钟：
看完提醒后还有哪里不确定（动作 / 原因 / 是否停止 / 下一步）：
原会话定位（正确对话 / 仅打开应用 / 错误对话 / 未打开 / 不支持 / 未试）：
最希望保留的一点、最想改掉的一点：
错误提示（请遮挡用户名、路径和密钥）：
```

Qoder、Pi 目前属于实验适配；Gemini 暂无执行回执。统一准确返回各类窗口、自动升级迁移和干净 Windows 首装仍需进一步验证。此次试用正是收集这些真实环境反馈，不承诺发现全部 Agent 或检查全部动作。

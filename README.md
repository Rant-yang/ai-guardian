<div align="center">

# AI Guardian · Agent 安全卫士

**不用来回切终端，也能看到哪个 Agent 正在动你的文件。**

[![Claude Code、Codex、Gemini CLI 和 DeepSeek Harness 汇入光轨，围绕 Guardian 核心运行](docs/guardian-preview.webp)](https://github.com/Rant-yang/ai-guardian/raw/refs/heads/main/docs/ai-guardian-34s.mp4)

[观看 34 秒宣传片 · 英语旁白](https://github.com/Rant-yang/ai-guardian/raw/refs/heads/main/docs/ai-guardian-34s.mp4) · [Windows 安装包与预览下载](#1-下载并安装) · [图文安装教程](docs/quick-start.md)

**Windows 内测版 · 本地规则 · 默认只观察 · 支持 9 款客户端接入（含实验适配）**

</div>

你让一个 Agent 清理缓存，另一个在跑测试。这时桌面上弹出一条提醒，某个工具要读取 `.env`。点开它，就能看到是哪个客户端、哪段会话发起的，目标文件在哪，为什么值得留意。

平时，悬浮球用粒子和脉冲显示工具活动，普通操作不会逐条弹窗。**默认的「陪伴观察」只提醒，不拦截。** 想在执行前介入，可以单独给支持的客户端[开启保护](#观察与保护由你选择)。

[快速开始](#快速开始) · [支持的客户端](#支持哪些-agent) · [原地升级](#以后如何升级) · [问题反馈](#遇到问题) · [参与开发](#参与开发)

宣传片里每颗小球代表一个 Agent。桌面上的轨道在空闲时也会转，确认接入请看「接入能力与诊断」里的新动作。

<details>
<summary>查看控制台和风险详情示例</summary>

![Guardian 控制台内的 OpenCode 读取风险、来源和执行状态](docs/guardian-console.png)

图中使用合成记录。OpenCode 请求读取可能含凭据的文件，适配器已报告原调用停止。用户可以核对用途，再决定是否允许一次重试。已放行、已授权和客户端报告执行成功是三个不同的状态。

</details>

## 快速开始

需要 **Windows、Python 3.11–3.13、Microsoft Edge WebView2 Runtime** 和一款已安装的[支持客户端](#支持哪些-agent)。首次安装需要联网下载桌面依赖。Guardian 默认在本机检查，无需配置模型或 API 密钥。

### 1. 下载并安装

下载不需要 Fork 或 Star。请选 **AI-Guardian-Windows.zip**，GitHub 自动生成的 `Source code` 压缩包不支持原地升级。

- **正式版**　[查看 Releases](https://github.com/Rant-yang/ai-guardian/releases)。如果列表为空，请用下面的预览包。
- **预览版**　登录 GitHub，打开 [Windows preview](https://github.com/Rant-yang/ai-guardian/actions/workflows/windows-preview.yml)，选最近一次通过的 main 构建。在页面底部的 Artifacts 下载 **AI-Guardian-Windows**，解开外层后再解压里面的 ZIP。

把文件放在准备长期保留的目录，双击 **Install.cmd**。安装器会创建独立的 Python 环境、安装依赖并打开控制台。以后双击 **Guardian.vbs**。

<details>
<summary>使用 Git 或核对内测包来源</summary>

```powershell
git clone https://github.com/Rant-yang/ai-guardian.git
cd ai-guardian
.\Install.cmd
```

下载预览包后，可按[试用指南](TRIAL.md#核对下载来源可选)核验。内测包未提供 Windows 发布者签名。遇到系统拦截请保留防护并反馈。

</details>

### 2. 选择你想监督的 Agent

在控制台打开 **管理接入与模式 → 只读扫描本机 Agent → 勾选客户端 → 预览全局接入 → 确认接入**。

扫描只读。预览会列出每个客户端的配置文件、改动和已保存模式。首次试用建议选「陪伴观察」。重新接入会沿用上次的模式，**严格保护在后台离线时也可能阻断读写**。

确认后对当前用户生效，可能覆盖多个项目。工具参数会发给本机 Guardian 检查。改写已有配置前在同一目录备份，保留其他插件、模型、API 和权限设置。备份可能包含原配置的私密内容，请勿分享。

### 3. 照常使用 Agent

保存工作后按平时的方式重开客户端，按需确认信任。例如 DeepSeek Harness 用户可在项目目录的终端运行 `dsh web`。交给它一个实际任务，控制台会自动显示该客户端上报的工具动作及回执。纯聊天可能没有工具调用。无需额外验证按钮或专用启动器。

打开「接入能力与诊断」，查看最近同步时间、本次启动后的检查与回执。只有历史记录时，还不能确定当前客户端已经加载。[看图了解接入状态](docs/quick-start.md#怎样知道接入成功)

### 4. 打开悬浮球，继续工作

从控制台打开桌面悬浮球，或双击 **`Guardian-Overlay.vbs`**。以后使用 **`Guardian.vbs`** 打开控制台，启动器会复用健康的后台服务。

关闭网页后，后台继续监督。关闭球只会停止桌面提醒。重启电脑后接入配置保留，默认需重新启动 Guardian。想让球随登录出现，可在左侧「接入与覆盖」开启 **登录后自动启动悬浮球**，只启动后台与球。换目录前请先关闭此开关。

## 以后如何升级

- **日常使用**　在「接入与覆盖 → 版本更新」点击「检查更新」，或开启「每天自动检查新版」。有新版时控制台显示版本号，桌面球悬停工具栏显示蓝点。确认后才下载和重启。也可双击原目录的 **Update.cmd**。
- **从 Preview 06 / 07 升级**　完整解压新包到临时目录，不要先安装。在新包双击 **Update.cmd**，选择原来使用的 Guardian 目录并确认。更新完成后继续使用原目录。已指向其他安装的 Agent 不会自动迁移。
- **源码用户**　Git 工作区只提示版本，使用 Git 更新。GitHub 自动生成的 Source code 压缩包不带安装清单，不支持原地升级。

更新前请完成任务和审批。重启期间监督短暂停止，严格保护可能影响工具调用。详见[升级和恢复](docs/maintenance.md#更新与移动目录)。

## 支持哪些 Agent

Codex 接入不包括普通 ChatGPT 网页对话。

扫描会检查已知客户端的安装与配置线索。下表九款已有接入实现。Kimi Code CLI、腾讯 CodeBuddy Code、TRAE 目前只识别安装线索。发现程序后，还要用一次真实工具调用验证接入。

**装在 D 盘也能找到吗？** Windows 版检查 PATH、常用包管理器目录和各本地固定盘的常见位置。自定义目录可以在「管理接入与模式 → 没找到？补充安装目录」粘贴程序所在文件夹或 npm 安装目录。补充路径只用于当次发现，不会执行其中的程序。请在预览中核对实际配置路径，同一用户的多个安装可能共用一份配置。

| 客户端 | 接入方式 | 当前能力与限制 |
| --- | --- | --- |
| **DeepSeek Harness（实验）** | Cordis 用户补丁 | 仅覆盖加载插件的 DSH 工具管线，需重启服务。待审批动作授权后需重新发起 |
| **通义 Qwen Code（实验）** | 用户级工具前后 Hooks | 支持执行前检查、客户端确认与回执。请在自己的版本验证 |
| **Claude Code** | 用户级工具前后 Hooks | 支持检查、原生确认和拒绝；受客户端版本、信任及启用状态影响 |
| **OpenCode** | 用户级插件 | 多会话事件汇聚；待审批动作需授权后重新发起 |
| **Codex** | 原生 PreToolUse / PostToolUse Hooks | 需要支持 Hooks 的版本与客户端信任；本机已有监督可用反馈，其他版本仍需验证 |
| **Google Antigravity（实验）** | App、IDE、CLI 共用用户级工具前后 Hooks | 接收工具检查与回执，待审批动作授权后需重试。已通过隔离协议测试，真实会话待验收 |
| **Gemini CLI** | BeforeTool Hook | 已有真实 CLI 合成场景验证；暂不提供关联执行回执 |
| **Qoder CLI（实验）** | 工具前后 Hooks | 已处理本机启动 Shell 兼容问题；真实会话完整验收与自动返回原窗口尚未完成 |
| **Pi Coding Agent（实验）** | 原生扩展 | 已有隔离 CLI/RPC 执行验证；日常终端体验与来源窗口仍需验证 |

**Antigravity 用户**请核对 [Google 原生 Hooks](https://antigravity.google/docs/hooks/) 的用户配置 `~/.gemini/config/hooks.json`。此项与 Gemini CLI 分开，同一用户的 App、IDE、CLI 只需勾选一次。各端是否加载请分别验证。用户钩子未加载、超时或进程失败时，客户端仍可能执行动作。[查看接入说明](docs/quick-start.md#antigravity)

通过用户级 Hook 或插件接入后，支持的后续会话可共用本地服务，无需每次在专用终端输入启动包装命令。已经运行的客户端可能需要重启或重新加载。

**同时开了几段对话？** 在事件详情点「备注会话」，例如「商城 · 清理缓存」，再点「只看这段会话」。备注仅在当前页面有效。客户端有上报时，详情还会显示工作目录末级名称、轮次短码和近期动作。Guardian 不读取聊天记录来推测原指令。详见[来源核对说明](docs/source-navigation.md)。

## 观察与保护，由你选择

| 模式 | 行为 | 适合的使用方式 |
| --- | --- | --- |
| **陪伴观察（默认）** | 记录动作与风险提示，不主动阻断工具调用 | 先了解 Agent 行为，验证接入，日常低打扰使用 |
| **高危拦截** | 仅在后台在线、客户端支持执行前检查时拒绝命中直接拒绝规则的动作，其余放行，不弹审批 | 日常专注工作，只想拦住部分破坏性操作 |
| **严格保护（主动启用）** | 在支持的执行前接口请求拒绝或确认 | 希望对风险动作进行执行前干预，并接受服务异常时可能阻止动作 |

在「管理接入与模式」→「真实客户端模式」按客户端选择并保存，下一次工具检查生效。**高危拦截**目前针对规则能识别的递归删除和磁盘破坏等操作。敏感文件访问、网络提交等复核项会静默放行，仍可在「风险事件」回看。普通单文件删除也可能通过。后台离线时此档不拦截，客户端自身权限仍生效。

**严格保护**可让需要人工判断的行为进入确认流程。一次授权绑定客户端、会话、工具和参数，并设有效期。参数变化必须重新检查。支持原生确认的使用客户端确认，不支持暂停恢复的需要重新发起，Guardian 不自动重放动作。

观察模式下的风险提示不代表动作已经被拦截。详情会区分判定、授权和执行回执，未收到回执时不宣称成功。关闭弹窗不等于批准动作。详见 [保护与审批流程](docs/protection-workflow.md)。

## 哪些数据会离开电脑

- 默认使用本地规则，无遥测或隐式云端检测调用。后台仅监听本机回环地址。
- 控制台管理与适配器上报使用不同凭据，上报凭据不能审批或修改配置。
- 可选本地模型摘要复核需要显式操作，不改变规则或审批决定；执行前语义通道目前为默认关闭的实验功能。Ollama 在线不等于 Agent 已接入。
- 提供录屏隐私模式，隐藏目标、会话与配置线索；它不会遮挡其他应用或透明窗口背后的桌面。
- 手动检查更新或开启每日检查后，Guardian 会向 GitHub 查询版本，不上传工具事件。

详见 [隐私说明](docs/privacy.md)、[本地模型复核](docs/local-review.md) 和 [语义实验说明](docs/semantic-evaluation.md)。

## 遇到问题

欢迎[提交使用反馈](https://github.com/Rant-yang/ai-guardian/issues/new)。告诉我们客户端和版本、卡在哪一步、预期和实际现象即可。公开反馈请隐去真实项目名、聊天、路径和密钥。

| 你遇到的情况 | 从这里开始 |
| --- | --- |
| 安装中断、依赖不完整 | 重新运行 `Install.cmd`，复用或修复项目环境 |
| 桌面打不开、想检查接入 | 双击 `Check.cmd`，无需启动后台即可检查配置 |
| 想反馈试用问题 | 双击 `Feedback.cmd`，查看生成的诊断 JSON 后自行发送；不会自动上传 |
| 暂时停止后台 | 关闭 Guardian 窗口，再双击 `Stop.cmd` 确认；严格保护模式下 Agent 可能因此暂停动作 |
| 不再使用或准备移动目录 | 先运行 `Disconnect.cmd`，核对预览并输入 `REMOVE` 撤销本安装拥有的接入 |

诊断报告只包含程序摘要、系统类型、Python/依赖版本及客户端配置状态，不包含聊天、日志、令牌或配置正文。**不要上传整个 `.local`**，其中可能包含凭据和行为记录。

撤销后关闭 Guardian 窗口，双击 `Stop.cmd`，确认后正常停止后台，并重新打开 Agent 验证普通读写。遇到配置冲突时保留项目目录，按提示处理；不要先删除或移动文件夹。完整步骤见 [维护、更新与退出指南](docs/maintenance.md)。

## 已知限制

- Guardian 只能检查已接入客户端上报的工具动作。规则会误报，也会漏报。它不提供操作系统级隔离。
- [回到原会话](docs/source-navigation.md)取决于客户端。Codex 和 OpenCode 可请求打开或选择会话，Claude 可尝试前置终端，无法保证回到原标签页。
- 多屏缩放、休眠恢复和长时间运行还需要更多实机反馈。云端复核尚未接入主判定流程。

## 参与开发

如果 Guardian 帮你发现了一次意料之外的操作，欢迎点个 Star。遇到误报或漏报，可以[开一个 Issue](https://github.com/Rant-yang/ai-guardian/issues/new)，用虚构路径描述当时的动作和你希望看到的结果。

想加一款 Agent、修复兼容问题或改进教程？欢迎 Fork 后从自己的分支向 `main` [提交 PR](https://github.com/Rant-yang/ai-guardian/pulls)。一个 PR 尽量只解决一个问题，写清复现步骤和验证结果。请勿提交真实对话、密钥或本机配置。

项目许可证尚未确定。

<details>
<summary>开发与验证</summary>

主服务使用 Python 标准库，桌面依赖见 `requirements-desktop.txt`。安装器支持 `-CheckOnly` 检查前置条件，或 `-NoOpen` 安装后不启动。默认不安装登录自启动。

首次启动优先使用本机端口 8765。遇到端口占用时，双击 `Guardian.vbs` 会自动选择空闲端口，保留其他程序运行。以后启动会优先复用上次的地址。旧书签打不开时，请重新双击启动器。控制台、悬浮球、未指定端口的客户端和 `Stop.cmd` 会读取项目自己的 `.local/service-endpoint.json`。手工指定端口时不会自动切换。

```powershell
python -m unittest discover -s tests -q
node --test tests/dashboard.test.cjs tests/viz.test.cjs tests/dsh-plugin.test.mjs
```

测试涉及规则、审批绑定、配置合并与撤销、接口认证、前端交互和动画。请区分模拟协议验证、真实客户端验收与人工体验反馈。

</details>

宣传片使用 [Lobe Icons](https://github.com/lobehub/lobe-icons) 提供的品牌图标，见[素材说明](docs/media-notices.md)。各商标归其权利人所有。

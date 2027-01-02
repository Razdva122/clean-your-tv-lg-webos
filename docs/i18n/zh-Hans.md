# Clean Your TV — 用户指南

Clean Your TV 为 LG webOS 提供个人主屏幕：按自己的顺序排列应用，此菜单没有推广内容行。使用电脑或 Android 手机安装，设置完成后即可关闭电脑。

## 1. 下载安装程序

点击适合设备的图片。按钮下载最新已发布版本。Mac 请选择 Apple Silicon（M1 或更新）或 Intel，可在 Apple 菜单 → 关于本机中查看。

[![下载 — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![下载 — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![下载 — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![下载 — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![下载 — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup 需要 webOS 4.0 或更高版本。若系统版本较低，请使用电脑版安装程序。

如果 [Homebrew Channel](../../README.md#install-with-homebrew-channel) 中显示两个安装程序，只有已取得 root 权限的电视才应选择 **CYTV Root Setup**。使用 Developer Mode 且没有 root 权限时，请打开 **CYTV No-root Setup**。确认添加软件源。全新安装时，请按 Setup 中的列表先安装 CYTV Home，如果列表中有 CYTV Overlay，接着安装它，最后安装 CYTV Helper。每次安装后都返回 Setup。看到 3/3（不含 Overlay 时为 2/2）后，打开 Helper 并确认 LG 配对请求。

如果三个组件中只缺少 Overlay，且 Setup 提示安装，请从同一软件源安装它。如果已安装的是双组件套装，请保留 Home 和 Helper，不要手动添加 Overlay。如果 Setup 提供迁移选项，请按提示在电脑上检查能否迁移。

如果 Setup 无法检查旧版 Helper 的状态，请确认它已停止运行，然后选择 **Check again**。

如果 **CYTV Root Setup** 在初次检查时显示“**Homebrew 拒绝访问**”，说明软件包尚未开始安装。在 webOS 11 或更高版本上，如有需要，请将 Homebrew Channel 更新至 0.8.0 或更高版本。在 Root Setup 中选择**检查状态**。如果仍无法访问，请使用电脑或 Android 版安装程序。

如果 **CYTV Root Setup** 中的安装中断，请重新打开该应用并选择 **检查状态**。如果出现 **继续原操作**，请选择该选项，不要重新安装。

<a id="选择版本"></a>

<a id="安装之前"></a>

## 2. 选择版本

打开电视，将电视与电脑或手机连接到同一家庭网络。出现提示时，允许 CYTV 访问本地网络。

- **No-root** — 电视没有 root 权限时选择。按下方步骤设置 Developer Mode。
- **Root** — 已有 SSH root 访问权限时选择。安装程序不会为电视获取 root。请勿在此电视上开启 Developer Mode；保留 SSH 访问和恢复数据。

选择 Root 后，安装程序会自动选择兼容的软件包。如果提示无法自动更新，请先阅读限制说明，再决定是否继续。

如果安装程序提供 **No-root** 选项，可以使用现有的 root SSH 连接继续。此选项无需 Developer Mode。

[详细安装指南](../INSTALL.md) · [兼容性](../COMPATIBILITY.md)

### 设置 Developer Mode（No-root）

Developer Mode 让 CYTV 可以在没有 root 的电视上安装应用。

1. 在电视上打开 LG Apps，搜索并安装 Developer Mode。
2. 打开 Developer Mode 并登录 LG Developer 账号。如需注册，请访问 [LG Developer](https://webostv.developer.lge.com)。
3. 开启 Dev Mode Status。电视将重启，然后请重新打开 Developer Mode。
4. 开启 Key Server 并保持 Developer Mode 打开。将其中的 IP Address 填入 CYTV 的电视地址栏。
5. 输入电视上 Developer Mode 显示的六位 Passphrase，注意区分大小写。

请使用电视上的代码，而非 LG 账号密码。如未显示代码，请开启 Key Server。

配对是单独的步骤：电视提示时，请用遥控器允许 CYTV 连接。 如果电视拒绝请求，请在 CYTV 中确认重新配对，安装程序会继续使用同一台电视的连接。

如果电视远程控制连接被拒绝，请保持电视开机，并在电脑上确认可以访问 TCP 3001 端口。然后在电脑端安装程序中选择 **重试**。

如果首次安装 No-root 时提示无法读取 HDMI 输入，仍可使用已找到的应用继续安装。

请保持 Developer Mode 有效：计时结束前打开它，并在电视联网时按 EXTEND。过期后 LG 可能会删除这些应用。

<a id="安装与选择语言"></a>

## 3. 打开安装程序

- **Windows x64：**下载 `cytv-windows-x64-desktop.zip`，在资源管理器中选择“全部解压缩”，然后打开 `cytv-desktop/cytv-desktop.exe`。保留旁边的 `_internal` 文件夹。
- **macOS 13+：**解压 `cytv-macos-arm64.zip`（Apple Silicon）或 `cytv-macos-x64.zip`（Intel），将 `cytv.app` 移到“应用程序”后打开。允许本地网络访问。若被阻止，仅对可信项目下载使用“隐私与安全性 → 仍要打开”；不要禁用 Gatekeeper。
- **Linux x64：**在 Ubuntu 22.04+、Debian 12+ 或 Mint 21+ 中，用图形软件包安装程序打开 `cytv-linux-x64.deb`，安装后从应用菜单启动 Clean Your TV。桌面库可能需要联网下载。不含 Linux ARM。

**Android ARM64：**需要 Android 7+、WebView/Chrome 108+ 的 64 位 ARM 手机。打开下载的 APK，按 Android 提示允许从该来源安装。打开 CYTV，在右上角选择语言。更新时不要卸载应用或清除数据。

桌面向导自动选择系统语言，也可手动选择并保存。电视端在**设置 → 语言**中选择，或使用系统/自动选项。安装程序与电视偏好独立。完整代码见[语言索引](../LANGUAGES.md)。

## 4. 安装到电视

1. 在电脑上选择**设置我的电视**，然后从列表中选择电视。如果找不到电视，可手动输入电视的 IP 地址，或点击**扩展搜索**，选择家庭网络，再点击**搜索此网络**。搜索会向所选网络中的其他设备发送请求。在 Android 上搜索并选择同一网络中的电视，也可以手动输入电视的 IP 地址。
2. 选择 **No-root** 或 **Root**，继续前确认电视是否正确。选择 No-root 后，可跟随指引逐步设置 Developer Mode。如果电视已准备好，可以跳过指引。
3. No-root：输入 Developer Mode 的代码并在电视上允许连接。Root：使用现有 SSH 凭据。仅在可信网络中为自己的电视确认新 SSH 身份。如果已保存的密钥发生变化，请停止并检查原因。
4. 按向导提示操作。完成前保持电视开启，不要切换网络或关闭 CYTV。不要强行停止 Android 应用。

结果页面上带星号的链接可打开 GitHub 项目页面。你可以直接关闭安装程序，无需打开链接。

**维护 → 仅检查存储空间**. 选择已配对的 No-root 电视（Developer Mode）。 仅供估算。不会发送任何安装包。

Home 和 Helper 共用一份空间估算。只有包含独立屏保软件包的安装程序才提供 1080p 选项。

通过 Developer Mode 首次安装 No-root 时，如果完整软件包空间不足，CYTV 可能显示两种空间估算。仅在接受保留 1080p 视频和静态图片、移除内置 4K 视频时确认。按 Enter 取消。如果安装中断，请保留已保存的连接和恢复数据。只有验证所有软件包后才能完成设置。 安装中断后可能需要单独卸载。只能移除本次安装中已验证的软件包。

如果无法使用 1080p，请查看空间估算下方的原因。如果无法确认是首次安装，请保留电视上的文件并分享诊断报告。

如果电脑下载图标过慢，请选择“跳过其余图标”继续安装。

在桌面安装程序中，连接检查成功后，选择 **继续设置**，即可保留相同的电视连接和版本。向导会说明之前的安装状态；技术结果位于详情中。如果之前的操作需要恢复，请先使用提供的恢复操作。设置程序会检查已安装的版本，并在更改前请求确认。 向导会重新检查已保存的重启请求，仅在当前清理确认需要时才要求重启电视。

如果安装 Root 时提示替换当前的 Home 集成，请仅在需要恢复 LG Home 并继续时确认。拒绝后会继续使用当前的 Home。

Root 安装程序会在需要时自动使用经过验证的内部临时存储空间，无需 USB 存储设备；如果存储检查失败，请保留恢复数据并保存诊断报告。

<a id="未发布候选版通过-homebrew-设置-root"></a>

### 如果电视上已经打开 CYTV Installer

选择**安装并启用**，然后确认一次。安装程序会一起安装 Root Home、Root Updater 和 System Updater。安装后，按主页键即可打开 Root Home。如果已触发紧急停用，Root Home 将保持停用。如果安装程序提示在电脑上继续设置 Root，请转到电脑操作。如果提示改用 No-root，请使用电脑或 Android 设备上的安装程序。

在 No-root 或标准版 Root Home 中选择 Ribbon 主题后，启动时会显示你的壁纸和卡片。在全屏应用或 HDMI 输入画面中按 Home，卡片就会叠加在当前画面上。按返回键可收起卡片并回到原来的屏幕。要在卡片栏中调整顺序，请在要移动的卡片上长按 OK，直到出现箭头。松开 OK，再按左键或右键移动卡片。按 OK 保存，或按返回键取消。

安装完成后，Root Home 会打开**设置电视**。在**主题**中选择内置主题。要更改广告或推荐设置，请打开**调整 LG 设置**，勾选所需选项，再选择**应用所选设置**，并逐项检查结果。如需恢复已保存的初始值，请勾选对应选项，再选择**还原所选设置**。选择**打开 Home**即可进入主屏幕。之后可以通过**设置 → 高级 → 设置电视**重新打开。

如果安装程序提示出现问题，请按照屏幕上的步骤操作。保存诊断报告可在电视上保留一份副本。你可以在安装程序或磁贴的恢复界面中再次打开报告，也可以用手机扫描其中的二维码。 检查列表会显示已完成的项目、当前步骤和失败位置。扫描二维码以下载 JSON 报告或打开预填的 GitHub 问题草稿。提交前请简要描述遇到的问题。

仅删除 CYTV Root Setup 后，Root Home 仍可正常运行。请保留安装程序，以便直接在电视上恢复或彻底卸载。

要在电视上卸载，请在 Root Home 打开**设置 → 高级 → Clean Your TV 恢复**，确认完整卸载。如果提示完整重启，请重启电视，重新打开 Clean Your TV 并继续卸载。卸载验证完成后，也可以在结果页面移除安装器磁贴。

### Home Chooser（可选，Root）

若电视安装程序要求使用 Home Chooser，请在安装 Home 前先安装并打开 Home Chooser。若 Clean Your TV 已在控制主页键，请先在 Clean Your TV 中恢复 LG Home，然后在 Home Chooser 中选择启动器。

如果已安装 Home Chooser，**CYTV Root Setup** 会将主页键交给它管理。安装前，请在 Home Chooser 中选择 LG Home，然后返回安装程序。安装后，请在 Home Chooser 中选择 Clean Your TV Home。否则由 **Clean Your TV** 直接管理。

**电脑或 Android 设备**

如果已通过 Homebrew Channel 安装 [Home Chooser](https://github.com/webosbrew/home-chooser)，Root 设置会显示一个额外步骤：**Home 键应如何工作？** 未安装 Home Chooser 时不会显示此步骤。

从电脑标准安装 Root 时，两种模式都会安装 Ribbon 所需的 Overlay。如果由 Clean Your TV 管理 Home 键，请在设置中选择 Ribbon，无需安装 Home Chooser。

- **由 CYTV 替换 Home**（默认）：Clean Your TV 通过**更改 Home**控制 Home 键。
- **由 Home Chooser 替换 Home**：Home Chooser 管理 Home 键，**更改 Home**保持关闭。

安装 Home Chooser 后请打开一次。安装前 Home Chooser 中必须选择 **LG Home**；否则设置会暂停，直到你选择它。安装后打开 Home Chooser 并选择 **Clean Your TV Home**。

电脑上的安装程序会自动检查你的选择。选择**稍后**即可跳过 Home 键测试并完成安装。在此模式下，设置中的 Home 键控制开关会隐藏。

**移除 Clean Your TV 前，请先在 Home Chooser 中选择 LG Home。**

## 5. 检查遥控器

1. 在电视上打开另一个应用，短按一次 **Home**。应打开 Clean Your TV。在向导中填写实际看到的结果；未测试时请跳过。
2. 检查方向键、OK、返回、音量和声音。

<a id="日常使用与恢复"></a>

## 6. 日常使用与恢复

如果恢复 No-root 后仍提示需要设置更新和回滚，请在电脑上运行 `cytv enable-system-updates`。选择之前保存的同一个 root SSH 连接并确认。请勿重新安装 Home。

确认删除个人壁纸后，电视壁纸库中的对应文件也会被删除。

恢复时，请分别查看主页键的跳转目标、已核实的软件包状态和未完成的步骤。如果缺少检查结果，请保留已保存的连接，并按提示执行下一步。诊断报告也包含这些信息。

在 Home 网格中，滚动 Magic Remote 滚轮可逐行移动。滚动停止后，将指针移到可见磁贴上，下次滚动便从该磁贴所在行开始；仅移动指针不会滚动网格。在 Ribbon 中，滚轮沿横向卡片条移动。

如果电视无法确认已完成的是哪个 Root 请求，请退出安装程序。如果之前的安装尚未完成，请打开已保存的电视连接的恢复选项。

使用已保存的连接运行 `cytv status --read-only`。如有提示，请输入 SSH 密码。此检查不会更改配置和恢复记录。如果恢复菜单允许使用 LG Home 完成设置，请选择此项以保持主屏幕控制关闭。否则请保留记录，不要重新安装。

要迁移现有 Root 的启动运行环境，请关闭 **Change Home**，然后通过已保存的 Root SSH 连接运行 `cytv migrate-root-startup --edition root`。应用和偏好设置会保留。如果此前的卸载操作已经更改了安装，迁移会停止。完成后，开启 Change Home，并在 Home 设置中选择启动来源。

要固定 HDMI 输入源，请在 **+ / 添加应用** 中选择它。按 OK 切换到该输入源。长按 OK 可移动或隐藏磁贴。

在 **+ / 添加应用** 列表中按 ← 进入筛选栏。按 ← 或 → 选择 **全部**、**已隐藏** 或 **HDMI 输入**，按 ↓ 返回列表。要一次添加多个磁贴，请在列表中按 →，选择 **多选**，然后按 OK 勾选项目。切换筛选条件会保留已选项目。按 → 并确认 **添加 (N)**，或按返回键取消。

在 Root 版中，如果电视检测到设备已连接但没有画面，输入源会显示**无信号**。仍可按 OK 切换到该输入源。

方向键选择磁贴，OK 打开，按住 OK 调整顺序。短按返回保留应用本身的导航和退出确认。启用 Home 控制时，短按 Home 打开 Clean Your TV。

要用短按编辑磁贴，请打开 **Home 设置 → 磁贴与网格 → 编辑磁贴**。按 OK 拾取磁贴，用方向键移动，再按 OK 放下。按返回可取消移动或退出编辑。

如果遥控器暂时断开连接，请保持 Home 控制开启。电视重新识别遥控器后，Home 控制会自动恢复。

**两秒内按 Home 三次，每次都松开**，即可返回 LG Home 并停止 Home 控制，偏好设置保留。

No-root: 要重新启动 Home 控制，请打开 Home Helper，选择启动 Helper 并确认。已保存的主屏幕选择会保留。 Root：在 Home 设置中启用 **更改 Home（Change Home）** 恢复。**仅打开一次 LG Home** 只打开 LG Home 一次，不更改路由。要持续使用 LG Home，请关闭 **更改 Home（Change Home）**。不要同时运行两种控制器。若故障重复出现，请保持 LG Home 启用。如果电视显示**恢复 LG Home**，选择后会将 LG Home 设为默认主屏幕。

如果 Home Helper 已停止，也可以在 Home 主屏幕或屏幕保护程序设置中选择**启动 Helper**。面板会检查 Helper 是否正在运行。此时 Home 按键的控制状态可能仍不可用。

在 LG Home 以面板形式打开的电视上，开启或关闭 Root 的 **Change Home** 可能会让电视界面短暂重启。重启或发生故障后，请打开 Clean Your TV 并重新开启 **Change Home**，以恢复控制。LG Home 仍可使用。

将 Home 回退到较早版本后，如需释放空间，打开**设置 → 主题**，在不可用的已下载主题旁选择**移除**并确认。

## 需要帮助？

在电脑安装程序中按 **Ctrl+F**（Mac 上按 **⌘F**），输入要在操作详情中查找的词或错误代码。按 Enter 跳到下一处，按 Shift+Enter 跳到上一处，按 Esc 清空搜索内容。

如果移除 No-root 时首次通过 Developer Mode 登录的过程被中断，请在同一台电脑上为已保存的同一台电视打开恢复选项。根据提示启用 Key Server 并输入电视当前显示的代码。若出现 `ssh-key-file`，请检查是否可以读取电脑上的原密钥文件，并保留配置文件。

如果 No-root 安装因 Ribbon 警告而停止，请保留当前安装，或使用包含更新版 Home 的安装程序。要重新安装相同版本，请先通过安装程序完整卸载 CYTV。卸载会清除 CYTV 偏好设置和配对信息。

如果显示 `ssh-identity-changed`，请停止操作并验证电视的 SSH 密钥。 [SSH 密钥变更后的恢复](../RECOVERY.md#ssh-identity-changed)

自己的 No-root 电视恢复出厂设置后，如果提示密钥已更改，请选择**恢复出厂设置后重新连接**。在可信的家庭网络中按提示操作。安装程序会保留旧配置和卸载记录。

如果电脑上的安装尚未完成，请在结果页面选择**检查恢复选项**，在看到「**检查恢复选项？**」时选择**继续**。向导会使用原先保存的电视连接。如果 No-root 的软件包操作结果未知，并且显示**检查电视状态**，请先选择该按钮。请单独确认向导提出的更改。如果仍无法继续，请保留已保存的连接和恢复数据。

如果 No-root 安装程序提示电视处于待机状态，请用遥控器开机，等待主屏幕出现。选择**检查恢复选项**。如果出现「**要完成 No-root 配置吗？**」，请确认。安装程序会继续使用已安装的包。

如果 No-root 提供**重新检查存储空间**，请选择它，在同一台电视上重新执行只读检查。检查通过后，请单独确认安装。如果发现未完成的操作，请选择**检查恢复选项**。

在电脑或 Android 上打开 No-root 的 Home 按钮诊断，选择正常按 Home，或选择要记录的情况：看直播电视时按 Home、用返回键退出应用、待机唤醒后首次按 Home，或 Home 全屏时的声音。先准备好起始画面，看到提示后再按说明使用遥控器。选择您看到和听到的结果并保存报告。

如果桌面安装程序已验证安装包，但按 Home 键无法打开 Clean Your TV，请在结果页面为 No-root 选择**Home 按钮诊断**，为 Root 选择**检查电视状态**。 No-root 会显示已记录的结果。选择**保存诊断报告**即可保留副本。

要在电脑上保留副本，请在结果页面选择**保存诊断报告…**。如需帮助，请选择**提交问题**查看草稿，再选择**复制草稿**和**打开问题报告表单**。在 **What is visible now?** 中粘贴草稿正文。如果已保存 JSON 文件，请在 **Saved diagnostic report** 下附上该文件。

求助时，请提供结果页面上的操作、所处阶段和最后通过的检查项。如果安装中断后运行了 Doctor，此页面显示的是诊断结果。问题草稿会单独列出先前的安装错误。

如果在 Root 版中[清理 WAM 缓存](../WAM-CLEANUP.md)时电视拒绝了 `codecache`，安装程序可能会单独询问是否仅清除 `cache`。默认选项为**否**。再次安装前，请检查 `/var/lib` 的可用空间。

**No-root · 未确认信号源是否已恢复**

电视仍将已删除的 Clean Your TV 应用列为信号源。 请用遥控器选择已连接设备的 HDMI 输入或直播电视，然后再次尝试返回 LG 主页。

[报告问题](../FEEDBACK.md) · [详细恢复说明（英文）](../RECOVERY.md) · [更新或卸载（英文）](../MAINTENANCE.md) · [其他语言](../LANGUAGES.md)

### 简单移除

如果 Root Beta 安装中断，请保留已保存的 Root 连接，为同一台电视选择通过 Root SSH 安装 No-root。安装程序识别出中断的安装后会自动选择恢复方式。确认移除前请备份设置。如提示重启，请在重启后再次选择同一连接。安装程序会自动清理已验证的 IPK 文件。

请使用同一保存的电视连接，在维护中选择**卸载 Clean Your TV**。确认一次后，移除实际存在的已知项目应用和文件，跳过不存在的项目；部分安装后也可使用。

如果 Root 安装显示先前 No-root 卸载的恢复选项，且 Developer Mode 的 SSH 已不可用，请使用保存的 Root 连接选择 **卸载 Clean Your TV**，并确认完整卸载。卸载验证通过后，再单独开始 Root 安装。

出现提示时，请断开电视电源后重新连接，等待网络恢复。待机或 Quick Start 不等于完全重启；CYTV 不会自动重启电视。如果清理需要 Root 权限，请使用已为同一台电视配置的 Root 连接。如果没有现有的 Root 访问权限，清理将无法完成。电视忙碌时，请稍候再试。只有验证最终清理后才显示成功。请保留密钥和原始报告。上述紧急控制及分享同意要求仍有效。

如果桌面安装程序正在等待电视上线，请在出现**继续卸载**时选择它。选择**取消**可停止等待，选择**重试**可手动检查连接。

如果卸载页面显示 **返回 LG Home**，请选择它。安装程序验证恢复成功后，选择 **继续卸载**。直接从维护菜单返回 LG Home 会保留已安装的应用。

在此步骤中，如果电脑上的 No-root 安装程序询问是否重新配对，请选择继续，然后用遥控器在电视上确认 CYTV 的请求。

如果安装程序无法验证卸载、最终清理、电视控制或软件包操作结果，或报告项目路径已更改，请使用原有的已保存连接选择 **检查恢复选项**。如果安装程序提供继续选项，请另行确认。 如果恢复 No-root 安装时出现**检查电视状态**选项，请选择该选项并保留恢复数据。

如果安装程序无法确认所要求的完全重启，请保存并附上诊断报告。保留已保存的连接和恢复数据。不要反复断电，也不要手动清除未完成的操作。

电脑上的安装程序显示「**Clean Your TV 移除已验证。**」后，选择**关闭**结束，或选择**设置我的电视**，使用同一连接和版本在同一台电视上开始新的安装。

如果卸载后 Root 设置中断，请使用原来保存的连接选择**检查恢复选项**。如果系统提示彻底删除两个版本，仅在想要从头开始时确认。请等卸载验证通过后再开始新的设置。

**重新安装 Root：**使用保存的连接，选择**设置我的电视 → Root**，并确认**重新安装 Root？**。安装程序会恢复 LG Home，并完整删除 Clean Your TV，包括其更新程序、Home Helper 和已保存的偏好设置。确认删除完成后，会安装并激活此安装程序内的软件包和 Root 运行环境。电视上的其他应用和现有 root/SSH 访问权限会保留。

如果删除期间 SSH 连接中断，请保持电脑上的安装程序打开。安装程序会尝试重新连接同一台电视，并检查还有哪些项目需要删除。确认删除完成后，重新安装会自动继续。

如果安装程序仍无法确认删除已完成，请停止操作，保留已保存的连接和恢复数据。选择 **检查恢复选项** 可以先查看下一步，再决定是否继续删除。在同一个安装程序中选择 **继续重新安装 Root** 可能立即恢复删除操作。确认删除完成后，选择**继续安装 Root**。单独选择**卸载 Clean Your TV**绝不会启动新安装。重新安装时，会预先选中您当前的 Home 键方式。

如果安装程序提示先恢复 LG Home，请使用同一 Root 连接，选择**维护 → 返回 LG Home**。确认恢复成功后，重新开始安装。

如果向导在清理时提示需要完全重启，请拔掉电视电源，重新接通并开机。启动完成后，选择 **我已重启电视 — 检查并继续**。

### 调整 LG 设置并完成 Root 回滚恢复

在桌面安装程序中，使用已保存的电视连接打开 **维护 → 高级选项 → 调整 LG 设置（Debloat）**。选中要更改的设置，选择 **应用选中的设置**，然后查看结果。如果之前的操作尚未解决，请先使用原有的已保存连接选择 **检查恢复选项**。

- [在 LG C3 上继续中断的 Root 设置](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) 请使用最初启动设置的电脑端安装程序。
- [Root 更新中断](../RECOVERY.md#interrupted-standalone-root-update)
- [通过电脑恢复后回滚中断](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="v110-起的可选-root-python"></a>
<a id="120-的-lg-固件更新阻止功能"></a>
<a id="130-新增功能"></a>
<a id="130-新增功能--12"></a>
<a id="未发布候选版本hdmi-声音恢复root"></a>
<a id="主题-154"></a>
<a id="设置分类未发布候选版本"></a>
<a id="自动图形分辨率候选版本"></a>
<a id="更新与移除"></a>
<a id="帮助与详细说明"></a>
<a id="主题"></a>
<a id="设置分类150"></a>
<a id="自动图形分辨率160"></a>
<a id="存储空间"></a>

详细英文参考：[要求](../COMPATIBILITY.md) · [遥控器](../CONTROLS.md) · [主题](../THEMES.md) · [更新](../UPDATES.md)。

<a id="未发布候选版本unreleased电视上的旧版-nodejs"></a>
<a id="电视上的旧版-nodejs已随-v1120-发布"></a>
<a id="简单移除v1110"></a>

## 使用设置

在**设置 → 磁贴与网格**中开启**常用应用优先**。快捷栏保留原有顺序。长按 OK 可按手动顺序移动或隐藏磁贴。关闭此选项即可恢复手动顺序。 也可在 cytv 安装程序的设置末尾选择此选项。

用 ↑ ↓ 选择分类，再按 → 或 OK 进入。← 返回分类；返回键先回到分类，再关闭设置。重新进入分类时，焦点返回上次可用的控件。“列数”中的方向键对应三列网格。“语言”会聚焦当前选中的语言。

在**主题**中，按右方向键进入已安装的主题卡片。选中卡片后按 OK 应用主题。选择**添加主题**可从电脑接收主题，也可输入主题 ID。

在**主题展示**中，两个版本号之间的箭头表示有可用更新。删除 Minimal 前，请核对卡片上的版本和来源。@invrnt 发布的是**原版**，@razdva122 发布的是**分支版**。

在 **设置 → 主页键 → 时间格式** 中选择 **自动（电视区域设置）**、**12 小时制**或 **24 小时制**。

**设置 → 报告错误 → 在 GitHub 上打开表单**

扫描二维码，在手机上打开表单。两种方式都会自动填写可获取的电视型号、固件、webOS SDK、版本类型、Home 和 Helper 版本、主题及语言信息。提交前请核对信息，描述问题并填写复现步骤。

在 No-root 版本中，打开**设置 → 主页键 → 从待机唤醒时保留 HDMI 或电视直播画面**。

如果电视从待机唤醒后已经显示游戏机、电视直播或其他输入源的画面，就会保留该画面。Home 键照常使用。此选项默认关闭。

如果 No-root 无法读取 Home 状态，请选择重试。控件不可用不代表 Home 控制已关闭。在壁纸中可从手机或 CYTV 上传图片；有可用壁纸时才显示画质和调暗选项。删除个人壁纸需要确认；取消会保留壁纸。

## 天气

打开设置中壁纸下方的天气。开启天气后，在城市中手动搜索并确认地区和国家，或选择自动，根据网络连接估算城市。VPN 可能影响结果；如果未找到城市或结果不正确，请手动搜索。已识别或选择的城市会显示在设置中。选择 °C / m/s 或 °F / mph，以及可用的简洁、当前、详细或四天预报格式。预览会采用当前主题；“示例”表示演示数据。Liquid Glass 仅支持简洁格式。Ribbon 和 Atmosphere 不显示天气。关闭天气会停止请求，并隐藏城市、单位和格式选项；仍可选择数据源。连接中断时，近期数据可能暂时保留；数据过旧后，天气会隐藏，直到成功刷新。

选择预报来源：Auto、MET Norway 或 Open-Meteo。Auto 先尝试 MET Norway，失败时尝试一次 Open-Meteo，之后复用上次成功的来源和缓存。手动选择的来源不会自动切换。新设置默认使用 Auto；以前保存且未指定来源的设置保留 Open-Meteo。设置中会显示实际来源。可用性取决于网络。MET 刷新间隔至少三小时，缓存最长保留六小时。缺少的字段会隐藏：MET 不提供体感温度或降水概率。每日范围汇总预报时点的数据，并非实测极值。

预报坐标发送至 api.met.no 或 api.open-meteo.com，城市搜索发送至 geocoding-api.open-meteo.com。可选的自动定位会向 get.geojs.io 发送公网 IP。连接使用 HTTPS，无需 API 密钥。位置、来源和缓存保存在电视上。“数据来源”包含服务条款和署名，包括挪威气象研究所（MET Norway，CC BY 4.0）。

点击天气标题旁的“数据来源”可查看服务和许可信息。

## 从iPhone上传壁纸

打开设置 → 壁纸 → 上传个人壁纸 → 从手机上传并扫描二维码。选择JPG、PNG或HEIC/HEIF，裁剪、确认画质限制后发送，再在电视上选择应用。Safari使用原生HEIC支持；Chrome、Firefox等现代浏览器会在需要时使用内置的本地解码器。转换在手机上完成，不使用外部服务。取消或选择其他文件会停止转换。输入上限为32 MiB和5000万像素，输出最高为1080p和2 MiB。转换失败时请换一张照片或使用JPG/PNG。此功能适用于手机页面，不适用于Mac应用。

## 设置你的 Clean Your TV

未保存过设置时，屏幕保护程序默认开启。要关闭它，请打开 **Home 设置 → 屏幕保护程序**。

选择主题前，在 **Debloat** 中选择要更改的 LG 广告、推荐、隐私和通知设置，并逐项查看结果。如果安装程序无法读取原始值，就无法保存该值以供自动恢复。选择**跳过 Debloat**可保留当前设置。

如果电视拒绝更改，请在[使用遥控器调整隐私设置的指南（英文）](../PRIVACY.md)中查看适合您机型的步骤。

如果电视提供相应设置，两个版本都可以关闭 LG 推广直播。

在隐私设置中，可分别关闭向 LG 上传调试日志和故障日志的功能。无法读取原值的设置将被跳过。在 No-root 模式下，固件可能会拒绝更改。部分电视会在启动时重新启用调试日志上传，请在重启后检查该设置。

要撤销一项更改，请使用同一已保存的电视连接，在维护菜单中打开 Debloat。选择要恢复的设置，核对原始值后确认。在支持的电视上，可以前往所有设置 → 常规 → 频道 → 自动启动 LG Channels，选择关闭。

在 Root 版中，打开「维护」→ Debloat →「屏蔽广告和跟踪域名」。开启后，此电视会屏蔽部分广告和跟踪域名。关闭后会恢复原始 hosts 文件。部分应用仍可能显示广告。更新 Root 后，请再次检查此设置。

卸载时，可以选择恢复 Debloat 保存的原始设置。跳过恢复后，卸载会继续，这些设置保持现状。

安装成功后，选择 Classic、Liquid Glass 或 Ribbon，并开启或关闭主屏幕天气。Ribbon 不支持天气；Liquid Glass 使用简短格式。城市根据网络连接估算，可在 Home 设置中更改。

Developer Mode 的 No-root 提供自动续期；请继续检查官方计时器。通过现有 root SSH 新安装 No-root 时，设置中会隐藏 Developer Mode 标签页。Root 可通过 Homebrew Channel 阻止 LG 固件更新，包括安全更新；需要通过 Homebrew Channel 真正重启电视。CYTV 更新单独管理。

选择“保留当前设置”可跳过自定义。开关显示模式功能当前的开启或关闭状态。未更改的设置会保留。重新安装 Root 仍会按上文说明删除 CYTV 设置。请在电视上检查外观；重试前请在 Home 设置中检查未确认的选项。

## 已 root 电视上的更新

如果 Root 只显示**软件更新 → 恢复**，请打开该菜单查看状态和可用的恢复选项。这种情况下无法直接在电视上更新。

如果已配置可自行更新的 System Updater，已 root 电视上的 Root 或 No-root 可使用 **软件更新 → 打开更新中心 → 全部更新**。完成前请保持电视开机。要仅修复更新工具，请打开 Home，选择 **软件更新 → 打开更新中心 → 恢复 → 重新安装 System Updater**；Home 和设置将保留。没有 root 权限的 No-root 仍需通过电脑安装。更新带有 Ribbon 的 No-root 时，请使用上述完整更新或电脑安装程序。旧版独立 Home Updater 可能会提示签名更新不可用。

- 如果安装时显示 **Root（实验性）**，请跳过电视端更新，也不要设置 System Updater。要更换版本，需从电脑重新安装 Root。只有在接受清除 CYTV 设置的情况下，才确认 **重新安装 Root？**
- 标准版 Root 用户请先查看更新列表。只有列表中包含 **Home 控制运行时** 且 **全部更新** 按钮可用时，才点击该按钮。
- 旧版独立的 **Root Updater** 只能更新 Home。要完整更新标准版 Root，请[先设置 System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer)，再选择 **从这台电脑更新 Root**。
- 在当前安装程序中选择已保存的 Root 连接。要保留设置，请选择更新，不要重新安装。仅当卸载尚未开始且您希望保留 Home 时，才确认取消卸载请求。

如果不确定安装类型、更新不可用或恢复尚未完成，请先停止操作。在电脑上选择 **维护 → 检查电视状态**，使用已保存的连接。

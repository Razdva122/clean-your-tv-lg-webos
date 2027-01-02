# Clean Your TV — 使用者指南

Clean Your TV 為 LG webOS 提供個人主畫面：依自己的順序排列應用程式，此選單沒有贊助內容列。使用電腦或 Android 手機安裝，設定完成後即可關閉電腦。

## 1. 下載安裝程式

點選適合裝置的圖片。按鈕下載最新已發布版本。Mac 請選 Apple Silicon（M1 或更新）或 Intel，可在 Apple 選單 → 關於這台 Mac 中查看。

[![下載 — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![下載 — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![下載 — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![下載 — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![下載 — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup 需要 webOS 4.0 或更新版本。若系統版本較舊，請使用電腦版安裝程式。

如果 [Homebrew Channel](../../README.md#install-with-homebrew-channel) 顯示兩個安裝程式，只有已取得 root 權限的電視才應選擇 **CYTV Root Setup**。使用 Developer Mode 且沒有 root 權限時，請開啟 **CYTV No-root Setup**。確認新增軟體來源。全新安裝時，請依照 Setup 中的清單先安裝 CYTV Home，如果清單中有 CYTV Overlay，接著安裝它，最後安裝 CYTV Helper。每次安裝後都返回 Setup。看到 3/3（不含 Overlay 時為 2/2）後，開啟 Helper 並確認 LG 配對要求。

如果三個元件中只缺少 Overlay，且 Setup 提示安裝，請從同一軟體來源安裝它。如果已安裝的是雙元件套件，請保留 Home 和 Helper，不要手動新增 Overlay。如果 Setup 提供移轉選項，請依照提示在電腦上檢查能否移轉。

如果 Setup 無法檢查舊版 Helper 的狀態，請確認它已停止執行，然後選擇 **Check again**。

如果 **CYTV Root Setup** 在初次檢查時顯示「**Homebrew 拒絕存取**」，表示尚未開始安裝套件。在 webOS 11 或更新版本上，如有需要，請將 Homebrew Channel 更新至 0.8.0 或更新版本。在 Root Setup 中選擇**檢查狀態**。如果仍無法存取，請使用電腦或 Android 版安裝程式。

如果 **CYTV Root Setup** 中的安裝中斷，請重新開啟該應用程式並選擇 **檢查狀態**。如果出現 **繼續原操作**，請選擇該選項，不要重新安裝。

<a id="選擇版本"></a>

<a id="安裝之前"></a>

## 2. 選擇版本

開啟電視，將電視與電腦或手機連接到同一家庭網路。出現提示時，允許 CYTV 存取本地網路。

- **No-root** — 電視沒有 root 權限時選擇。依下方步驟設定 Developer Mode。
- **Root** — 已有 SSH root 存取權限時選擇。安裝程式不會為電視取得 root。請勿在此電視上開啟 Developer Mode；保留 SSH 存取和復原資料。

選擇 Root 後，安裝程式會自動選取相容的套件。如果提示無法自動更新，請先閱讀限制說明，再決定是否繼續。

如果安裝程式提供 **No-root** 選項，可以使用現有的 root SSH 連線繼續。此選項無需 Developer Mode。

[詳細安裝指南](../INSTALL.md) · [相容性](../COMPATIBILITY.md)

### 設定 Developer Mode（No-root）

Developer Mode 讓 CYTV 可以在沒有 root 的電視上安裝應用程式。

1. 在電視上開啟 LG Apps，搜尋並安裝 Developer Mode。
2. 開啟 Developer Mode 並登入 LG Developer 帳號。如需註冊，請前往 [LG Developer](https://webostv.developer.lge.com)。
3. 開啟 Dev Mode Status。電視將重新啟動，之後請再次開啟 Developer Mode。
4. 開啟 Key Server 並保持 Developer Mode 開啟。將其中的 IP Address 填入 CYTV 的電視位址欄。
5. 輸入電視上 Developer Mode 顯示的六位 Passphrase，注意區分大小寫。

請使用電視上的代碼，而非 LG 帳號密碼。如未顯示代碼，請開啟 Key Server。

配對是獨立步驟：電視提示時，請用遙控器允許 CYTV 連線。 如果電視拒絕請求，請在 CYTV 確認重新配對，安裝程式會繼續使用同一台電視的連線。

如果電視遠端控制連線被拒絕，請保持電視開機，並從電腦確認可以存取 TCP 3001 連接埠。然後在電腦版安裝程式中選擇 **重試**。

如果首次安裝 No-root 時出現無法讀取 HDMI 輸入的警告，仍可使用找到的應用程式繼續安裝。

請保持 Developer Mode 有效：計時結束前開啟它，並在電視連網時按 EXTEND。過期後 LG 可能會刪除這些應用程式。

<a id="安裝與選擇語言"></a>

## 3. 開啟安裝程式

- **Windows x64：**下載 `cytv-windows-x64-desktop.zip`，在資源管理器中選擇“全部解壓縮”，然後打開 `cytv-desktop/cytv-desktop.exe`。保留旁邊的 `_internal` 資料夾。
- **macOS 13+：**解壓 `cytv-macos-arm64.zip`（Apple Silicon）或 `cytv-macos-x64.zip`（Intel），將 `cytv.app` 移到“應用程式”後打開。允許本地網路訪問。若被阻止，僅對可信項目下載使用“隱私與安全性 → 仍要打開”；不要禁用 Gatekeeper。
- **Linux x64：**在 Ubuntu 22.04+、Debian 12+ 或 Mint 21+ 中，用圖形軟體包安裝程式打開 `cytv-linux-x64.deb`，安裝後從應用菜單啟動 Clean Your TV。桌面庫可能需要聯網下載。不含 Linux ARM。

**Android ARM64：**需要 Android 7+、WebView/Chrome 108+ 的 64 位元 ARM 手機。開啟下載的 APK，依 Android 提示允許從該來源安裝。開啟 CYTV，在右上角選擇語言。更新時不要解除安裝或清除資料。

桌面精靈會自動選擇系統語言，也可手動選擇並儲存。電視端在**設定 → 語言**中選擇，或使用系統/自動選項。安裝程式與電視偏好各自獨立。完整代碼見[語言索引](../LANGUAGES.md)。

## 4. 安裝到電視

1. 在電腦上選擇**設定我的電視**，然後從清單中選取電視。如果找不到電視，可手動輸入電視的 IP 位址，或點選**擴大搜尋**，選擇家用網路，再點選**搜尋此網路**。搜尋會向所選網路中的其他裝置傳送請求。在 Android 上搜尋並選取同一網路中的電視，也可以手動輸入電視的 IP 位址。
2. 選擇 **No-root** 或 **Root**，繼續前確認電視是否正確。選擇 No-root 後，可依照指引逐步設定 Developer Mode。如果電視已準備好，可以略過指引。
3. No-root：輸入 Developer Mode 的代碼並在電視上允許連線。Root：使用現有 SSH 憑證。僅在可信任網路中為自己的電視確認新 SSH 身分。如果已儲存的金鑰變更，請停止並檢查原因。
4. 依精靈提示操作。完成前保持電視開啟，不要切換網路或關閉 CYTV。不要強制停止 Android 應用程式。

結果畫面上標有星號的連結會開啟 GitHub 專案頁面。你可以直接關閉安裝程式，無需開啟連結。

**維護 → 僅檢查儲存空間**. 選擇已配對的 No-root 電視（Developer Mode）。 僅供估算。不會傳送任何安裝套件。

Home 和 Helper 共用一份空間估算。只有包含獨立螢幕保護程式套件的安裝程式才提供 1080p 選項。

透過 Developer Mode 首次安裝 No-root 時，若完整套件空間不足，CYTV 可能顯示兩種空間估算。僅在接受保留 1080p 影片和靜態圖片、不含內建 4K 影片時確認。按 Enter 取消。若安裝中斷，請保留已儲存的連線和復原資料。必須驗證所有套件後才能完成設定。 安裝中斷後可能需要另外解除安裝。只能移除本次安裝中已驗證的套件。

如果無法使用 1080p，請查看空間估算下方的原因。如果無法確認是首次安裝，請保留電視上的檔案並分享診斷報告。

如果電腦下載圖示過慢，請選擇「略過其餘圖示」繼續安裝。

在桌面安裝程式中，連線檢查成功後，選擇 **繼續設定**，即可保留相同的電視連線和版本。精靈會說明先前的安裝狀態；技術結果位於詳細資料中。如果先前的操作需要復原，請先使用提供的復原操作。設定程式會檢查已安裝的版本，並在變更前要求確認。 精靈會重新檢查已儲存的重新啟動要求，僅在目前清理確認需要時才要求重新啟動電視。

如果安裝 Root 時提示取代目前的 Home 整合，請只在要還原 LG Home 並繼續時確認。拒絕後會繼續使用目前的 Home。

Root 安裝程式會在需要時自動使用經過驗證的內部暫存空間，無需 USB 儲存裝置；如果儲存空間檢查失敗，請保留復原資料並儲存診斷報告。

<a id="未發佈候選版透過-homebrew-設定-root"></a>

### 如果電視上已經開啟 CYTV Installer

選擇**安裝並啟用**，然後確認一次。安裝程式會一併安裝 Root Home、Root Updater 和 System Updater。安裝後，按首頁鍵即可開啟 Root Home。如果已觸發緊急停用，Root Home 將保持停用。如果安裝程式提示在電腦上繼續設定 Root，請改用電腦操作。如果提示改用 No-root，請使用電腦或 Android 裝置上的安裝程式。

在 No-root 或標準版 Root Home 中選擇 Ribbon 主題後，啟動時會顯示你的桌布和卡片。在全螢幕應用程式或 HDMI 輸入畫面中按 Home，卡片就會顯示在目前的畫面上。按返回鍵可收起卡片並回到原來的畫面。如要在卡片列中調整順序，請在要移動的卡片上長按 OK，直到出現箭頭。放開 OK，再按左鍵或右鍵移動卡片。按 OK 儲存，或按返回鍵取消。

安裝完成後，Root Home 會開啟**設定電視**。在**主題**中選擇內建主題。若要變更廣告或推薦設定，請開啟**調整 LG 設定**，勾選所需項目，再選擇**套用所選設定**，並逐項檢查結果。若要恢復已儲存的初始值，請勾選對應項目，再選擇**還原所選設定**。選擇**開啟 Home**即可進入主畫面。日後可透過**設定 → 進階 → 設定電視**重新開啟。

如果安裝程式顯示問題，請依照畫面上的步驟操作。儲存診斷報告會在電視上保留一份副本。您可以在安裝程式或圖磚的復原畫面重新開啟報告，也可以用手機掃描其中的 QR 碼。 檢查清單會顯示已完成的項目、目前步驟和失敗位置。掃描 QR 碼以下載 JSON 報告或開啟預填的 GitHub 問題草稿。送出前請簡述遇到的問題。

只刪除 CYTV Root Setup 後，Root Home 仍會繼續運作。請保留安裝程式，以便直接在電視上復原或完整解除安裝。

要在電視上解除安裝，請在 Root Home 開啟**設定 → 進階 → Clean Your TV 還原**，並確認完整移除。如果提示完整重新啟動，請重新啟動電視，再開啟 Clean Your TV 並繼續移除。驗證完成後，也可在結果畫面移除安裝程式圖塊。

### Home Chooser（選用，Root）

若電視安裝程式需要 Home Chooser，請在安裝 Home 前先安裝並開啟 Home Chooser。若 Clean Your TV 已控制首頁鍵，請先在 Clean Your TV 中還原 LG Home，再到 Home Chooser 選擇啟動器。

如果已安裝 Home Chooser，**CYTV Root Setup** 會將首頁鍵交由它管理。安裝前，請在 Home Chooser 中選取 LG Home，然後返回安裝程式。安裝後，請在 Home Chooser 中選擇 Clean Your TV Home。否則由 **Clean Your TV** 直接管理。

**電腦或 Android 裝置**

如果已透過 Homebrew Channel 安裝 [Home Chooser](https://github.com/webosbrew/home-chooser)，Root 設定會顯示一個額外步驟：**Home 鍵應如何運作？** 未安裝 Home Chooser 時不會顯示此步驟。

從電腦標準安裝 Root 時，兩種模式都會安裝 Ribbon 所需的 Overlay。如果由 Clean Your TV 管理 Home 鍵，請在設定中選取 Ribbon，無須安裝 Home Chooser。

- **由 CYTV 取代 Home**（預設）：Clean Your TV 透過**變更 Home**控制 Home 鍵。
- **由 Home Chooser 取代 Home**：Home Chooser 管理 Home 鍵，**變更 Home**保持關閉。

安裝 Home Chooser 後請開啟一次。安裝前 Home Chooser 中必須選擇 **LG Home**；否則設定會暫停，直到你選擇它。安裝後開啟 Home Chooser 並選擇 **Clean Your TV Home**。

電腦上的安裝程式會自動檢查你的選擇。選取**稍後**即可略過 Home 鍵測試並完成安裝。在此模式下，設定中的 Home 鍵控制開關會隱藏。

**移除 Clean Your TV 前，請先在 Home Chooser 中選擇 LG Home。**

## 5. 檢查遙控器

1. 在電視上開啟另一個應用程式，短按一次 **Home**。應開啟 Clean Your TV。在精靈中填寫實際看到的結果；未測試時請略過。
2. 檢查方向鍵、OK、返回、音量和聲音。

<a id="日常使用與恢復"></a>

## 6. 日常使用與恢復

如果復原 No-root 後仍提示需要設定更新和回復，請在電腦上執行 `cytv enable-system-updates`。選擇先前儲存的同一個 root SSH 連線並確認。請勿重新安裝 Home。

確認刪除個人桌布後，電視桌布庫中的對應檔案也會被刪除。

復原時，請分別查看首頁鍵的導向、已確認的套件狀態和未完成的步驟。如果缺少檢查結果，請保留已儲存的連線，並依提示執行下一步。診斷報告也包含這些資訊。

在 Home 網格中，捲動 Magic Remote 滾輪可逐列移動。捲動停止後，將指標移到可見圖磚上，下次捲動便從該圖磚所在列開始；僅移動指標不會捲動網格。在 Ribbon 中，滾輪沿橫向卡片列移動。

如果電視無法確認已完成的是哪個 Root 要求，請結束安裝程式。如果先前的安裝尚未完成，請開啟已儲存的電視連線的復原選項。

使用已儲存的連線執行 `cytv status --read-only`。若出現提示，請輸入 SSH 密碼。這項檢查不會變更設定檔和復原記錄。若復原選單提供使用 LG Home 完成設定的選項，請選擇此項以保持主畫面控制關閉。否則請保留記錄，不要重新安裝。

若要遷移現有 Root 的啟動執行環境，請關閉 **Change Home**，再透過已儲存的 Root SSH 連線執行 `cytv migrate-root-startup --edition root`。應用程式與偏好設定會保留。如果先前的移除作業已變更安裝，遷移會停止。完成後，開啟 Change Home，並在 Home 設定中選擇啟動來源。

若要固定 HDMI 輸入來源，請在 **+ / 新增應用程式** 中選取它。按 OK 可切換至該輸入來源。長按 OK 可移動或隱藏圖塊。

在 **+ / 新增應用程式** 清單中按 ← 前往篩選列。按 ← 或 → 選擇 **全部**、**已隱藏** 或 **HDMI 輸入**，按 ↓ 返回清單。若要一次新增多個圖塊，請在清單中按 →，選擇 **多選**，再按 OK 勾選項目。切換篩選條件時會保留已選項目。按 → 並確認 **新增 (N)**，或按返回鍵取消。

在 Root 版中，如果電視偵測到裝置已連接但沒有畫面，輸入來源會顯示**無訊號**。仍可按 OK 切換到該輸入來源。

方向鍵選擇圖塊，OK 打開，按住 OK 調整順序。短按返回保留應用本身的導航和退出確認。啟用 Home 控制時，短按 Home 打開 Clean Your TV。

若要用短按編輯圖塊，請開啟 **Home 設定 → 動態磚與格線 → 編輯圖塊**。按 OK 拿起圖塊，用方向鍵移動，再按 OK 放下。按返回可取消移動或離開編輯。

如果遙控器暫時中斷連線，請保持 Home 控制開啟。電視重新偵測到遙控器後，Home 控制會自動恢復。

**兩秒內按 Home 三次，每次都鬆開**，即可返回 LG Home 並停止 Home 控制，偏好設定保留。

No-root: 要重新啟動 Home 控制，請開啟 Home Helper，選擇啟動 Helper 並確認。已儲存的主畫面選擇會保留。 Root：在 Home 設定中啟用 **更改 Home（Change Home）** 恢復。**僅開啟一次 LG Home** 只打開 LG Home 一次，不更改路由。要持續使用 LG Home，請關閉 **更改 Home（Change Home）**。不要同時執行兩種控制器。若故障重復出現，請保持 LG Home 啟用。如果電視顯示**還原 LG Home**，選取後會將 LG Home 設為預設主畫面。

如果 Home Helper 已停止，也可以在 Home 主畫面或螢幕保護程式設定中選擇**啟動 Helper**。面板會檢查 Helper 是否正在執行。此時 Home 按鍵的控制狀態可能仍無法取得。

在 LG Home 以面板形式開啟的電視上，開啟或關閉 Root 的 **Change Home** 可能會讓電視介面短暫重新啟動。重新啟動或發生故障後，請開啟 Clean Your TV 並重新開啟 **Change Home**，以恢復控制。LG Home 仍可使用。

將 Home 回復到較早版本後，如需釋放空間，開啟**設定 → 主題**，在無法使用的已下載主題旁選擇**移除**並確認。

## 需要協助？

在電腦安裝程式中按 **Ctrl+F**（Mac 上按 **⌘F**），輸入要在操作詳細資料中尋找的字詞或錯誤代碼。按 Enter 跳到下一筆，按 Shift+Enter 跳到上一筆，按 Esc 清除搜尋內容。

如果移除 No-root 時首次透過 Developer Mode 登入的過程中斷，請在同一部電腦上為已儲存的同一部電視開啟復原選項。依提示啟用 Key Server 並輸入電視目前顯示的代碼。若出現 `ssh-key-file`，請檢查能否讀取電腦上的原始金鑰檔，並保留設定檔。

如果 No-root 安裝因 Ribbon 警告而停止，請保留目前的安裝，或使用包含新版 Home 的安裝程式。若要重新安裝相同版本，請先透過安裝程式完整移除 CYTV。移除時會清除 CYTV 偏好設定和配對資訊。

如果顯示 `ssh-identity-changed`，請停止操作並驗證電視的 SSH 金鑰。 [SSH 金鑰變更後的復原](../RECOVERY.md#ssh-identity-changed)

自己的 No-root 電視恢復原廠設定後，如果提示金鑰已變更，請選擇**恢復原廠設定後重新連線**。在信任的家用網路中依照提示操作。安裝程式會保留舊設定檔和解除安裝記錄。

如果電腦上的安裝尚未完成，請在結果畫面選擇**檢查復原選項**，看到「**檢查復原選項？**」時選擇**繼續**。精靈會使用原先儲存的電視連線。如果 No-root 的套件操作結果不明，且畫面上有**檢查電視狀態**，請先選擇該按鈕。請另外確認精靈提出的變更。如果仍無法繼續，請保留已儲存的連線與復原資料。

如果 No-root 安裝程式顯示電視處於待機狀態，請用遙控器開機，等候主畫面出現。選擇**檢查復原選項**。如果出現「**要完成 No-root 設定嗎？**」，請確認。安裝程式會繼續使用已安裝的套件。

如果 No-root 提供**重新檢查儲存空間**，請選取它，在同一台電視上重新執行唯讀檢查。檢查通過後，請另外確認安裝。如果發現未完成的作業，請選取**檢查復原選項**。

在電腦或 Android 上開啟 No-root 的 Home 按鈕診斷，選擇一般按 Home，或選擇要記錄的情況：看直播電視時按 Home、用返回鍵離開應用程式、待機喚醒後首次按 Home，或 Home 全螢幕時的聲音。先準備好起始畫面，看到提示後再依指示使用遙控器。選擇您看到和聽到的結果，然後儲存報告。

如果桌面安裝程式已驗證套件，但按 Home 鍵無法開啟 Clean Your TV，請在結果頁面為 No-root 選擇**Home 按鈕診斷**，為 Root 選擇**檢查電視狀態**。 No-root 會顯示已記錄的結果。選擇**儲存診斷報告**即可保留副本。

若要在電腦上保留副本，請在結果畫面選擇**儲存診斷報告…**。如需協助，請選擇**提交問題**檢視草稿，再選擇**複製草稿**和**開啟問題回報表單**。在 **What is visible now?** 中貼上草稿內容。如果已儲存 JSON 檔案，請在 **Saved diagnostic report** 下附上該檔案。

求助時，請提供結果畫面上的操作、所處階段和最後通過的檢查項目。如果安裝中斷後執行了 Doctor，這個畫面會顯示診斷結果。問題草稿會另外列出先前的安裝錯誤。

如果在 Root 版中[清理 WAM 快取](../WAM-CLEANUP.md)時電視拒絕了 `codecache`，安裝程式可能會另外詢問是否只清除 `cache`。預設選項為**否**。再次安裝前，請檢查 `/var/lib` 的可用空間。

**No-root · 未確認訊號源是否已還原**

電視仍將已移除的 Clean Your TV 應用程式列為訊號源。 請用遙控器選擇已連接裝置的 HDMI 輸入或電視直播，然後再次嘗試返回 LG 首頁。

[回報問題](../FEEDBACK.md) · [詳細復原說明（英文）](../RECOVERY.md) · [更新或移除（英文）](../MAINTENANCE.md) · [其他語言](../LANGUAGES.md)

### 簡單移除

如果 Root Beta 安裝中斷，請保留已儲存的 Root 連線，為同一台電視選擇透過 Root SSH 安裝 No-root。安裝程式辨識出中斷的安裝後會自動選擇復原方式。確認移除前請備份設定。如提示重新啟動，請在重新啟動後再次選擇同一連線。安裝程式會自動清理已驗證的 IPK 檔案。

請使用同一儲存的電視連線，在維護中選擇**解除安裝 Clean Your TV**。確認一次後，移除實際存在的已知專案應用程式和檔案，略過不存在的項目；部分安裝後也可使用。

如果 Root 安裝顯示先前 No-root 解除安裝的復原選項，且 Developer Mode 的 SSH 已無法使用，請用已儲存的 Root 連線選擇 **解除安裝 Clean Your TV**，並確認完整解除安裝。確認解除安裝完成後，再另行開始 Root 安裝。

出現提示時，請斷開電視電源後重新連接，等待網路恢復。待機或 Quick Start 不等於完全重新啟動；CYTV 不會自動重新啟動電視。如果清理需要 Root 權限，請使用已為同一台電視設定的 Root 連線。如果沒有現有的 Root 存取權限，清理將無法完成。電視忙碌時，請稍候再試。只有驗證最終清理後才顯示成功。請保留金鑰和原始報告。上述緊急控制及分享同意要求仍有效。

如果桌面安裝程式正在等待電視上線，請在出現**繼續解除安裝**時選取它。選擇**取消**可停止等待，選擇**重試**可手動檢查連線。

如果解除安裝畫面顯示 **返回 LG Home**，請選擇它。安裝程式確認復原成功後，選擇 **繼續解除安裝**。直接從維護選單返回 LG Home 會保留已安裝的應用程式。

在此步驟中，如果電腦上的 No-root 安裝程式詢問是否重新配對，請選擇繼續，然後用遙控器在電視上確認 CYTV 的要求。

如果安裝程式無法驗證解除安裝、最終清理、電視控制或套件操作結果，或回報專案路徑已變更，請使用原有的已儲存連線選擇 **檢查復原選項**。如果安裝程式提供繼續選項，請另行確認。 如果復原 No-root 安裝時出現**檢查電視狀態**選項，請選擇該選項並保留復原資料。

如果安裝程式無法確認所要求的完全重新啟動，請儲存並附上診斷報告。保留已儲存的連線和復原資料。不要反覆斷電，也不要手動清除未完成的操作。

電腦上的安裝程式顯示「**Clean Your TV 移除已驗證。**」後，選擇**關閉**結束，或選擇**設定我的電視**，使用相同連線和版本在同一台電視上開始新的安裝。

如果解除安裝後 Root 設定中斷，請使用原先儲存的連線選擇**檢查復原選項**。如果系統提示完整移除兩個版本，請只在想從頭開始時確認。等移除驗證通過後再開始新的設定。

**重新安裝 Root：**使用儲存的連線，選擇**設定我的電視 → Root**，並確認**重新安裝 Root？**。安裝程式會還原 LG Home，並完整刪除 Clean Your TV，包括其更新程式、Home Helper 和已儲存的偏好設定。確認刪除完成後，會安裝並啟用此安裝程式內的套件和 Root 執行環境。電視上的其他應用程式和現有 root/SSH 存取權限會保留。

如果移除期間 SSH 連線中斷，請保持電腦上的安裝程式開啟。安裝程式會嘗試重新連線至同一台電視，並檢查還有哪些項目需要移除。確認移除完成後，重新安裝會自動繼續。

如果安裝程式仍無法確認移除已完成，請停止操作，保留已儲存的連線和復原資料。選擇 **檢查復原選項** 可先查看下一步，再決定是否繼續移除。在同一個安裝程式中選擇 **繼續重新安裝 Root** 可能會立即繼續移除。確認刪除完成後，選擇**繼續安裝 Root**。單獨選擇**解除安裝 Clean Your TV**絕不會啟動新安裝。重新安裝時，會預先選取您目前的 Home 鍵方式。

如果安裝程式提示先還原 LG Home，請使用同一個 Root 連線，選擇**維護 → 返回 LG Home**。確認還原成功後，重新開始安裝。

如果精靈在清理時提示需要完整重新啟動，請拔掉電視電源，重新接上並開機。啟動完成後，選擇 **我已重新啟動電視 — 檢查並繼續**。

### 調整 LG 設定並完成 Root 回復版本後的復原

在桌面安裝程式中，使用已儲存的電視連線開啟 **維護 → 進階選項 → 調整 LG 設定（Debloat）**。選取要變更的設定，選擇 **套用選取的設定**，然後查看結果。如果先前的操作尚未解決，請先使用原有的已儲存連線選擇 **檢查復原選項**。

- [在 LG C3 上繼續中斷的 Root 設定](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) 請使用最初啟動設定的電腦版安裝程式。
- [Root 更新中斷](../RECOVERY.md#interrupted-standalone-root-update)
- [透過電腦復原後回復舊版時中斷](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="v110-起的可選-root-python"></a>
<a id="120-的-lg-固件更新阻止功能"></a>
<a id="130-新增功能"></a>
<a id="130-新增功能--12"></a>
<a id="未發佈候選版本hdmi-聲音恢復root"></a>
<a id="主題-154"></a>
<a id="設定分類未發布候選版本"></a>
<a id="自動圖形解析度候選版本"></a>
<a id="更新與移除"></a>
<a id="說明與詳細指引"></a>
<a id="主題"></a>
<a id="設定分類150"></a>
<a id="自動圖形解析度160"></a>
<a id="儲存空間"></a>

詳細英文參考：[需求](../COMPATIBILITY.md) · [遙控器](../CONTROLS.md) · [主題](../THEMES.md) · [更新](../UPDATES.md)。

<a id="未發布候選版本unreleased電視上的舊版-nodejs"></a>
<a id="電視上的舊版-nodejs已隨-v1120-發布"></a>
<a id="簡單移除v1110"></a>

## 使用設定

在**設定 → 動態磚與格線**中開啟**常用應用程式優先**。快捷列保留原有順序。長按 OK 可依手動順序移動或隱藏磚塊。關閉此選項即可恢復手動順序。 也可在 cytv 安裝程式的設定末尾選擇此選項。

用 ↑ ↓ 選擇分類，再按 → 或 OK 進入。← 返回分類；返回鍵先回到分類，再關閉設定。重新進入分類時，焦點會回到上次可用的控制項。「欄數」中的方向鍵對應三欄網格。「語言」會聚焦目前選取的語言。

在**主題**中，按右方向鍵即可移至已安裝的主題卡片。選取卡片後按 OK 套用主題。選擇**新增主題**可從電腦接收主題，也可輸入主題 ID。

在**主題展示**中，兩個版本號碼之間的箭頭表示有可用的更新。刪除 Minimal 前，請確認卡片上的版本和來源。@invrnt 發布的是**原版**，@razdva122 發布的是**分支版**。

在 **設定 → 首頁鍵 → 時間格式** 中選擇 **自動（電視地區設定）**、**12 小時制**或 **24 小時制**。

**設定 → 回報錯誤 → 在 GitHub 上開啟表單**

掃描 QR 碼，在手機上開啟表單。兩種方式都會自動填入可取得的電視型號、韌體、webOS SDK、版本類型、Home 和 Helper 版本、主題及語言資訊。送出前請核對資訊，描述問題並填寫重現步驟。

在 No-root 版本中，開啟**設定 → 首頁鍵 → 從待機喚醒時保留 HDMI 或電視直播畫面**。

如果電視從待機喚醒後已顯示遊戲主機、電視直播或其他輸入來源的畫面，就會保留該畫面。Home 鍵照常使用。此選項預設關閉。

如果 No-root 無法讀取 Home 狀態，請選擇重試。控制項無法使用不代表 Home 控制已關閉。在桌布中可從手機或 CYTV 上傳圖片；有可用桌布時才顯示畫質和調暗選項。刪除個人桌布需要確認；取消會保留桌布。

## 天氣

開啟設定中桌布下方的天氣。開啟天氣後，在城市中手動搜尋並確認地區和國家，或選擇自動，依網路連線估算城市。VPN 可能影響結果；如果找不到城市或結果不正確，請手動搜尋。已識別或選擇的城市會顯示在設定中。選擇 °C / m/s 或 °F / mph，以及可用的簡潔、目前、詳細或四天天氣預報格式。預覽會採用目前主題；「範例」表示示範資料。Liquid Glass 僅支援簡潔格式。Ribbon 和 Atmosphere 不顯示天氣。關閉天氣會停止請求，並隱藏城市、單位和格式選項；仍可選擇資料來源。連線中斷時，近期資料可能暫時保留；資料過舊後，天氣會隱藏，直到成功重新整理。

選擇預報來源：Auto、MET Norway 或 Open-Meteo。Auto 先嘗試 MET Norway，失敗時嘗試一次 Open-Meteo，之後重用上次成功的來源與快取。手動選擇的來源不會自動切換。新設定預設使用 Auto；以前儲存且未指定來源的設定保留 Open-Meteo。設定中會顯示實際來源。可用性取決於網路。MET 更新間隔至少三小時，快取最多保留六小時。缺少的欄位會隱藏：MET 不提供體感溫度或降水機率。每日範圍彙整預報時間點的資料，並非實測極值。

預報座標傳送至 api.met.no 或 api.open-meteo.com，城市搜尋傳送至 geocoding-api.open-meteo.com。選用的自動定位會向 get.geojs.io 傳送公用 IP。連線使用 HTTPS，無需 API 金鑰。位置、來源與快取儲存在電視上。「資料來源」包含服務條款與署名，包括挪威氣象研究所（MET Norway，CC BY 4.0）。

點選天氣標題旁的「資料來源」可查看服務和授權資訊。

## 從iPhone上傳桌布

開啟設定 → 桌布 → 上傳個人桌布 → 從手機上傳並掃描QR碼。選擇JPG、PNG或HEIC/HEIF，裁切、確認畫質限制後傳送，再在電視上選擇套用。Safari使用原生HEIC支援；Chrome、Firefox等現代瀏覽器會在需要時使用內建的本機解碼器。轉換在手機上完成，不使用外部服務。取消或選擇其他檔案會停止轉換。輸入上限為32 MiB和5000萬像素，輸出最高為1080p和2 MiB。轉換失敗時請換一張照片或使用JPG/PNG。此功能適用於手機頁面，不適用於Mac應用程式。

## 設定你的 Clean Your TV

未儲存過設定時，螢幕保護程式預設開啟。若要關閉，請開啟 **Home 設定 → 螢幕保護程式**。

選擇主題前，在 **Debloat** 中選取要變更的 LG 廣告、推薦、隱私與通知設定，並逐項檢查結果。如果安裝程式無法讀取原始值，就無法儲存該值以供自動還原。選擇**跳過 Debloat**可保留目前的設定。

如果電視拒絕變更，請在[使用遙控器調整隱私設定的指南（英文）](../PRIVACY.md)中查看適用於您機型的步驟。

若電視提供相應設定，兩個版本都可以關閉 LG 宣傳串流。

在隱私設定中，可分別關閉向 LG 上傳偵錯記錄與故障記錄的功能。若無法讀取原始值，安裝程式會略過該設定。在 No-root 模式下，韌體可能會拒絕變更。部分電視會在啟動時重新開啟偵錯記錄上傳，請於重新啟動後確認設定。

若要撤銷一項變更，請使用同一個已儲存的電視連線，在維護選單中開啟 Debloat。選取要還原的設定，核對原始值後確認。在支援的電視上，可前往所有設定 → 一般 → 頻道 → 自動啟動 LG Channels，選擇關閉。

在 Root 版中，開啟「維護」→ Debloat →「封鎖廣告和追蹤網域」。啟用後，這台電視會封鎖部分廣告和追蹤網域。關閉後會還原原始 hosts 檔案。部分應用程式仍可能顯示廣告。更新 Root 後，請再次檢查這項設定。

解除安裝時，可以選擇還原 Debloat 儲存的原始設定。略過還原後，解除安裝會繼續，這些設定會保持現狀。

安裝成功後，選擇 Classic、Liquid Glass 或 Ribbon，並開啟或關閉主畫面天氣。Ribbon 不支援天氣；Liquid Glass 使用簡短格式。城市會根據網路連線估算，可在 Home 設定中變更。

Developer Mode 的 No-root 提供自動續期；請繼續檢查官方計時器。透過現有 root SSH 全新安裝 No-root 時，設定會隱藏 Developer Mode 分頁。Root 可透過 Homebrew Channel 封鎖 LG 韌體更新，包括安全更新；需要透過 Homebrew Channel 真正重新啟動電視。CYTV 更新單獨管理。

選擇「保留目前設定」可跳過自訂。開關顯示模式功能目前的開啟或關閉狀態。未變更的設定會保留。重新安裝 Root 仍會按上文說明刪除 CYTV 設定。請在電視上檢查外觀；重試前請在 Home 設定中檢查未確認的選項。

## 已 root 電視上的更新

如果 Root 只顯示**軟體更新 → 還原**，請開啟該選單查看狀態和可用的還原選項。此時無法直接在電視上更新。

如果已設定可自行更新的 System Updater，已 root 電視上的 Root 或 No-root 可使用 **軟體更新 → 開啟更新中心 → 全部更新**。完成前請保持電視開機。若要僅修復更新工具，請開啟 Home，選擇 **軟體更新 → 開啟更新中心 → 復原 → 重新安裝 System Updater**；Home 和設定將保留。沒有 root 權限的 No-root 仍需透過電腦安裝。更新含有 Ribbon 的 No-root 時，請使用上述完整更新或電腦安裝程式。舊版獨立 Home Updater 可能會提示簽署的更新無法使用。

- 如果安裝時顯示 **Root（實驗性）**，請略過電視端更新，也不要設定 System Updater。若要更換版本，需從電腦重新安裝 Root。只有在同意清除 CYTV 設定時，才確認 **重新安裝 Root？**
- 標準版 Root 使用者請先查看更新清單。只有清單中包含 **Home 控制執行環境** 且 **全部更新** 按鈕可用時，才按下該按鈕。
- 舊版獨立的 **Root Updater** 只能更新 Home。若要完整更新標準版 Root，請[先設定 System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer)，再選擇 **從這台電腦更新 Root**。
- 在目前的安裝程式中選擇已儲存的 Root 連線。若要保留設定，請選擇更新，不要重新安裝。僅在移除尚未開始且您想保留 Home 時，才確認取消移除要求。

如果不確定安裝類型、更新無法使用或復原尚未完成，請先停止操作。在電腦上選擇 **維護 → 檢查電視狀態**，使用已儲存的連線。

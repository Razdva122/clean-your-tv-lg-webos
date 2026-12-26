/* Complete offline installer catalog. Column order is shared by all thirteen locales. */
(function (root) {
  'use strict';
  var keys = [
    'language',
    'checking',
    'review',
    'reviewBody',
    'install',
    'migrationAvailable',
    'cancel',
    'confirm',
    'installConfirm',
    'installed',
    'installedBody',
    'activate',
    'activateConfirm',
    'remove',
    'removeConfirm',
    'restore',
    'restoreConfirm',
    'progress',
    'progressBody',
    'refresh',
    'recovery',
    'recoveryBody',
    'unsupported',
    'unsupportedBody',
    'prerequisites',
    'runtimeBody',
    'prepare',
    'runtimeConfirm',
    'done',
    'failed',
    'retained',
    'navigation',
    'details',
    'back',
    'components',
    'request',
    'close',
    'lost',
    'unknown',
    'activationDone',
    'restoreDone',
    'noRootHandoff',
    'installAndActivate',
    'externalRootSetup',
    'editionUnconfirmed',
    'activationPending',
    'activationUnverified',
    'activationCancelled',
    'prepareInstallConfirm',
    'legacyNodeSetup'
  ];
  var rows = {
    cs: [
      'Jazyk',
      'Kontrola tohoto televizoru…',
      'Zkontrolovat instalaci',
      'Po instalaci otevře tlačítko Home aplikaci Root Home. Pokud je aktivní nouzové vypnutí, zůstane Root Home vypnutý.',
      'Instalovat',
      'Instalátor přenese dostupná nastavení CYTV Home do Root Home.',
      'Zrušit',
      'Pokračovat',
      'Nainstalovat ověřené součásti a aktivovat Root Home? Nouzové vypnutí zůstane v platnosti.',
      'Nainstalované součásti',
      'Aktuální součásti a uložená nastavení byly ověřeny. Aktualizace produktu nadále spravuje System Updater.',
      'Aktivovat Root Home',
      'Aktivovat Home pomocí stávajícího zabezpečeného postupu? Nouzové ovládání zůstane dostupné.',
      'Úplně odebrat produkt',
      'Nejprve obnovit LG Home a poté odebrat Root Home, oba aktualizační programy, služby a položky automatického spouštění? CYTV Installer zůstane nainstalován.',
      'Obnovit LG Home',
      'Obnovit LG Home pomocí stávajícího postupu obnovy? Uložené záznamy operací zůstanou zachovány.',
      'Operace probíhá',
      'Instalace pokračuje i po zavření této aplikace. Znovu ji otevřete a zkontrolujte stav. Nezahajujte další instalaci.',
      'Zkontrolovat stav',
      'Je nutná obnova',
      'Nedokončená nebo změněná instalace vyžaduje obnovu. Zkontrolujte stav nebo obnovte LG Home. Pro další diagnostiku použijte cytv.',
      'Instalace není dostupná',
      'Tento televizor vyžaduje spuštění s oprávněním root přes Homebrew Channel, Node 8 nebo novější, podporované ARM ABI a dostatek volného místa. Zkontrolujte Homebrew a aplikaci znovu otevřete.',
      'Připravit prostředí',
      'Před kontrolou produktu je nutné ověřené soukromé běhové prostředí Pythonu. Příprava vyžaduje alespoň 320 MiB volného místa.',
      'Připravit prostředí Pythonu',
      'Připravit ověřené offline běhové prostředí Pythonu a poté zkontrolovat nainstalovaný produkt?',
      'Operace dokončena',
      'Požadavek se nepodařilo dokončit. Před další akcí zkontrolujte stav.',
      'Odebrání tohoto instalátoru přes LG nebo Homebrew ponechá samostatně nainstalovaný produkt. K jeho odebrání použijte zde volbu úplného odebrání produktu.',
      'Směrová tlačítka: pohyb · OK: výběr · Zpět: zrušení nebo zavření',
      'Technické podrobnosti',
      'Zpět',
      'Root Home + Root Updater + System Updater',
      'Požadavek',
      'Zavřít instalátor',
      'Odpověď se ztratila. Uložený požadavek může stále probíhat. Zkontrolujte stav a neopakujte instalaci.',
      'Uložený požadavek nelze ověřit. Uchovejte jeho ID pro diagnostiku pomocí cytv.',
      'Aktivace Home byla ověřena.',
      'Obnova LG Home byla dokončena.',
      'Standardní nastavení Root není s tímto televizorem kompatibilní. Tento instalátor v televizoru nemůže dokončit nastavení No-root. Použijte instalátor Clean Your TV na počítači nebo zařízení se systémem Android.',
      'Nainstalovat a aktivovat',
      'Na tomto televizoru lze nastavit Root pomocí instalátoru pro počítač. Pokračujte na počítači.',
      'Instalátor nedokázal ověřit, která rozhraní domovské obrazovky televizor podporuje. Před výběrem edice znovu zkontrolujte stav.',
      'Balíčky jsou nainstalované. Čeká se na aktivaci Root Home.',
      'Balíčky jsou nainstalované. Aktivaci Root Home se nepodařilo potvrdit. Zkontrolujte stav nebo obnovte LG Home.',
      'Balíčky jsou nainstalované. Automatická aktivace Root Home byla zrušena.',
      'Připravit přibalené prostředí Pythonu, a pokud televizor projde kontrolou, nainstalovat součásti a aktivovat Root Home? Pokud je zapnuté nouzové vypnutí, zůstane Root Home vypnutý.',
      'Tento instalátor v televizoru vyžaduje Node.js 8 nebo novější. Pomocí instalátoru na počítači nebo zařízení se systémem Android ověřte, které edice jsou pro tento televizor dostupné.'
    ],
    'zh-Hans': [
      '语言',
      '正在检查此电视…',
      '检查安装内容',
      '安装完成后，按主页键会打开 Root Home。如果已触发紧急停用，Root Home 将保持停用。',
      '安装',
      '安装程序会将可用的 CYTV Home 个性化设置迁移到 Root Home。',
      '取消',
      '继续',
      '安装已验证的组件并启用 Root Home？紧急停用状态将保留。',
      '已安装的组件',
      '已验证当前组件及保存的偏好设置。产品更新仍由 System Updater 管理。',
      '启用 Root Home',
      '通过现有的保护流程启用 Home？紧急控制功能将继续可用。',
      '完整移除产品',
      '先恢复 LG Home，再移除 Root Home、两个更新程序、服务及启动项？CYTV Installer 将保留。',
      '恢复 LG Home',
      '使用现有恢复流程恢复 LG Home？已保存的操作记录将被保留。',
      '操作进行中',
      '关闭应用后设置仍会继续。请重新打开以检查状态。请勿再次提交安装。',
      '检查状态',
      '需要恢复',
      '安装未完成或已发生变化，需要恢复。请检查状态或恢复 LG Home。可使用 cytv 进一步诊断。',
      '无法设置',
      '此电视需要通过 Homebrew Channel 以 root 权限运行、Node 8 或更高版本、受支持的 ARM ABI 及足够的可用存储空间。请检查 Homebrew 后重新打开。',
      '准备运行环境',
      '检查产品前需要经过验证的专用 Python 运行环境。准备过程至少需要 320 MiB 可用空间。',
      '准备 Python 环境',
      '准备已验证的离线 Python 运行环境，然后检查已安装的产品？',
      '操作完成',
      '无法完成请求。请先检查状态，再执行其他操作。',
      '通过 LG 或 Homebrew 移除此安装程序，不会移除单独安装的产品。请在此处使用完整移除产品功能。',
      '方向键：移动 · OK：选择 · 返回：取消或关闭',
      '技术详情',
      '返回',
      'Root Home + Root Updater + System Updater',
      '请求',
      '关闭安装程序',
      '响应丢失。已保存的请求可能仍在运行；请检查状态，不要重复设置。',
      '无法验证已保存的请求。请保留其 ID，以便使用 cytv 诊断。',
      '已验证 Home 启用成功。',
      'LG Home 恢复完成。',
      '这台电视不支持标准 Root 设置。此电视安装程序无法完成 No-root 设置。请使用电脑或 Android 设备上的 Clean Your TV 安装程序。',
      '安装并启用',
      '这台电视支持使用电脑版安装程序设置 Root。请在电脑上继续。',
      '安装程序无法确认这台电视支持哪些主页接口。请再次检查状态，然后再选择版本。',
      '软件包已安装，正在等待 Root Home 启用。',
      '软件包已安装，但无法确认 Root Home 是否已启用。请检查状态或恢复 LG Home。',
      '软件包已安装。Root Home 自动启用操作已取消。',
      '要准备随附的 Python 运行环境，并在电视通过检查后安装这些组件并启用 Root Home 吗？如果已触发紧急停用，Root Home 将保持停用。',
      '此电视安装程序需要 Node.js 8 或更高版本。请使用电脑或 Android 设备上的安装程序检查这台电视可用的版本。'
    ],
    'zh-Hant': [
      '語言',
      '正在檢查此電視…',
      '檢查安裝內容',
      '安裝完成後，按首頁鍵會開啟 Root Home。如果已觸發緊急停用，Root Home 將保持停用。',
      '安裝',
      '安裝程式會將可用的 CYTV Home 個人化設定移轉到 Root Home。',
      '取消',
      '繼續',
      '要安裝已驗證的元件並啟用 Root Home 嗎？緊急停用狀態將保留。',
      '已安裝的元件',
      '已驗證目前元件及儲存的偏好設定。產品更新仍由 System Updater 管理。',
      '啟用 Root Home',
      '透過現有的保護流程啟用 Home？緊急控制功能將繼續可用。',
      '完整移除產品',
      '先還原 LG Home，再移除 Root Home、兩個更新程式、服務及啟動項目？CYTV Installer 將保留。',
      '還原 LG Home',
      '使用現有還原流程還原 LG Home？已儲存的操作記錄將被保留。',
      '操作進行中',
      '關閉應用程式後設定仍會繼續。請重新開啟以檢查狀態。請勿再次提交安裝。',
      '檢查狀態',
      '需要還原',
      '安裝未完成或已發生變更，需要還原。請檢查狀態或還原 LG Home。可使用 cytv 進一步診斷。',
      '無法設定',
      '此電視需要透過 Homebrew Channel 以 root 權限執行、Node 8 或更新版本、支援的 ARM ABI 及足夠的可用儲存空間。請檢查 Homebrew 後重新開啟。',
      '準備執行環境',
      '檢查產品前需要經過驗證的專用 Python 執行環境。準備過程至少需要 320 MiB 可用空間。',
      '準備 Python 環境',
      '準備已驗證的離線 Python 執行環境，然後檢查已安裝的產品？',
      '操作完成',
      '無法完成要求。請先檢查狀態，再執行其他操作。',
      '透過 LG 或 Homebrew 移除此安裝程式，不會移除獨立安裝的產品。請在此處使用完整移除產品功能。',
      '方向鍵：移動 · OK：選擇 · 返回：取消或關閉',
      '技術詳細資訊',
      '返回',
      'Root Home + Root Updater + System Updater',
      '要求',
      '關閉安裝程式',
      '回應遺失。已儲存的要求可能仍在執行；請檢查狀態，不要重複設定。',
      '無法驗證已儲存的要求。請保留其 ID，以便使用 cytv 診斷。',
      '已驗證 Home 啟用成功。',
      'LG Home 還原完成。',
      '這台電視不支援標準 Root 設定。此電視安裝程式無法完成 No-root 設定。請使用電腦或 Android 裝置上的 Clean Your TV 安裝程式。',
      '安裝並啟用',
      '這台電視支援使用電腦版安裝程式設定 Root。請在電腦上繼續。',
      '安裝程式無法確認這台電視支援哪些首頁介面。請再次檢查狀態，然後再選擇版本。',
      '套件已安裝，正在等待 Root Home 啟用。',
      '套件已安裝，但無法確認 Root Home 是否已啟用。請檢查狀態或還原 LG Home。',
      '套件已安裝。Root Home 自動啟用作業已取消。',
      '要準備隨附的 Python 執行環境，並在電視通過檢查後安裝這些元件並啟用 Root Home 嗎？如果已觸發緊急停用，Root Home 將保持停用。',
      '此電視安裝程式需要 Node.js 8 或更新版本。請使用電腦或 Android 裝置上的安裝程式檢查這台電視可用的版本。'
    ],

    en: [
      'Language',
      'Checking this TV…',
      'Review installation',
      'After setup, the Home button opens Root Home. An active emergency stop keeps Root Home disabled.',
      'Install',
      'The installer will transfer your available CYTV Home preferences to Root Home.',
      'Cancel',
      'Continue',
      'Install the verified components and activate Root Home? Emergency-off stays in effect.',
      'Installed components',
      'The current components and saved preferences have been verified. Product updates remain with System Updater.',
      'Activate Root Home',
      'Activate Home through the existing guarded flow? Emergency controls remain available.',
      'Remove complete product',
      'Remove Root Home, both updaters, services and startup hooks? Restore LG Home first. CYTV Installer stays installed.',
      'Restore LG Home',
      'Restore LG Home using the existing recovery flow? Retained operation evidence is preserved.',
      'Operation in progress',
      'Setup continues if you close this app. Reopen to check status. Do not submit another installation.',
      'Check status',
      'Recovery required',
      'An unfinished or changed installation needs recovery. Check status or restore LG Home. Use cytv for further diagnosis.',
      'Setup unavailable',
      'This TV needs root execution through Homebrew Channel, Node 8+, a supported ARM ABI and sufficient free storage. Check Homebrew before opening again.',
      'Prepare the environment',
      'A verified private Python runtime is required before product inspection. Preparation needs at least 320 MiB free.',
      'Prepare Python environment',
      'Prepare the verified offline Python runtime, then inspect the installed product?',
      'Operation complete',
      'The request could not be completed. Check status before taking another action.',
      'Removing this installer through LG or Homebrew leaves the separately installed product. Use complete-product removal here.',
      'D-pad: move · OK: choose · Back: cancel or close',
      'Technical details',
      'Back',
      'Root Home + Root Updater + System Updater',
      'Request',
      'Close installer',
      'The reply was lost. The saved request may still be running; check status without repeating setup.',
      'The saved request cannot be verified. Keep its ID for cytv diagnosis.',
      'Home activation was verified.',
      'LG Home recovery completed.',
      'Standard Root setup is incompatible with this TV. This TV installer cannot finish No-root setup. Use the Clean Your TV installer on a computer or Android device.',
      'Install and activate',
      'This TV supports Root setup through the computer installer. Continue on a computer.',
      'The installer could not verify which Home interfaces this TV supports. Check the status again before choosing an edition.',
      'Packages installed. Waiting for Root Home activation.',
      'Packages installed. Root Home activation could not be confirmed. Check status or restore LG Home.',
      'Packages installed. Automatic activation of Root Home was cancelled.',
      'Prepare the bundled Python runtime and, if this TV passes the checks, install the components and activate Root Home? An active emergency stop keeps Root Home disabled.',
      'This TV installer requires Node.js 8 or later. Use the computer or Android installer to check which editions are available for this TV.'
    ],
    de: [
      'Sprache',
      'Fernseher wird überprüft…',
      'Installation überprüfen',
      'Nach der Installation öffnet die Home-Taste Root Home. Ist der Not-Aus aktiv, bleibt Root Home ausgeschaltet.',
      'Installieren',
      'Der Installer übernimmt die verfügbaren Einstellungen von CYTV Home in Root Home.',
      'Abbrechen',
      'Fortfahren',
      'Die geprüften Komponenten installieren und Root Home aktivieren? Ein aktiver Not-Aus bleibt wirksam.',
      'Installierte Komponenten',
      'Die aktuellen Komponenten und gespeicherten Einstellungen wurden überprüft. Produktaktualisierungen bleiben beim System Updater.',
      'Root Home aktivieren',
      'Home über den vorhandenen geschützten Ablauf aktivieren? Die Notfallsteuerung bleibt verfügbar.',
      'Vollständiges Produkt entfernen',
      'Root Home, beide Updater, Dienste und Starteinträge entfernen und zuerst LG Home wiederherstellen? CYTV Installer bleibt installiert.',
      'LG Home wiederherstellen',
      'LG Home über die vorhandene Wiederherstellung zurücksetzen? Gespeicherte Vorgangsnachweise bleiben erhalten.',
      'Vorgang läuft',
      'Die Einrichtung läuft nach dem Schließen weiter. Erneut öffnen, um den Status zu prüfen. Keine weitere Installation starten.',
      'Status überprüfen',
      'Wiederherstellung erforderlich',
      'Eine unvollständige oder veränderte Installation erfordert Wiederherstellung. Status überprüfen oder LG Home wiederherstellen. Weitere Diagnose mit cytv.',
      'Einrichtung nicht verfügbar',
      'Erforderlich sind Root-Ausführung über Homebrew Channel, Node 8+, eine unterstützte ARM-ABI und ausreichend freier Speicher. Homebrew überprüfen und erneut öffnen.',
      'Umgebung vorbereiten',
      'Vor der Produktprüfung ist eine überprüfte private Python-Laufzeit erforderlich. Dafür sind mindestens 320 MiB freier Speicher nötig.',
      'Python-Umgebung vorbereiten',
      'Die überprüfte Offline-Python-Laufzeit vorbereiten und anschließend das installierte Produkt überprüfen?',
      'Vorgang abgeschlossen',
      'Die Anfrage konnte nicht abgeschlossen werden. Vor einer weiteren Aktion den Status überprüfen.',
      'Das Entfernen dieses Installers über LG oder Homebrew lässt das separat installierte Produkt bestehen. Hier die vollständige Produktentfernung verwenden.',
      'Steuerkreuz: bewegen · OK: auswählen · Zurück: abbrechen oder schließen',
      'Technische Details',
      'Zurück',
      'Root Home + Root Updater + System Updater',
      'Anfrage',
      'Installer schließen',
      'Die Antwort ging verloren. Die gespeicherte Anfrage läuft möglicherweise weiter. Status prüfen, ohne die Einrichtung zu wiederholen.',
      'Die gespeicherte Anfrage kann nicht überprüft werden. Ihre Kennung für die Diagnose mit cytv aufbewahren.',
      'Die Home-Aktivierung wurde überprüft.',
      'LG Home wurde wiederhergestellt.',
      'Die normale Root-Einrichtung ist mit diesem Fernseher nicht kompatibel. Dieser TV-Installer kann die No-root-Einrichtung nicht abschließen. Verwende den Clean Your TV-Installer auf einem Computer oder Android-Gerät.',
      'Installieren und aktivieren',
      'Auf diesem Fernseher lässt sich Root mit dem Computer-Installer einrichten. Setze die Einrichtung am Computer fort.',
      'Der Installer konnte die unterstützten Home-Schnittstellen des Fernsehers nicht ermitteln. Prüfe den Status erneut, bevor du eine Edition wählst.',
      'Pakete installiert. Die Aktivierung von Root Home steht noch aus.',
      'Pakete installiert. Die Aktivierung von Root Home konnte nicht bestätigt werden. Prüfe den Status oder stelle LG Home wieder her.',
      'Pakete installiert. Die automatische Aktivierung von Root Home wurde abgebrochen.',
      'Die mitgelieferte Python-Laufzeit vorbereiten und nach erfolgreicher Prüfung die Komponenten installieren und Root Home aktivieren? Bei aktivem Not-Aus bleibt Root Home ausgeschaltet.',
      'Dieser TV-Installer benötigt Node.js 8 oder neuer. Prüfe mit dem Installer auf einem Computer oder Android-Gerät, welche Editionen für diesen Fernseher verfügbar sind.'
    ],
    es: [
      'Idioma',
      'Comprobando este televisor…',
      'Revisar instalación',
      'Después de la instalación, el botón de inicio abrirá Root Home. Si la parada de emergencia está activada, Root Home seguirá desactivado.',
      'Instalar',
      'El instalador transferirá tus preferencias disponibles de CYTV Home a Root Home.',
      'Cancelar',
      'Continuar',
      '¿Instalar los componentes verificados y activar Root Home? Se respetará la parada de emergencia.',
      'Componentes instalados',
      'Se han verificado los componentes actuales y las preferencias. System Updater gestiona las actualizaciones del producto.',
      'Activar Root Home',
      '¿Activar Home con el procedimiento protegido? Los controles de emergencia siguen disponibles.',
      'Eliminar el producto completo',
      '¿Eliminar Root Home, ambos actualizadores, servicios e inicios y restaurar LG Home primero? CYTV Installer permanece instalado.',
      'Restaurar LG Home',
      '¿Restaurar LG Home con la recuperación existente? Se conservan los registros de operaciones.',
      'Operación en curso',
      'La configuración continúa al cerrar esta aplicación. Ábrela para consultar el estado. No repitas la instalación.',
      'Consultar estado',
      'Recuperación necesaria',
      'Una instalación incompleta o modificada necesita recuperación. Consulta el estado o restaura LG Home. Usa cytv para diagnosticar.',
      'Configuración no disponible',
      'Se requiere ejecución root mediante Homebrew Channel, Node 8+, ABI ARM compatible y espacio libre suficiente. Comprueba Homebrew y vuelve a abrir.',
      'Preparar el entorno',
      'Se necesita Python privado verificado antes de inspeccionar el producto. Requiere al menos 320 MiB libres.',
      'Preparar entorno Python',
      '¿Preparar Python verificado sin conexión e inspeccionar el producto instalado?',
      'Operación completada',
      'No se pudo completar la solicitud. Consulta el estado antes de otra acción.',
      'Eliminar este instalador desde LG o Homebrew conserva el producto instalado por separado. Usa aquí la eliminación completa.',
      'Cruceta: mover · OK: elegir · Atrás: cancelar o cerrar',
      'Detalles técnicos',
      'Atrás',
      'Root Home + Root Updater + System Updater',
      'Solicitud',
      'Cerrar instalador',
      'Se perdió la respuesta. La solicitud guardada puede seguir activa. Consulta el estado sin repetir la instalación.',
      'No se puede verificar la solicitud guardada. Conserva su identificador para el diagnóstico con cytv.',
      'Se verificó la activación de Home.',
      'Se completó la recuperación de LG Home.',
      'La configuración estándar de Root no es compatible con este televisor. Este instalador de TV no puede completar la configuración de No-root. Usa el instalador de Clean Your TV en un ordenador o dispositivo Android.',
      'Instalar y activar',
      'Este televisor admite la configuración de Root con el instalador para ordenador. Continúa en un ordenador.',
      'El instalador no ha podido comprobar qué interfaces de inicio admite este televisor. Vuelve a comprobar el estado antes de elegir una edición.',
      'Paquetes instalados. Esperando la activación de Root Home.',
      'Paquetes instalados. No se pudo confirmar la activación de Root Home. Comprueba el estado o restaura LG Home.',
      'Paquetes instalados. Se canceló la activación automática de Root Home.',
      '¿Preparar el entorno Python incluido y, si el televisor supera las comprobaciones, instalar los componentes y activar Root Home? Si la parada de emergencia está activada, Root Home seguirá desactivado.',
      'Este instalador de TV necesita Node.js 8 o posterior. Usa el instalador en un ordenador o dispositivo Android para comprobar qué ediciones están disponibles para este televisor.'
    ],
    'pt-BR': [
      'Idioma',
      'Verificando esta TV…',
      'Revisar instalação',
      'Após a instalação, o botão Home abrirá o Root Home. Se a parada de emergência estiver ativa, o Root Home continuará desativado.',
      'Instalar',
      'O instalador transferirá as preferências disponíveis do CYTV Home para o Root Home.',
      'Cancelar',
      'Continuar',
      'Instalar os componentes verificados e ativar o Root Home? A parada de emergência será respeitada.',
      'Componentes instalados',
      'Os componentes atuais e as preferências foram verificados. As atualizações ficam com o System Updater.',
      'Ativar Root Home',
      'Ativar Home pelo procedimento protegido? Os controles de emergência continuam disponíveis.',
      'Remover produto completo',
      'Remover Root Home, os dois atualizadores, serviços e inicialização, restaurando LG Home primeiro? CYTV Installer permanece instalado.',
      'Restaurar LG Home',
      'Restaurar LG Home pela recuperação existente? Os registros das operações serão preservados.',
      'Operação em andamento',
      'A configuração continua ao fechar este aplicativo. Abra novamente para consultar o estado. Não repita a instalação.',
      'Consultar estado',
      'Recuperação necessária',
      'Uma instalação incompleta ou alterada precisa de recuperação. Consulte o estado ou restaure LG Home. Use cytv para diagnóstico.',
      'Configuração indisponível',
      'É necessário root pelo Homebrew Channel, Node 8+, ABI ARM compatível e espaço livre suficiente. Verifique o Homebrew e abra novamente.',
      'Preparar ambiente',
      'Python privado verificado é necessário antes da inspeção. A preparação exige pelo menos 320 MiB livres.',
      'Preparar ambiente Python',
      'Preparar Python verificado offline e inspecionar o produto instalado?',
      'Operação concluída',
      'Não foi possível concluir a solicitação. Consulte o estado antes de outra ação.',
      'Remover este instalador pelo LG ou Homebrew mantém o produto instalado separadamente. Use a remoção completa aqui.',
      'Direcional: mover · OK: escolher · Voltar: cancelar ou fechar',
      'Detalhes técnicos',
      'Voltar',
      'Root Home + Root Updater + System Updater',
      'Solicitação',
      'Fechar instalador',
      'A resposta foi perdida. A solicitação salva pode continuar ativa. Consulte o estado sem repetir a instalação.',
      'Não foi possível verificar a solicitação salva. Guarde seu identificador para o diagnóstico com cytv.',
      'A ativação do Home foi verificada.',
      'A recuperação do LG Home foi concluída.',
      'A configuração padrão do Root é incompatível com esta TV. Este instalador de TV não consegue concluir a configuração do No-root. Use o instalador do Clean Your TV em um computador ou dispositivo Android.',
      'Instalar e ativar',
      'Esta TV permite configurar o Root com o instalador para computador. Continue no computador.',
      'O instalador não conseguiu verificar quais interfaces da tela inicial a TV oferece. Verifique o status novamente antes de escolher uma edição.',
      'Pacotes instalados. Aguardando a ativação do Root Home.',
      'Pacotes instalados. Não foi possível confirmar a ativação do Root Home. Verifique o status ou restaure o LG Home.',
      'Pacotes instalados. A ativação automática do Root Home foi cancelada.',
      'Preparar o ambiente Python incluído e, se a TV passar nas verificações, instalar os componentes e ativar o Root Home? Se a parada de emergência estiver ativa, o Root Home continuará desativado.',
      'Este instalador de TV requer Node.js 8 ou posterior. Use o instalador em um computador ou dispositivo Android para verificar quais edições estão disponíveis para esta TV.'
    ],
    fr: [
      'Langue',
      'Vérification du téléviseur…',
      'Vérifier l’installation',
      'Après l’installation, la touche Accueil ouvrira Root Home. Si l’arrêt d’urgence est enclenché, Root Home restera désactivé.',
      'Installer',
      'L’installateur transférera les préférences disponibles de CYTV Home vers Root Home.',
      'Annuler',
      'Continuer',
      'Installer les composants vérifiés et activer Root Home ? L’arrêt d’urgence reste prioritaire.',
      'Composants installés',
      'Les composants actuels et les préférences ont été vérifiés. System Updater gère les mises à jour du produit.',
      'Activer Root Home',
      'Activer Home avec la procédure protégée ? Les commandes d’urgence restent disponibles.',
      'Supprimer le produit complet',
      'Supprimer Root Home, les deux outils de mise à jour, les services et le démarrage en restaurant LG Home d’abord ? CYTV Installer reste installé.',
      'Restaurer LG Home',
      'Restaurer LG Home avec la récupération existante ? Les preuves des opérations sont conservées.',
      'Opération en cours',
      'La configuration continue après fermeture. Rouvrez pour vérifier l’état. Ne relancez pas l’installation.',
      'Vérifier l’état',
      'Récupération nécessaire',
      'Une installation incomplète ou modifiée nécessite une récupération. Vérifiez l’état ou restaurez LG Home. Utilisez cytv pour le diagnostic.',
      'Configuration indisponible',
      'Il faut une exécution root via Homebrew Channel, Node 8+, une ABI ARM compatible et assez d’espace libre. Vérifiez Homebrew puis rouvrez.',
      'Préparer l’environnement',
      'Un Python privé vérifié est nécessaire avant l’inspection du produit. Au moins 320 MiB libres sont requis.',
      'Préparer Python',
      'Préparer Python hors ligne vérifié puis inspecter le produit installé ?',
      'Opération terminée',
      'La demande n’a pas pu aboutir. Vérifiez l’état avant toute autre action.',
      'Supprimer cet installateur via LG ou Homebrew conserve le produit installé séparément. Utilisez ici la suppression complète.',
      'Flèches : déplacer · OK : choisir · Retour : annuler ou fermer',
      'Détails techniques',
      'Retour',
      'Root Home + Root Updater + System Updater',
      'Demande',
      'Fermer l’installateur',
      'La réponse a été perdue. La demande enregistrée peut continuer. Vérifiez l’état sans répéter l’installation.',
      'La demande enregistrée ne peut pas être vérifiée. Conservez son identifiant pour le diagnostic cytv.',
      'L’activation de Home a été vérifiée.',
      'La récupération de LG Home est terminée.',
      'La configuration Root standard est incompatible avec ce téléviseur. Cet installateur TV ne peut pas terminer la configuration de No-root. Utilisez l’installateur Clean Your TV sur un ordinateur ou un appareil Android.',
      'Installer et activer',
      'Ce téléviseur prend en charge la configuration de Root avec l’installateur pour ordinateur. Poursuivez sur un ordinateur.',
      'L’installateur n’a pas pu vérifier quelles interfaces d’accueil ce téléviseur prend en charge. Vérifiez à nouveau l’état avant de choisir une édition.',
      'Paquets installés. En attente de l’activation de Root Home.',
      'Paquets installés. L’activation de Root Home n’a pas pu être confirmée. Vérifiez l’état ou restaurez LG Home.',
      'Paquets installés. L’activation automatique de Root Home a été annulée.',
      'Préparer l’environnement Python fourni puis, si le téléviseur passe les vérifications, installer les composants et activer Root Home ? Si l’arrêt d’urgence est enclenché, Root Home restera désactivé.',
      'Cet installateur TV nécessite Node.js 8 ou une version ultérieure. Utilisez l’installateur sur un ordinateur ou un appareil Android pour vérifier quelles éditions sont disponibles pour ce téléviseur.'
    ],
    it: [
      'Lingua',
      'Verifica del televisore…',
      'Rivedi installazione',
      'Dopo l’installazione, il tasto Home aprirà Root Home. Se è attivo l’arresto di emergenza, Root Home resterà disattivato.',
      'Installa',
      'Il programma di installazione trasferirà in Root Home le preferenze disponibili di CYTV Home.',
      'Annulla',
      'Continua',
      'Installare i componenti verificati e attivare Root Home? L’arresto di emergenza rimane valido.',
      'Componenti installati',
      'Componenti e preferenze attuali sono stati verificati. System Updater gestisce gli aggiornamenti del prodotto.',
      'Attiva Root Home',
      'Attivare Home con la procedura protetta? I controlli di emergenza restano disponibili.',
      'Rimuovi prodotto completo',
      'Rimuovere Root Home, entrambi gli updater, servizi e avvio ripristinando prima LG Home? CYTV Installer rimane installato.',
      'Ripristina LG Home',
      'Ripristinare LG Home con il recupero esistente? Le prove delle operazioni vengono conservate.',
      'Operazione in corso',
      'La configurazione continua chiudendo questa app. Riaprila per controllare lo stato. Non ripetere l’installazione.',
      'Controlla stato',
      'Recupero necessario',
      'Un’installazione incompleta o modificata richiede recupero. Controlla lo stato o ripristina LG Home. Usa cytv per la diagnosi.',
      'Configurazione non disponibile',
      'Servono esecuzione root tramite Homebrew Channel, Node 8+, ABI ARM supportata e spazio sufficiente. Controlla Homebrew e riapri.',
      'Prepara ambiente',
      'Serve Python privato verificato prima di ispezionare il prodotto. Occorrono almeno 320 MiB liberi.',
      'Prepara ambiente Python',
      'Preparare Python verificato offline e ispezionare il prodotto installato?',
      'Operazione completata',
      'Impossibile completare la richiesta. Controlla lo stato prima di altre azioni.',
      'Rimuovere questo installer da LG o Homebrew conserva il prodotto installato separatamente. Usa qui la rimozione completa.',
      'Frecce: sposta · OK: scegli · Indietro: annulla o chiudi',
      'Dettagli tecnici',
      'Indietro',
      'Root Home + Root Updater + System Updater',
      'Richiesta',
      'Chiudi installer',
      'Risposta persa. La richiesta salvata potrebbe essere ancora in corso. Controlla lo stato senza ripetere l’installazione.',
      'Impossibile verificare la richiesta salvata. Conserva il suo ID per la diagnosi con cytv.',
      'Attivazione di Home verificata.',
      'Ripristino di LG Home completato.',
      'La configurazione Root standard non è compatibile con questo televisore. Questo programma di installazione per TV non può completare la configurazione di No-root. Usa il programma di installazione di Clean Your TV su un computer o un dispositivo Android.',
      'Installa e attiva',
      'Questo televisore supporta la configurazione di Root tramite il programma di installazione per computer. Prosegui sul computer.',
      'Il programma non è riuscito a verificare quali interfacce Home supporta il televisore. Controlla di nuovo lo stato prima di scegliere un’edizione.',
      'Pacchetti installati. In attesa dell’attivazione di Root Home.',
      'Pacchetti installati. Non è stato possibile confermare l’attivazione di Root Home. Controlla lo stato o ripristina LG Home.',
      'Pacchetti installati. L’attivazione automatica di Root Home è stata annullata.',
      'Preparare l’ambiente Python incluso e, se il televisore supera i controlli, installare i componenti e attivare Root Home? Se è attivo l’arresto di emergenza, Root Home resterà disattivato.',
      'Questo programma di installazione per TV richiede Node.js 8 o successivo. Usa il programma su un computer o un dispositivo Android per verificare quali edizioni sono disponibili per questo televisore.'
    ],
    ko: [
      '언어',
      'TV 확인 중…',
      '설치 검토',
      '설치가 끝나면 홈 버튼으로 Root Home이 열립니다. 비상 중지가 켜져 있으면 Root Home은 비활성 상태로 유지됩니다.',
      '설치',
      '설치 프로그램이 이전할 수 있는 CYTV Home 설정을 Root Home으로 가져옵니다.',
      '취소',
      '계속',
      '검증된 구성 요소를 설치하고 Root Home을 활성화할까요? 긴급 중지 상태는 유지됩니다.',
      '설치된 구성 요소',
      '현재 구성 요소와 저장된 설정이 검증되었습니다. 제품 업데이트는 System Updater가 관리합니다.',
      'Root Home 활성화',
      '기존 보호 절차를 통해 Home을 활성화할까요? 비상 제어 기능은 계속 사용할 수 있습니다.',
      '제품 전체 제거',
      '먼저 LG Home을 복원하고 Root Home, 두 업데이터, 서비스 및 시작 항목을 제거할까요? CYTV Installer는 유지됩니다.',
      'LG Home 복원',
      '기존 복구 절차로 LG Home을 복원할까요? 작업 기록은 보존됩니다.',
      '작업 진행 중',
      '이 앱을 닫아도 설정은 계속됩니다. 다시 열어 상태를 확인하세요. 설치를 다시 시작하지 마세요.',
      '상태 확인',
      '복구 필요',
      '완료되지 않았거나 변경된 설치를 복구해야 합니다. 상태를 확인하거나 LG Home을 복원하세요. 추가 진단에는 cytv를 사용하세요.',
      '설정 불가',
      'Homebrew Channel을 통한 루트 실행, Node 8 이상, 지원되는 ARM ABI와 충분한 저장 공간이 필요합니다. Homebrew를 확인한 후 다시 여세요.',
      '환경 준비',
      '제품 검사 전에 검증된 전용 Python이 필요합니다. 준비하려면 최소 320 MiB의 여유 공간이 있어야 합니다.',
      'Python 환경 준비',
      '검증된 오프라인 Python을 준비한 다음 설치된 제품을 검사할까요?',
      '작업 완료',
      '요청을 완료하지 못했습니다. 다른 작업 전에 상태를 확인하세요.',
      'LG 또는 Homebrew에서 설치 프로그램을 제거해도 별도로 설치된 제품은 유지됩니다. 여기에서 제품 전체 제거를 사용하세요.',
      '방향키: 이동 · OK: 선택 · 뒤로: 취소 또는 닫기',
      '기술 정보',
      '뒤로',
      'Root Home + Root Updater + System Updater',
      '요청',
      '설치 프로그램 닫기',
      '응답이 유실되었습니다. 저장된 요청은 계속 실행 중일 수 있습니다. 설치를 반복하지 말고 상태를 확인하세요.',
      '저장된 요청을 확인할 수 없습니다. cytv 진단을 위해 요청 ID를 보관하세요.',
      'Home 활성화가 검증되었습니다.',
      'LG Home 복구가 완료되었습니다.',
      '이 TV에서는 일반 Root 설정을 사용할 수 없습니다. 이 TV 설치 프로그램으로는 No-root 설정을 완료할 수 없습니다. 컴퓨터나 Android 기기에서 Clean Your TV 설치 프로그램을 사용하세요.',
      '설치 및 활성화',
      '이 TV는 컴퓨터용 설치 프로그램을 통해 Root를 설정할 수 있습니다. 컴퓨터에서 계속하세요.',
      '이 TV가 지원하는 홈 인터페이스를 확인하지 못했습니다. 에디션을 선택하기 전에 상태를 다시 확인하세요.',
      '패키지를 설치했습니다. Root Home 활성화를 기다리고 있습니다.',
      '패키지를 설치했지만 Root Home 활성화 여부를 확인하지 못했습니다. 상태를 확인하거나 LG Home을 복원하세요.',
      '패키지를 설치했습니다. Root Home 자동 활성화는 취소되었습니다.',
      '기본 제공 Python 환경을 준비하고 TV가 검사를 통과하면 구성 요소를 설치한 뒤 Root Home을 활성화할까요? 긴급 중지 상태에서는 Root Home이 비활성 상태로 유지됩니다.',
      '이 TV 설치 프로그램에는 Node.js 8 이상이 필요합니다. 컴퓨터나 Android 기기의 설치 프로그램에서 이 TV에 사용할 수 있는 에디션을 확인하세요.'
    ],
    hi: [
      'भाषा',
      'इस टीवी की जाँच हो रही है…',
      'इंस्टॉलेशन की समीक्षा',
      'इंस्टॉल होने के बाद होम बटन से Root Home खुलेगा। अगर आपातकालीन रोक लगी है, तो Root Home बंद रहेगा।',
      'इंस्टॉल करें',
      'इंस्टॉलर CYTV Home की उपलब्ध सेटिंग Root Home में ले जाएगा।',
      'रद्द करें',
      'जारी रखें',
      'सत्यापित घटक इंस्टॉल करके Root Home सक्रिय करें? आपातकालीन रोक लगी है तो वह बनी रहेगी।',
      'इंस्टॉल किए गए घटक',
      'मौजूदा घटकों और सहेजी गई सेटिंग की पुष्टि हो गई है। उत्पाद अपडेट System Updater संभालता है।',
      'Root Home सक्रिय करें',
      'मौजूदा सुरक्षित प्रक्रिया से Home सक्रिय करें? आपातकालीन नियंत्रण उपलब्ध रहेंगे।',
      'पूरा उत्पाद हटाएँ',
      'पहले LG Home बहाल करके Root Home, दोनों अपडेटर, सेवाएँ और स्टार्टअप प्रविष्टियाँ हटाएँ? CYTV Installer इंस्टॉल रहेगा।',
      'LG Home बहाल करें',
      'मौजूदा पुनर्प्राप्ति प्रक्रिया से LG Home बहाल करें? कार्यों के प्रमाण सुरक्षित रहेंगे।',
      'कार्य जारी है',
      'इस ऐप को बंद करने पर भी सेटअप जारी रहता है। स्थिति जाँचने के लिए फिर खोलें। इंस्टॉलेशन दोबारा शुरू न करें।',
      'स्थिति जाँचें',
      'पुनर्प्राप्ति आवश्यक',
      'अधूरे या बदले हुए इंस्टॉलेशन की पुनर्प्राप्ति आवश्यक है। स्थिति जाँचें या LG Home बहाल करें। आगे की जाँच के लिए cytv उपयोग करें।',
      'सेटअप उपलब्ध नहीं',
      'Homebrew Channel से रूट निष्पादन, Node 8+, समर्थित ARM ABI और पर्याप्त खाली स्थान आवश्यक हैं। Homebrew जाँचें और फिर खोलें।',
      'परिवेश तैयार करें',
      'उत्पाद की जाँच से पहले सत्यापित निजी Python आवश्यक है। तैयारी के लिए कम से कम 320 MiB खाली स्थान चाहिए।',
      'Python परिवेश तैयार करें',
      'सत्यापित ऑफलाइन Python तैयार करके इंस्टॉल किए गए उत्पाद की जाँच करें?',
      'कार्य पूरा हुआ',
      'अनुरोध पूरा नहीं हो सका। कोई अन्य कार्रवाई करने से पहले स्थिति जाँचें।',
      'LG या Homebrew से यह इंस्टॉलर हटाने पर अलग से इंस्टॉल किया गया उत्पाद बना रहता है। यहाँ पूरा उत्पाद हटाने का विकल्प उपयोग करें।',
      'दिशा बटन: जाएँ · OK: चुनें · पीछे: रद्द करें या बंद करें',
      'तकनीकी विवरण',
      'पीछे',
      'Root Home + Root Updater + System Updater',
      'अनुरोध',
      'इंस्टॉलर बंद करें',
      'उत्तर खो गया। सहेजा गया अनुरोध अभी भी चल सकता है। सेटअप दोहराए बिना स्थिति जाँचें।',
      'सहेजे गए अनुरोध की पुष्टि नहीं हो सकती। cytv जाँच के लिए उसकी आईडी सुरक्षित रखें।',
      'Home सक्रियण की पुष्टि हुई।',
      'LG Home पुनर्प्राप्ति पूरी हुई।',
      'इस टीवी पर मानक Root सेटअप नहीं चल सकता। यह टीवी इंस्टॉलर No-root का सेटअप पूरा नहीं कर सकता। कंप्यूटर या Android डिवाइस पर Clean Your TV इंस्टॉलर का उपयोग करें।',
      'इंस्टॉल और सक्रिय करें',
      'इस टीवी पर कंप्यूटर वाले इंस्टॉलर से Root सेटअप किया जा सकता है। कंप्यूटर पर आगे बढ़ें।',
      'इंस्टॉलर यह जाँच नहीं पाया कि टीवी किन होम इंटरफ़ेस का समर्थन करता है। संस्करण चुनने से पहले स्थिति फिर से जाँचें।',
      'पैकेज इंस्टॉल हो गए हैं। Root Home के सक्रिय होने की प्रतीक्षा है।',
      'पैकेज इंस्टॉल हो गए हैं। Root Home सक्रिय होने की पुष्टि नहीं हो सकी। स्थिति जाँचें या LG Home बहाल करें।',
      'पैकेज इंस्टॉल हो गए हैं। Root Home का स्वतः सक्रियण रद्द हो गया।',
      'पैकेज में शामिल Python परिवेश तैयार करें और, अगर टीवी सभी जाँचों में सफल हो, तो घटक इंस्टॉल करके Root Home सक्रिय करें? अगर आपातकालीन रोक लगी है, तो Root Home बंद रहेगा।',
      'इस टीवी इंस्टॉलर के लिए Node.js 8 या बाद का संस्करण चाहिए। कंप्यूटर या Android डिवाइस पर इंस्टॉलर चलाकर जाँचें कि इस टीवी के लिए कौन से संस्करण उपलब्ध हैं।'
    ],
    pl: [
      'Język',
      'Sprawdzanie telewizora…',
      'Przegląd instalacji',
      'Po instalacji przycisk Home będzie otwierać Root Home. Jeśli działa blokada awaryjna, Root Home pozostanie wyłączony.',
      'Zainstaluj',
      'Instalator przeniesie dostępne ustawienia CYTV Home do Root Home.',
      'Anuluj',
      'Kontynuuj',
      'Zainstalować sprawdzone składniki i aktywować Root Home? Blokada awaryjna pozostanie w mocy.',
      'Zainstalowane składniki',
      'Bieżące składniki i zapisane ustawienia zostały sprawdzone. Aktualizacje produktu obsługuje System Updater.',
      'Aktywuj Root Home',
      'Aktywować Home przez chronioną procedurę? Sterowanie awaryjne pozostaje dostępne.',
      'Usuń cały produkt',
      'Usunąć Root Home, oba aktualizatory, usługi i autostart, przywracając najpierw LG Home? CYTV Installer pozostanie zainstalowany.',
      'Przywróć LG Home',
      'Przywrócić LG Home przez istniejącą procedurę odzyskiwania? Dowody operacji zostaną zachowane.',
      'Operacja trwa',
      'Konfiguracja trwa po zamknięciu aplikacji. Otwórz ją ponownie, aby sprawdzić stan. Nie powtarzaj instalacji.',
      'Sprawdź stan',
      'Wymagane odzyskiwanie',
      'Niedokończona lub zmieniona instalacja wymaga odzyskiwania. Sprawdź stan lub przywróć LG Home. Dalsza diagnostyka w cytv.',
      'Konfiguracja niedostępna',
      'Wymagane są root przez Homebrew Channel, Node 8+, obsługiwane ABI ARM i wystarczające miejsce. Sprawdź Homebrew i otwórz ponownie.',
      'Przygotuj środowisko',
      'Przed kontrolą produktu potrzebny jest sprawdzony prywatny Python. Przygotowanie wymaga co najmniej 320 MiB miejsca.',
      'Przygotuj środowisko Python',
      'Przygotować sprawdzony Python offline i zbadać zainstalowany produkt?',
      'Operacja zakończona',
      'Nie udało się zakończyć żądania. Sprawdź stan przed inną czynnością.',
      'Usunięcie instalatora przez LG lub Homebrew pozostawia osobno zainstalowany produkt. Tutaj użyj usuwania całego produktu.',
      'Strzałki: ruch · OK: wybór · Wstecz: anuluj lub zamknij',
      'Szczegóły techniczne',
      'Wstecz',
      'Root Home + Root Updater + System Updater',
      'Żądanie',
      'Zamknij instalator',
      'Odpowiedź zaginęła. Zapisane żądanie może nadal działać. Sprawdź stan bez powtarzania instalacji.',
      'Nie można sprawdzić zapisanego żądania. Zachowaj identyfikator do diagnostyki cytv.',
      'Aktywacja Home została zweryfikowana.',
      'Odzyskiwanie LG Home zakończone.',
      'Standardowa konfiguracja Root jest niezgodna z tym telewizorem. Ten instalator na telewizorze nie może dokończyć konfiguracji No-root. Użyj instalatora Clean Your TV na komputerze lub urządzeniu z Androidem.',
      'Zainstaluj i aktywuj',
      'Na tym telewizorze można skonfigurować Root za pomocą instalatora na komputer. Kontynuuj na komputerze.',
      'Instalator nie ustalił, jakie interfejsy ekranu głównego obsługuje ten telewizor. Przed wybraniem edycji ponownie sprawdź stan.',
      'Pakiety zostały zainstalowane. Trwa oczekiwanie na aktywację Root Home.',
      'Pakiety zostały zainstalowane. Nie udało się potwierdzić aktywacji Root Home. Sprawdź stan lub przywróć LG Home.',
      'Pakiety zostały zainstalowane. Automatyczna aktywacja Root Home została anulowana.',
      'Przygotować dołączone środowisko Python, a po pomyślnej weryfikacji telewizora zainstalować składniki i aktywować Root Home? Jeśli działa blokada awaryjna, Root Home pozostanie wyłączony.',
      'Ten instalator na telewizorze wymaga Node.js w wersji 8 lub nowszej. Użyj instalatora na komputerze lub urządzeniu z Androidem, aby sprawdzić, które edycje są dostępne dla tego telewizora.'
    ],
    ru: [
      'Язык',
      'Проверка телевизора…',
      'Проверка установки',
      'После установки кнопка Home будет открывать Root Home. Если сработало аварийное отключение, Root Home останется выключенным.',
      'Установить',
      'Установщик перенесёт доступные настройки CYTV Home в Root Home.',
      'Отмена',
      'Продолжить',
      'Установить проверенные компоненты и активировать Root Home? Аварийное отключение останется в силе.',
      'Установленные компоненты',
      'Текущие компоненты и сохранённые настройки проверены. Обновлениями продукта управляет System Updater.',
      'Активировать Root Home',
      'Активировать Home через существующую защищённую процедуру? Аварийное управление останется доступным.',
      'Удалить весь продукт',
      'Восстановить LG Home, удалить Root Home, оба обновлятора, службы и автозапуск? CYTV Installer останется установленным.',
      'Восстановить LG Home',
      'Восстановить LG Home через существующую процедуру восстановления? Записи операций сохранятся.',
      'Операция выполняется',
      'Настройка продолжится после закрытия приложения. Откройте его снова для проверки статуса. Не запускайте установку повторно.',
      'Проверить статус',
      'Требуется восстановление',
      'Незавершённая или изменённая установка требует восстановления. Проверьте статус или восстановите LG Home. Для диагностики используйте cytv.',
      'Настройка недоступна',
      'Нужны root через Homebrew Channel, Node 8+, поддерживаемый ARM ABI и достаточно свободного места. Проверьте Homebrew и откройте снова.',
      'Подготовка окружения',
      'Перед проверкой продукта нужен проверенный частный Python. Подготовка требует минимум 320 МиБ свободного места.',
      'Подготовить окружение Python',
      'Подготовить проверенный Python без сети и проверить установленный продукт?',
      'Операция завершена',
      'Не удалось завершить запрос. Перед следующим действием проверьте статус.',
      'Удаление установщика через LG или Homebrew оставляет отдельно установленный продукт. Для его удаления используйте действие здесь.',
      'Стрелки: движение · OK: выбор · Назад: отмена или выход',
      'Технические сведения',
      'Назад',
      'Root Home + Root Updater + System Updater',
      'Запрос',
      'Закрыть установщик',
      'Ответ потерян. Сохранённый запрос может ещё выполняться. Проверьте статус, не повторяя установку.',
      'Не удалось проверить сохранённый запрос. Сохраните его ID для диагностики через cytv.',
      'Активация Home проверена.',
      'LG Home восстановлен.',
      'Этот телевизор несовместим со стандартным вариантом Root. Этот установщик на телевизоре не может завершить настройку No-root. Используйте установщик Clean Your TV на компьютере или устройстве Android.',
      'Установить и активировать',
      'На этом телевизоре можно настроить Root с помощью установщика для компьютера. Продолжите установку на компьютере.',
      'Не удалось определить, какие интерфейсы домашнего экрана поддерживает телевизор. Проверьте состояние ещё раз, прежде чем выбирать редакцию.',
      'Пакеты установлены. Ожидается активация Root Home.',
      'Пакеты установлены. Не удалось подтвердить активацию Root Home. Проверьте состояние или восстановите LG Home.',
      'Пакеты установлены. Автоматическая активация Root Home отменена.',
      'Подготовить встроенную среду Python и, если телевизор пройдёт проверку, установить компоненты и активировать Root Home? При аварийном отключении Root Home останется выключенным.',
      'Для установщика на телевизоре нужен Node.js 8 или новее. Установщик на компьютере или устройстве Android проверит, какие редакции доступны для этого телевизора.'
    ]
  };
  var continuation = {
    cs: [
      'Pokračovat v původní operaci',
      'Pokračovat v původním ověřeném požadavku s uloženými volbami? Odesílání neznámých balíčků zůstane zablokováno.'
    ],
    'zh-Hans': [
      '继续原操作',
      '继续原先已验证的请求并使用已保存的选项？来源不明的软件包提交仍将被阻止。'
    ],
    'zh-Hant': [
      '繼續原操作',
      '繼續原先已驗證的要求並使用已儲存的選項？來源不明的套件提交仍將被阻止。'
    ],
    en: [
      'Continue original operation',
      'Continue the original verified request and its saved choices? Unknown package submissions stay blocked.'
    ],
    de: [
      'Ursprünglichen Vorgang fortsetzen',
      'Den ursprünglich überprüften Auftrag mit den gespeicherten Optionen fortsetzen? Unbekannte Paketübermittlungen bleiben gesperrt.'
    ],
    es: [
      'Continuar operación original',
      '¿Continuar la solicitud original verificada y sus opciones guardadas? Los envíos desconocidos siguen bloqueados.'
    ],
    'pt-BR': [
      'Continuar operação original',
      'Continuar a solicitação original verificada com as opções salvas? Envios desconhecidos continuam bloqueados.'
    ],
    fr: [
      'Continuer l’opération initiale',
      'Continuer la demande initiale vérifiée avec ses choix enregistrés ? Les soumissions inconnues restent bloquées.'
    ],
    it: [
      'Continua operazione originale',
      'Continuare la richiesta originale verificata con le scelte salvate? Gli invii sconosciuti restano bloccati.'
    ],
    ko: [
      '원래 작업 계속',
      '검증된 원래 요청과 저장된 선택으로 계속할까요? 알 수 없는 패키지 제출은 차단됩니다.'
    ],
    hi: [
      'मूल कार्य जारी रखें',
      'सहेजे गए विकल्पों के साथ मूल सत्यापित अनुरोध जारी रखें? अज्ञात पैकेज अनुरोध अवरुद्ध रहेंगे।'
    ],
    pl: [
      'Kontynuuj pierwotną operację',
      'Kontynuować sprawdzone pierwotne żądanie z zapisanymi wyborami? Nieznane zgłoszenia pozostają zablokowane.'
    ],
    ru: [
      'Продолжить исходную операцию',
      'Продолжить исходный проверенный запрос с сохранёнными параметрами? Неизвестные отправки пакетов останутся заблокированными.'
    ]
  };
  keys.push('continueOriginal', 'resumeConfirm');
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(continuation[code]);
  });
  var homebrewDenied = {
    cs: [
      'Přístup k Homebrew byl odepřen',
      'Homebrew Channel odepřel instalátoru přístup. V systému webOS 11 nebo novějším aktualizujte Homebrew Channel na verzi 0.8.0 nebo novější a znovu zkontrolujte stav. Pokud chyba přetrvává, použijte instalátor pro počítač nebo Android.'
    ],
    'en': [
      'Homebrew access denied',
      'Homebrew Channel denied access to this installer. On webOS 11 or later, update Homebrew Channel to 0.8.0 or later, then check status again. If access is still denied, use the computer or Android installer.'
    ],
    'de': [
      'Homebrew-Zugriff verweigert',
      'Homebrew Channel hat diesem Installer den Zugriff verweigert. Aktualisieren Sie unter webOS 11 oder neuer Homebrew Channel auf 0.8.0 oder neuer und prüfen Sie den Status erneut. Falls der Zugriff weiterhin verweigert wird, verwenden Sie den Computer- oder Android-Installer.'
    ],
    'es': [
      'Acceso a Homebrew denegado',
      'Homebrew Channel denegó el acceso a este instalador. En webOS 11 o posterior, actualiza Homebrew Channel a la versión 0.8.0 o posterior y vuelve a comprobar el estado. Si el acceso sigue bloqueado, usa el instalador para ordenador o Android.'
    ],
    'pt-BR': [
      'Acesso ao Homebrew negado',
      'O Homebrew Channel negou acesso a este instalador. No webOS 11 ou posterior, atualize o Homebrew Channel para a versão 0.8.0 ou posterior e verifique o estado novamente. Se o acesso continuar bloqueado, use o instalador para computador ou Android.'
    ],
    'fr': [
      'Accès Homebrew refusé',
      'Homebrew Channel a refusé l’accès à cet installateur. Sur webOS 11 ou une version ultérieure, mettez Homebrew Channel à jour vers la version 0.8.0 ou ultérieure, puis vérifiez à nouveau l’état. Si l’accès est toujours refusé, utilisez l’installateur pour ordinateur ou Android.'
    ],
    'it': [
      'Accesso a Homebrew negato',
      'Homebrew Channel ha negato l’accesso a questo programma di installazione. Su webOS 11 o versioni successive, aggiorna Homebrew Channel alla versione 0.8.0 o successiva e ricontrolla lo stato. Se l’accesso è ancora negato, usa il programma per computer o Android.'
    ],
    'ko': [
      'Homebrew 접근 거부',
      'Homebrew Channel이 이 설치 프로그램의 접근을 거부했습니다. webOS 11 이상이라면 Homebrew Channel을 0.8.0 이상으로 업데이트한 뒤 상태를 다시 확인하세요. 여전히 접근이 거부되면 컴퓨터 또는 Android 설치 프로그램을 사용하세요.'
    ],
    'hi': [
      'Homebrew पहुँच अस्वीकृत',
      'Homebrew Channel ने इस इंस्टॉलर की पहुँच रोक दी। webOS 11 या बाद के संस्करण पर Homebrew Channel को 0.8.0 या बाद के संस्करण में अपडेट करें और स्थिति फिर से जाँचें। अगर पहुँच अब भी रुकी है, तो कंप्यूटर या Android इंस्टॉलर का उपयोग करें।'
    ],
    'pl': [
      'Odmowa dostępu do Homebrew',
      'Homebrew Channel odmówił temu instalatorowi dostępu. W webOS 11 lub nowszym zaktualizuj Homebrew Channel do wersji 0.8.0 lub nowszej i ponownie sprawdź stan. Jeśli nadal nie ma dostępu, użyj instalatora na komputer lub Android.'
    ],
    'ru': [
      'Homebrew запретил доступ',
      'Homebrew Channel запретил доступ установщику. На webOS 11 или новее обновите Homebrew Channel до 0.8.0 или новее и снова проверьте состояние. Если доступ по-прежнему закрыт, воспользуйтесь установщиком для компьютера или Android.'
    ],
    'zh-Hans': [
      'Homebrew 拒绝访问',
      'Homebrew Channel 拒绝此安装程序访问。在 webOS 11 或更高版本上，请将 Homebrew Channel 更新至 0.8.0 或更高版本，再次检查状态。如果仍无法访问，请使用电脑或 Android 安装程序。'
    ],
    'zh-Hant': [
      'Homebrew 拒絕存取',
      'Homebrew Channel 拒絕此安裝程式存取。在 webOS 11 或更新版本上，請將 Homebrew Channel 更新至 0.8.0 或更新版本，再次檢查狀態。如果仍無法存取，請使用電腦或 Android 安裝程式。'
    ]
  };
  keys.push('homebrewDeniedTitle', 'homebrewDeniedBody');
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(homebrewDenied[code]);
  });
  var tileCopy = {
    'en': [
      'Continue on a computer to switch this installation to one Clean Your TV tile.',
      'Clean Your TV is ready.',
      'Return to LG Home and remove Clean Your TV and its settings?'
    ],
    'ru': [
      'Продолжите на компьютере, чтобы перейти на одну плитку Clean Your TV.',
      'Clean Your TV готов к работе.',
      'Вернуть LG Home и удалить Clean Your TV вместе с его настройками?'
    ],
    'cs': [
      'Pro přechod na jednu dlaždici Clean Your TV pokračujte na počítači.',
      'Clean Your TV je připraveno.',
      'Vrátit LG Home a odebrat Clean Your TV včetně nastavení?'
    ],
    'de': [
      'Setze die Umstellung auf eine Clean Your TV-Kachel am Computer fort.',
      'Clean Your TV ist bereit.',
      'LG Home wiederherstellen und Clean Your TV mit seinen Einstellungen entfernen?'
    ],
    'es': [
      'Continúa en un ordenador para pasar a un solo icono de Clean Your TV.',
      'Clean Your TV está listo.',
      '¿Volver a LG Home y eliminar Clean Your TV con sus ajustes?'
    ],
    'pt-BR': [
      'Continue no computador para usar apenas um ícone do Clean Your TV.',
      'O Clean Your TV está pronto.',
      'Voltar ao LG Home e remover o Clean Your TV e as configurações?'
    ],
    'fr': [
      'Continuez sur un ordinateur pour passer à une seule tuile Clean Your TV.',
      'Clean Your TV est prêt.',
      'Revenir à LG Home et supprimer Clean Your TV et ses paramètres ?'
    ],
    'it': [
      'Continua sul computer per passare a una sola icona Clean Your TV.',
      'Clean Your TV è pronto.',
      'Ripristinare LG Home e rimuovere Clean Your TV e le sue impostazioni?'
    ],
    'ko': [
      'Clean Your TV 타일을 하나로 통합하려면 컴퓨터에서 계속하세요.',
      'Clean Your TV가 준비되었습니다.',
      'LG Home으로 돌아가서 Clean Your TV와 설정을 삭제할까요?'
    ],
    'hi': [
      'Clean Your TV की एक टाइल पर जाने के लिए कंप्यूटर पर जारी रखें।',
      'Clean Your TV तैयार है।',
      'LG Home पर वापस जाएँ और Clean Your TV तथा उसकी सेटिंग हटाएँ?'
    ],
    'pl': [
      'Aby przejść na jeden kafelek Clean Your TV, kontynuuj na komputerze.',
      'Clean Your TV jest gotowy.',
      'Przywrócić LG Home i usunąć Clean Your TV wraz z ustawieniami?'
    ],
    'zh-Hans': [
      '请在电脑上继续，将现有安装切换为单个 Clean Your TV 图标。',
      'Clean Your TV 已就绪。',
      '返回 LG Home 并删除 Clean Your TV 及其设置？'
    ],
    'zh-Hant': [
      '請在電腦上繼續，將現有安裝切換為單一 Clean Your TV 圖示。',
      'Clean Your TV 已就緒。',
      '返回 LG Home 並刪除 Clean Your TV 及其設定？'
    ]
  };
  keys.push('existingSetup', 'readyHome', 'removeProductConfirm');
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(tileCopy[code]);
  });
  var removalCopy = {
    en: [
      'Keep this installer tile until removal is verified. A full TV restart may be required.',
      'Restoring LG Home and its Home button control…',
      'Removing Clean Your TV components…',
      'Removing saved Clean Your TV files and settings…',
      'Clean Your TV was removed and LG Home was restored. You can now remove this installer tile.',
      'The saved removal can continue. Choose Continue original operation.',
      'Remove installer tile',
      'Remove this installer tile from the TV?',
      'The removal request could not be saved. No removal was started.',
      'Could not confirm removal of this installer tile. Choose Check status.',
      'Continue after restarting'
    ],
    ru: [
      'Оставьте установщик Clean Your TV на телевизоре до завершения проверки. Может потребоваться полный перезапуск телевизора.',
      'Восстанавливаются LG Home и управление кнопкой Home…',
      'Удаляются компоненты Clean Your TV…',
      'Удаляются сохранённые файлы и настройки Clean Your TV…',
      'Удаление Clean Your TV и восстановление LG Home проверены. Теперь можно удалить плитку установщика.',
      'Сохранённую операцию удаления можно продолжить. Выберите «Продолжить исходную операцию».',
      'Удалить плитку установщика',
      'Удалить плитку установщика с телевизора?',
      'Не удалось сохранить запрос. Удаление не запущено.',
      'Не удалось подтвердить удаление плитки установщика. Выберите «Проверить статус».',
      'Продолжить после перезапуска'
    ],
    cs: [
      'Ponechte instalátor Clean Your TV v televizoru až do ověření odebrání. Může být nutné televizor úplně restartovat.',
      'Obnovuje se LG Home a ovládání tlačítka Home…',
      'Odebírají se součásti Clean Your TV…',
      'Odstraňují se uložené soubory a nastavení Clean Your TV…',
      'Clean Your TV byl odebrán a LG Home byl obnoven. Nyní můžete odebrat dlaždici instalátoru.',
      'V uloženém odebrání lze pokračovat. Zvolte pokračování v původní operaci.',
      'Odebrat dlaždici instalátoru',
      'Odebrat dlaždici instalátoru z televizoru?',
      'Požadavek nešlo uložit. Odebrání se nespustilo.',
      'Odebrání dlaždice instalátoru nešlo ověřit. Zkontrolujte stav.',
      'Pokračovat po restartování'
    ],
    de: [
      'Behalten Sie diese Installer-Kachel, bis die Entfernung bestätigt ist. Ein vollständiger Neustart des Fernsehers kann erforderlich sein.',
      'LG Home und die Steuerung der Home-Taste werden wiederhergestellt…',
      'Die Komponenten von Clean Your TV werden entfernt…',
      'Gespeicherte Dateien und Einstellungen von Clean Your TV werden entfernt…',
      'Clean Your TV wurde entfernt und LG Home wiederhergestellt. Sie können jetzt die Installer-Kachel entfernen.',
      'Die gespeicherte Entfernung kann fortgesetzt werden. Wählen Sie den ursprünglichen Vorgang.',
      'Installer-Kachel entfernen',
      'Die Installer-Kachel vom Fernseher entfernen?',
      'Die Anfrage konnte nicht gespeichert werden. Die Entfernung wurde nicht gestartet.',
      'Die Entfernung der Installer-Kachel konnte nicht bestätigt werden. Prüfen Sie den Status.',
      'Nach dem Neustart fortfahren'
    ],
    es: [
      'Conserva el instalador de Clean Your TV hasta verificar la eliminación. Es posible que tengas que reiniciar por completo el televisor.',
      'Restaurando LG Home y el control del botón Home…',
      'Eliminando los componentes de Clean Your TV…',
      'Eliminando los archivos y ajustes guardados de Clean Your TV…',
      'Se ha eliminado Clean Your TV y se ha restaurado LG Home. Ya puedes eliminar el icono del instalador.',
      'Puedes continuar con la eliminación guardada. Selecciona la opción para continuar con la operación original.',
      'Eliminar el icono del instalador',
      '¿Eliminar el icono del instalador del televisor?',
      'No se pudo guardar la solicitud. La eliminación no se inició.',
      'No se pudo confirmar la eliminación del icono del instalador. Comprueba el estado.',
      'Continuar tras reiniciar'
    ],
    'pt-BR': [
      'Mantenha o instalador do Clean Your TV até a remoção ser confirmada. Talvez seja necessário reiniciar completamente a TV.',
      'Restaurando o LG Home e o controle do botão Home…',
      'Removendo os componentes do Clean Your TV…',
      'Apagando arquivos e configurações salvas do Clean Your TV…',
      'O Clean Your TV foi removido e o LG Home foi restaurado. Agora você pode remover o ícone do instalador.',
      'A remoção salva pode continuar. Selecione a opção para continuar a operação original.',
      'Remover ícone do instalador',
      'Remover o ícone do instalador da TV?',
      'Não foi possível salvar a solicitação. A remoção não foi iniciada.',
      'Não foi possível confirmar a remoção do ícone do instalador. Verifique o status.',
      'Continuar após reiniciar'
    ],
    fr: [
      'Gardez le programme d’installation de Clean Your TV jusqu’à la vérification de la suppression. Un redémarrage complet du téléviseur peut être nécessaire.',
      'Restauration de LG Home et de la commande du bouton Home…',
      'Suppression des composants de Clean Your TV…',
      'Suppression des fichiers et réglages enregistrés de Clean Your TV…',
      'Clean Your TV a été supprimé et LG Home a été restauré. Vous pouvez maintenant supprimer la vignette du programme d’installation.',
      'La suppression enregistrée peut reprendre. Choisissez de reprendre l’opération d’origine.',
      'Supprimer la vignette du programme d’installation',
      'Supprimer la vignette du programme d’installation du téléviseur ?',
      'La demande n’a pas pu être enregistrée. La suppression n’a pas commencé.',
      'Impossible de confirmer la suppression de la vignette du programme d’installation. Vérifiez l’état.',
      'Continuer après le redémarrage'
    ],
    it: [
      'Mantieni il programma di installazione di Clean Your TV fino alla verifica della rimozione. Potrebbe essere necessario riavviare completamente il televisore.',
      'Ripristino di LG Home e del controllo del tasto Home…',
      'Rimozione dei componenti di Clean Your TV…',
      'Rimozione dei file e delle impostazioni salvate di Clean Your TV…',
      'Clean Your TV è stato rimosso e LG Home è stato ripristinato. Ora puoi rimuovere il riquadro del programma di installazione.',
      'Puoi continuare la rimozione salvata. Scegli di continuare l’operazione originale.',
      'Rimuovi riquadro di installazione',
      'Rimuovere il riquadro del programma di installazione dal televisore?',
      'Impossibile salvare la richiesta. La rimozione non è iniziata.',
      'Impossibile confermare la rimozione del riquadro del programma di installazione. Controlla lo stato.',
      'Continua dopo il riavvio'
    ],
    ko: [
      '제거를 확인할 때까지 Clean Your TV 설치 프로그램을 유지하세요. TV를 완전히 다시 시작해야 할 수도 있습니다.',
      'LG Home 및 홈 버튼 동작 복원 중…',
      'Clean Your TV 구성 요소 제거 중…',
      'Clean Your TV 저장 파일 및 설정 제거 중…',
      'Clean Your TV가 제거되고 LG Home이 복원되었습니다. 이제 설치 프로그램 타일을 제거할 수 있습니다.',
      '저장된 제거 작업을 계속할 수 있습니다. 기존 작업 계속을 선택하세요.',
      '설치 프로그램 타일 제거',
      'TV에서 설치 프로그램 타일을 제거할까요?',
      '요청을 저장하지 못했습니다. 제거를 시작하지 않았습니다.',
      '설치 프로그램 타일 제거를 확인할 수 없습니다. 상태를 확인하세요.',
      '다시 시작한 후 계속'
    ],
    hi: [
      'हटाने की पुष्टि होने तक Clean Your TV इंस्टॉलर रखें। टीवी को पूरी तरह रीस्टार्ट करना पड़ सकता है।',
      'LG Home और Home बटन का नियंत्रण बहाल हो रहा है…',
      'Clean Your TV के घटक हटाए जा रहे हैं…',
      'Clean Your TV की सहेजी गई फ़ाइलें और सेटिंग हटाई जा रही हैं…',
      'Clean Your TV हटा दिया गया है और LG Home बहाल है। अब आप इंस्टॉलर टाइल हटा सकते हैं।',
      'सहेजी गई हटाने की प्रक्रिया जारी रख सकते हैं। मूल कार्रवाई जारी रखने का विकल्प चुनें।',
      'इंस्टॉलर टाइल हटाएँ',
      'टीवी से इंस्टॉलर टाइल हटाएँ?',
      'अनुरोध सहेजा नहीं जा सका। हटाने की प्रक्रिया शुरू नहीं हुई।',
      'इंस्टॉलर टाइल हटाने की पुष्टि नहीं हो सकी। स्थिति जाँचें।',
      'रीस्टार्ट करने के बाद जारी रखें'
    ],
    pl: [
      'Zachowaj instalator Clean Your TV do czasu potwierdzenia usunięcia. Może być konieczne pełne ponowne uruchomienie telewizora.',
      'Przywracanie LG Home i działania przycisku Home…',
      'Usuwanie składników Clean Your TV…',
      'Usuwanie zapisanych plików i ustawień Clean Your TV…',
      'Usunięto Clean Your TV i przywrócono LG Home. Możesz teraz usunąć kafelek instalatora.',
      'Można wznowić zapisane usuwanie. Wybierz kontynuowanie pierwotnej operacji.',
      'Usuń kafelek instalatora',
      'Usunąć kafelek instalatora z telewizora?',
      'Nie udało się zapisać żądania. Usuwanie nie zostało rozpoczęte.',
      'Nie udało się potwierdzić usunięcia kafelka instalatora. Sprawdź stan.',
      'Kontynuuj po ponownym uruchomieniu'
    ],
    'zh-Hans': [
      '请保留 Clean Your TV 安装程序，直到确认移除完成。电视可能需要完全重启。',
      '正在恢复 LG Home 和 Home 键功能…',
      '正在移除 Clean Your TV 组件…',
      '正在删除 Clean Your TV 保存的文件和设置…',
      '已移除 Clean Your TV 并恢复 LG Home。现在可以移除安装程序图标。',
      '可以继续已保存的移除操作。请选择继续原操作。',
      '移除安装程序图标',
      '从电视上移除安装程序图标？',
      '无法保存请求。尚未开始移除。',
      '无法确认安装程序图标已移除。请检查状态。',
      '重启后继续'
    ],
    'zh-Hant': [
      '請保留 Clean Your TV 安裝程式，直到確認移除完成。電視可能需要完全重新啟動。',
      '正在還原 LG Home 和 Home 鍵功能…',
      '正在移除 Clean Your TV 元件…',
      '正在刪除 Clean Your TV 儲存的檔案和設定…',
      '已移除 Clean Your TV 並還原 LG Home。現在可以移除安裝程式圖示。',
      '可以繼續已儲存的移除操作。請選擇繼續原操作。',
      '移除安裝程式圖示',
      '從電視上移除安裝程式圖示？',
      '無法儲存要求。尚未開始移除。',
      '無法確認安裝程式圖示已移除。請檢查狀態。',
      '重新啟動後繼續'
    ]
  };
  keys.push(
    'cleanKeepInstaller',
    'cleanRestoring',
    'cleanPackages',
    'cleanFiles',
    'cleanVerified',
    'cleanContinue',
    'removeInstaller',
    'removeInstallerConfirm',
    'cleanRequestNotSaved',
    'cleanTileUnverified',
    'cleanContinueAfterRestart'
  );
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(removalCopy[code]);
  });
  var noRootCopy = {
    'en': [
      'Install No-root',
      'Root Home is incompatible with this TV. The installer will set up No-root Home and Home Helper.',
      'Install and activate No-root',
      'Install No-root? When webOS asks to allow remote control, choose Allow.',
      'Choose Allow in the webOS remote-control prompt.',
      'No-root Home and its components were installed and verified.',
      'Open Clean Your TV',
      'Pair with webOS',
      'Install No-root components',
      'TV pairing or inventory could not be verified.',
      'Check that the TV allows remote control, then choose Continue original operation and respond to the webOS prompt.',
      'This TV did not pass the No-root setup checks. Check the status or continue setup on a computer.'
    ],
    'ru': [
      'Установка No-root',
      'Root Home несовместим с этим телевизором. Мастер установит No-root Home и Home Helper.',
      'Установить и активировать No-root',
      'Установить No-root? Когда webOS запросит доступ к сетевому управлению, выберите «Разрешить».',
      'В запросе webOS на сетевое управление выберите «Разрешить».',
      'No-root Home и его компоненты установлены и проверены.',
      'Открыть Clean Your TV',
      'Сопряжение с webOS',
      'Установка компонентов No-root',
      'Не удалось подтвердить сопряжение или прочитать данные телевизора.',
      'Проверьте разрешение на сетевое управление, выберите «Продолжить исходную операцию» и ответьте на запрос webOS.',
      'Телевизор не прошёл проверки установки No-root. Проверьте состояние или продолжите настройку на компьютере.'
    ],
    'cs': [
      'Instalace No-root',
      'Root Home není s tímto televizorem kompatibilní. Instalátor nastaví No-root Home a Home Helper.',
      'Nainstalovat a aktivovat No-root',
      'Nainstalovat No-root? Až webOS požádá o povolení dálkového ovládání, zvolte Povolit.',
      'V žádosti webOS o dálkové ovládání zvolte Povolit.',
      'No-root Home a jeho součásti byly nainstalovány a ověřeny.',
      'Otevřít Clean Your TV',
      'Spárovat s webOS',
      'Nainstalovat součásti No-root',
      'Párování nebo data televizoru se nepodařilo ověřit.',
      'Zkontrolujte povolení dálkového ovládání, pokračujte v původní operaci a odpovězte na žádost webOS.',
      'Televizor neprošel kontrolami No-root. Zkontrolujte stav nebo pokračujte v nastavení na počítači.'
    ],
    'de': [
      'No-root installieren',
      'Root Home ist mit diesem Fernseher inkompatibel. Der Installer richtet No-root Home und Home Helper ein.',
      'No-root installieren und aktivieren',
      'No-root installieren? Wenn webOS nach der Fernsteuerung fragt, wählen Sie Zulassen.',
      'Wählen Sie in der webOS-Anfrage zur Fernsteuerung Zulassen.',
      'No-root Home und seine Komponenten wurden installiert und geprüft.',
      'Clean Your TV öffnen',
      'Mit webOS koppeln',
      'No-root-Komponenten installieren',
      'Kopplung oder TV-Daten konnten nicht geprüft werden.',
      'Überprüfen Sie die Fernsteuerung, setzen Sie den ursprünglichen Vorgang fort und antworten Sie auf die webOS-Anfrage.',
      'Der Fernseher hat die No-root-Prüfungen nicht bestanden. Prüfen Sie den Status oder setzen Sie die Einrichtung am Computer fort.'
    ],
    'es': [
      'Instalar No-root',
      'Root Home es incompatible con este televisor. El instalador configurará No-root Home y Home Helper.',
      'Instalar y activar No-root',
      '¿Instalar No-root? Cuando webOS solicite acceso al control remoto, selecciona Permitir.',
      'Selecciona Permitir en la solicitud de control remoto de webOS.',
      'Se instalaron y verificaron No-root Home y sus componentes.',
      'Abrir Clean Your TV',
      'Vincular con webOS',
      'Instalar los componentes de No-root',
      'No se pudo verificar la vinculación o los datos del televisor.',
      'Comprueba que el control remoto esté permitido, continúa la operación original y responde a la solicitud de webOS.',
      'El televisor no superó las comprobaciones de No-root. Comprueba el estado o continúa la instalación en un ordenador.'
    ],
    'fr': [
      'Installer No-root',
      'Root Home est incompatible avec ce téléviseur. Le programme configurera No-root Home et Home Helper.',
      'Installer et activer No-root',
      'Installer No-root ? Lorsque webOS demande le contrôle à distance, choisissez Autoriser.',
      'Choisissez Autoriser dans la demande de contrôle à distance webOS.',
      'No-root Home et ses composants ont été installés et vérifiés.',
      'Ouvrir Clean Your TV',
      'Associer à webOS',
      'Installer les composants No-root',
      'Impossible de vérifier l’association ou les données du téléviseur.',
      'Vérifiez que le contrôle à distance est autorisé, reprenez l’opération d’origine et répondez à la demande de webOS.',
      'Le téléviseur n’a pas passé les contrôles No-root. Vérifiez l’état ou poursuivez l’installation sur un ordinateur.'
    ],
    'it': [
      'Installa No-root',
      'Root Home è incompatibile con questo televisore. Il programma configurerà No-root Home e Home Helper.',
      'Installa e attiva No-root',
      'Installare No-root? Quando webOS richiede il controllo remoto, seleziona Consenti.',
      'Seleziona Consenti nella richiesta di controllo remoto di webOS.',
      'No-root Home e i suoi componenti sono stati installati e verificati.',
      'Apri Clean Your TV',
      'Associa con webOS',
      'Installa i componenti No-root',
      'Impossibile verificare l’associazione o i dati del televisore.',
      'Controlla che il controllo remoto sia consentito, continua l’operazione originale e rispondi alla richiesta di webOS.',
      'Il televisore non ha superato i controlli No-root. Controlla lo stato o continua la configurazione sul computer.'
    ],
    'pt-BR': [
      'Instalar No-root',
      'Root Home é incompatível com esta TV. O instalador vai configurar No-root Home e Home Helper.',
      'Instalar e ativar No-root',
      'Instalar No-root? Quando o webOS pedir acesso ao controle remoto, selecione Permitir.',
      'Selecione Permitir na solicitação de controle remoto do webOS.',
      'No-root Home e seus componentes foram instalados e verificados.',
      'Abrir Clean Your TV',
      'Parear com o webOS',
      'Instalar componentes No-root',
      'Não foi possível verificar o pareamento ou os dados da TV.',
      'Verifique se o controle remoto está autorizado, continue a operação original e responda à solicitação do webOS.',
      'A TV não passou nas verificações do No-root. Confira o status ou continue a instalação no computador.'
    ],
    'pl': [
      'Zainstaluj No-root',
      'Root Home jest niezgodny z tym telewizorem. Instalator skonfiguruje No-root Home i Home Helper.',
      'Zainstaluj i aktywuj No-root',
      'Zainstalować No-root? Gdy webOS poprosi o dostęp do zdalnego sterowania, wybierz Zezwól.',
      'Wybierz Zezwól w prośbie webOS o zdalne sterowanie.',
      'No-root Home i jego składniki zostały zainstalowane i sprawdzone.',
      'Otwórz Clean Your TV',
      'Sparuj z webOS',
      'Zainstaluj składniki No-root',
      'Nie udało się zweryfikować parowania lub danych telewizora.',
      'Sprawdź uprawnienia do zdalnego sterowania, wznów poprzednią operację i odpowiedz na prośbę webOS.',
      'Telewizor nie przeszedł kontroli No-root. Sprawdź stan lub kontynuuj instalację na komputerze.'
    ],
    'ko': [
      'No-root 설치',
      '이 TV는 Root Home과 호환되지 않습니다. 설치 프로그램이 No-root Home과 Home Helper를 설정합니다.',
      'No-root 설치 및 활성화',
      'No-root를 설치할까요? webOS가 원격 제어 권한을 요청하면 허용을 선택하세요.',
      'webOS 원격 제어 메시지에서 허용을 선택하세요.',
      'No-root Home과 구성 요소가 설치 및 확인되었습니다.',
      'Clean Your TV 열기',
      'webOS와 페어링',
      'No-root 구성 요소 설치',
      '페어링 또는 TV 데이터를 확인할 수 없습니다.',
      '원격 제어가 허용되어 있는지 확인하고 기존 작업을 계속한 다음 webOS 요청에 응답하세요.',
      'TV가 No-root 설치 검사를 통과하지 못했습니다. 상태를 확인하거나 컴퓨터에서 설정을 계속하세요.'
    ],
    'hi': [
      'No-root इंस्टॉल करें',
      'Root Home इस टीवी के साथ संगत नहीं है। इंस्टॉलर No-root Home और Home Helper सेट करेगा।',
      'No-root इंस्टॉल और सक्रिय करें',
      'No-root इंस्टॉल करें? जब webOS रिमोट कंट्रोल की अनुमति माँगे, तो अनुमति दें चुनें।',
      'webOS के रिमोट कंट्रोल अनुरोध में अनुमति दें चुनें।',
      'No-root Home और उसके घटक इंस्टॉल हो गए हैं और उनकी जाँच हो गई है।',
      'Clean Your TV खोलें',
      'webOS के साथ पेयर करें',
      'No-root के घटक इंस्टॉल करें',
      'पेयरिंग या टीवी डेटा की पुष्टि नहीं हो सकी।',
      'रिमोट कंट्रोल की अनुमति जाँचें, मूल प्रक्रिया जारी रखें और webOS अनुरोध का जवाब दें।',
      'टीवी No-root की जाँच में सफल नहीं हुआ। स्थिति जाँचें या कंप्यूटर पर सेटअप जारी रखें।'
    ],
    'zh-Hans': [
      '安装 No-root',
      '此电视与 Root Home 不兼容。安装程序将设置 No-root Home 和 Home Helper。',
      '安装并启用 No-root',
      '是否安装 No-root？webOS 请求远程控制权限时，请选择允许。',
      '在 webOS 的远程控制提示中选择允许。',
      'No-root Home 及其组件已安装并验证。',
      '打开 Clean Your TV',
      '与 webOS 配对',
      '安装 No-root 组件',
      '无法验证配对或电视数据。',
      '检查是否允许远程控制，继续原操作并回应 webOS 的提示。',
      '此电视未通过 No-root 安装检查。请检查状态或在电脑上继续设置。'
    ],
    'zh-Hant': [
      '安裝 No-root',
      '此電視與 Root Home 不相容。安裝程式將設定 No-root Home 和 Home Helper。',
      '安裝並啟用 No-root',
      '要安裝 No-root 嗎？webOS 要求遠端控制權限時，請選擇允許。',
      '在 webOS 的遠端控制提示中選擇允許。',
      'No-root Home 及其元件已安裝並驗證。',
      '開啟 Clean Your TV',
      '與 webOS 配對',
      '安裝 No-root 元件',
      '無法驗證配對或電視資料。',
      '確認已允許遠端控制，繼續原操作並回應 webOS 的提示。',
      '此電視未通過 No-root 安裝檢查。請檢查狀態或在電腦上繼續設定。'
    ]
  };
  keys = keys.concat([
    'noRootReview',
    'noRootReviewBody',
    'noRootInstall',
    'noRootConfirm',
    'noRootPairing',
    'noRootReady',
    'noRootOpen',
    'no-root-pairing',
    'no-root-install',
    'noRootPairingFailed',
    'noRootPairingNext',
    'noRootUnavailable'
  ]);
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(noRootCopy[code]);
  });
  var noRootMaintenance = {
    'cs': [
      'Aktivace Home nebyla potvrzena. Zkontrolujte stav nebo otevřete Clean Your TV ručně.',
      'Obnovit LG Home a odebrat No-root Home, Home Helper, jejich nastavení a součásti? Instalátor zůstane nainstalován.',
      'Spustit Home Helper'
    ],
    'en': [
      'Home activation has not been verified. Check status or open Clean Your TV manually.',
      'Restore LG Home and remove No-root Home, Home Helper, their settings and components? The installer will stay installed.',
      'Start Home Helper'
    ],
    'ru': [
      'Активация Home не подтверждена. Проверьте состояние или откройте Clean Your TV вручную.',
      'Восстановить LG Home и удалить No-root Home, Home Helper, их настройки и компоненты? Установщик останется на телевизоре.',
      'Запуск Home Helper'
    ],
    'de': [
      'Die Home-Aktivierung wurde nicht bestätigt. Prüfen Sie den Status oder öffnen Sie Clean Your TV manuell.',
      'LG Home wiederherstellen und No-root Home, Home Helper, deren Einstellungen und Komponenten entfernen? Der Installer bleibt installiert.',
      'Home Helper starten'
    ],
    'es': [
      'No se ha confirmado la activación de Home. Comprueba el estado o abre Clean Your TV manualmente.',
      '¿Restaurar LG Home y eliminar No-root Home, Home Helper, sus ajustes y componentes? El instalador permanecerá instalado.',
      'Iniciar Home Helper'
    ],
    'fr': [
      'L’activation de Home n’a pas été confirmée. Vérifiez l’état ou ouvrez Clean Your TV manuellement.',
      'Restaurer LG Home et supprimer No-root Home, Home Helper, leurs réglages et leurs composants ? Le programme d’installation restera installé.',
      'Démarrer Home Helper'
    ],
    'it': [
      'L’attivazione di Home non è stata confermata. Controlla lo stato o apri Clean Your TV manualmente.',
      'Ripristinare LG Home e rimuovere No-root Home, Home Helper, le relative impostazioni e i componenti? Il programma di installazione rimarrà installato.',
      'Avvia Home Helper'
    ],
    'pt-BR': [
      'A ativação do Home não foi confirmada. Confira o status ou abra Clean Your TV manualmente.',
      'Restaurar o LG Home e remover o No-root Home, o Home Helper, suas configurações e componentes? O instalador permanecerá na TV.',
      'Iniciar Home Helper'
    ],
    'pl': [
      'Nie potwierdzono aktywacji Home. Sprawdź stan lub otwórz Clean Your TV ręcznie.',
      'Przywrócić LG Home i usunąć No-root Home, Home Helper, ich ustawienia i składniki? Instalator pozostanie zainstalowany.',
      'Uruchom Home Helper'
    ],
    'ko': [
      'Home 활성화가 확인되지 않았습니다. 상태를 확인하거나 Clean Your TV를 직접 여세요.',
      'LG Home을 복원하고 No-root Home, Home Helper와 해당 설정 및 구성 요소를 제거할까요? 설치 프로그램은 남습니다.',
      'Home Helper 시작'
    ],
    'hi': [
      'Home के सक्रिय होने की पुष्टि नहीं हुई। स्थिति जाँचें या Clean Your TV स्वयं खोलें।',
      'LG Home बहाल करें और No-root Home, Home Helper, उनकी सेटिंग और घटकों को हटाएँ? इंस्टॉलर टीवी पर रहेगा।',
      'Home Helper शुरू करें'
    ],
    'zh-Hans': [
      '尚未确认 Home 已启用。请检查状态或手动打开 Clean Your TV。',
      '还原 LG Home 并移除 No-root Home、Home Helper 及其设置和组件？安装程序将保留在电视上。',
      '启动 Home Helper'
    ],
    'zh-Hant': [
      '尚未確認 Home 已啟用。請檢查狀態或手動開啟 Clean Your TV。',
      '還原 LG Home 並移除 No-root Home、Home Helper 及其設定和元件？安裝程式將保留在電視上。',
      '啟動 Home Helper'
    ]
  };
  keys.push(
    'noRootHelperUnverified',
    'noRootRemoveConfirm',
    'noRootHelperActivation'
  );
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(noRootMaintenance[code]);
  });
  // Home Chooser mode (#997).
  var homeChooserCopy = {
    en: [
      'Home Chooser will manage the Home button. After setup, select Clean Your TV Home in Home Chooser.',
      'Before installing, select LG Home in Home Chooser, then return to Setup.',
      'Install Clean Your TV for Home Chooser? Change Home stays off. Afterwards open Home Chooser and select Clean Your TV Home.',
      'Home Chooser manages the Home button. Select Clean Your TV Home in Home Chooser.',
      'Select LG Home in Home Chooser before removing Clean Your TV.',
      'Could not verify who controls the Home button. Check the status again.',
      'Open Home Chooser',
      'Another launcher is selected. Choose Clean Your TV Home in Home Chooser.',
      'Clean Your TV Home is selected in Home Chooser.',
      'Open Home Chooser manually.'
    ],
    de: [
      'Home Chooser verwaltet die Home-Taste. Wähle nach der Installation Clean Your TV Home in Home Chooser.',
      'Wähle vor der Installation LG Home in Home Chooser und kehre zum Setup zurück.',
      'Clean Your TV für Home Chooser installieren? „Home ändern“ bleibt aus. Öffnen Sie danach Home Chooser und wählen Sie Clean Your TV Home.',
      'Home Chooser verwaltet die Home-Taste. Wählen Sie Clean Your TV Home in Home Chooser.',
      'Wählen Sie vor dem Entfernen von Clean Your TV in Home Chooser LG Home aus.',
      'Die Steuerung der Home-Taste konnte nicht überprüft werden. Prüfe den Status erneut.',
      'Home Chooser öffnen',
      'Ein anderer Launcher ist ausgewählt. Wähle Clean Your TV Home in Home Chooser.',
      'Clean Your TV Home ist in Home Chooser ausgewählt.',
      'Öffne Home Chooser manuell.'
    ],
    es: [
      'Home Chooser controlará el botón Home. Tras la instalación, selecciona Clean Your TV Home en Home Chooser.',
      'Antes de instalar, elige LG Home en Home Chooser y vuelve a Setup.',
      '¿Instalar Clean Your TV para Home Chooser? «Cambiar Home» permanece desactivado. Después abre Home Chooser y selecciona Clean Your TV Home.',
      'Home Chooser gestiona el botón Home. Selecciona Clean Your TV Home en Home Chooser.',
      'Selecciona LG Home en Home Chooser antes de quitar Clean Your TV.',
      'No se pudo verificar qué aplicación controla el botón Home. Vuelve a comprobar el estado.',
      'Abrir Home Chooser',
      'Hay otro lanzador seleccionado. Elige Clean Your TV Home en Home Chooser.',
      'Clean Your TV Home está seleccionado en Home Chooser.',
      'Abre Home Chooser manualmente.'
    ],
    'pt-BR': [
      'O Home Chooser controlará o botão Home. Após a instalação, selecione Clean Your TV Home no Home Chooser.',
      'Antes de instalar, selecione LG Home no Home Chooser e volte ao Setup.',
      'Instalar o Clean Your TV para o Home Chooser? “Alterar Home” permanece desativado. Depois abra o Home Chooser e selecione o Clean Your TV Home.',
      'O Home Chooser gerencia o botão Home. Selecione o Clean Your TV Home no Home Chooser.',
      'Selecione o LG Home no Home Chooser antes de remover o Clean Your TV.',
      'Não foi possível verificar quem controla o botão Home. Verifique o status novamente.',
      'Abrir Home Chooser',
      'Outro inicializador está selecionado. Selecione Clean Your TV Home no Home Chooser.',
      'Clean Your TV Home está selecionado no Home Chooser.',
      'Abra o Home Chooser manualmente.'
    ],
    fr: [
      'Home Chooser gérera le bouton Home. Après l’installation, sélectionnez Clean Your TV Home dans Home Chooser.',
      'Avant l’installation, choisissez LG Home dans Home Chooser et revenez dans Setup.',
      'Installer Clean Your TV pour Home Chooser ? « Modifier Home » reste désactivé. Ouvrez ensuite Home Chooser et sélectionnez Clean Your TV Home.',
      'Home Chooser gère le bouton Home. Sélectionnez Clean Your TV Home dans Home Chooser.',
      'Sélectionnez LG Home dans Home Chooser avant de supprimer Clean Your TV.',
      'Impossible de vérifier quelle application gère le bouton Home. Vérifiez à nouveau l’état.',
      'Ouvrir Home Chooser',
      'Un autre lanceur est sélectionné. Choisissez Clean Your TV Home dans Home Chooser.',
      'Clean Your TV Home est sélectionné dans Home Chooser.',
      'Ouvrez Home Chooser manuellement.'
    ],
    it: [
      'Home Chooser gestirà il tasto Home. Dopo l’installazione, seleziona Clean Your TV Home in Home Chooser.',
      'Prima di installare, scegli LG Home in Home Chooser e torna a Setup.',
      'Installare Clean Your TV per Home Chooser? «Cambia Home» resta disattivato. Poi apri Home Chooser e seleziona Clean Your TV Home.',
      'Home Chooser gestisce il tasto Home. Seleziona Clean Your TV Home in Home Chooser.',
      'Seleziona LG Home in Home Chooser prima di rimuovere Clean Your TV.',
      'Impossibile verificare quale app gestisce il tasto Home. Controlla di nuovo lo stato.',
      'Apri Home Chooser',
      'È selezionato un altro launcher. Scegli Clean Your TV Home in Home Chooser.',
      'Clean Your TV Home è selezionato in Home Chooser.',
      'Apri Home Chooser manualmente.'
    ],
    ko: [
      'Home Chooser가 홈 버튼을 관리합니다. 설치 후 Home Chooser에서 Clean Your TV Home을 선택하세요.',
      '설치하기 전에 Home Chooser에서 LG Home을 선택하고 Setup으로 돌아오세요.',
      'Home Chooser용으로 Clean Your TV를 설치할까요? 홈 변경은 꺼진 상태로 유지됩니다. 설치 후 Home Chooser를 열고 Clean Your TV Home를 선택하세요.',
      'Home Chooser가 홈 버튼을 관리합니다. Home Chooser에서 Clean Your TV Home를 선택하세요.',
      'Clean Your TV를 제거하기 전에 Home Chooser에서 LG Home을 선택하세요.',
      '홈 버튼을 관리하는 앱을 확인할 수 없습니다. 상태를 다시 확인하세요.',
      'Home Chooser 열기',
      '다른 런처가 선택되어 있습니다. Home Chooser에서 Clean Your TV Home을 선택하세요.',
      'Home Chooser에서 Clean Your TV Home이 선택되어 있습니다.',
      'Home Chooser를 직접 여세요.'
    ],
    hi: [
      'Home बटन का नियंत्रण Home Chooser के पास रहेगा। सेटअप के बाद Home Chooser में Clean Your TV Home चुनें।',
      'इंस्टॉल करने से पहले Home Chooser में LG Home चुनें और Setup में वापस आएँ।',
      'Home Chooser के लिए Clean Your TV इंस्टॉल करें? “Home बदलें” बंद रहेगा। इसके बाद Home Chooser खोलें और Clean Your TV Home चुनें।',
      'Home बटन को Home Chooser संभालता है। Home Chooser में Clean Your TV Home चुनें।',
      'Clean Your TV हटाने से पहले Home Chooser में LG Home चुनें।',
      'Home बटन को कौन नियंत्रित करता है, इसकी पुष्टि नहीं हो सकी। स्थिति फिर से जाँचें।',
      'Home Chooser खोलें',
      'अभी दूसरा लॉन्चर चुना हुआ है। Home Chooser में Clean Your TV Home चुनें।',
      'Home Chooser में Clean Your TV Home चुना हुआ है।',
      'Home Chooser को मैन्युअल रूप से खोलें।'
    ],
    pl: [
      'Home Chooser będzie sterować przyciskiem Home. Po instalacji wybierz Clean Your TV Home w Home Chooser.',
      'Przed instalacją wybierz LG Home w Home Chooser i wróć do instalatora.',
      'Zainstalować Clean Your TV dla Home Chooser? Opcja „Zmień Home” pozostanie wyłączona. Następnie otwórz Home Chooser i wybierz Clean Your TV Home.',
      'Przyciskiem Home zarządza Home Chooser. Wybierz Clean Your TV Home w Home Chooser.',
      'Przed usunięciem Clean Your TV wybierz LG Home w Home Chooser.',
      'Nie udało się sprawdzić, co steruje przyciskiem Home. Sprawdź stan ponownie.',
      'Otwórz Home Chooser',
      'Wybrano inny launcher. Wybierz Clean Your TV Home w Home Chooser.',
      'W Home Chooser wybrano Clean Your TV Home.',
      'Otwórz Home Chooser ręcznie.'
    ],
    ru: [
      'Кнопкой Home будет управлять Home Chooser. После установки выберите в нём Clean Your TV Home.',
      'Перед установкой выберите LG Home в Home Chooser и вернитесь в установщик.',
      'Установить Clean Your TV для Home Chooser? «Изменить Home» останется выключенной. Затем откройте Home Chooser и выберите Clean Your TV Home.',
      'Кнопкой Home управляет Home Chooser. Выберите Clean Your TV Home в Home Chooser.',
      'Перед удалением Clean Your TV выберите LG Home в Home Chooser.',
      'Не удалось определить, кто управляет кнопкой Home. Проверьте состояние ещё раз.',
      'Открыть Home Chooser',
      'Сейчас выбран другой лаунчер. Выберите Clean Your TV Home в Home Chooser.',
      'В Home Chooser выбран Clean Your TV Home.',
      'Откройте Home Chooser вручную.'
    ],
    cs: [
      'Tlačítko Home bude spravovat Home Chooser. Po instalaci v něm vyberte Clean Your TV Home.',
      'Před instalací vyberte v Home Chooser možnost LG Home a vraťte se do instalátoru.',
      'Nainstalovat Clean Your TV pro Home Chooser? „Změnit Home“ zůstane vypnuté. Potom otevřete Home Chooser a vyberte Clean Your TV Home.',
      'Tlačítko Home spravuje Home Chooser. Vyberte Clean Your TV Home v Home Chooser.',
      'Před odebráním Clean Your TV vyberte v Home Chooser LG Home.',
      'Nepodařilo se ověřit, kdo ovládá tlačítko Home. Zkontrolujte stav znovu.',
      'Otevřít Home Chooser',
      'Je vybrán jiný spouštěč. V Home Chooser vyberte Clean Your TV Home.',
      'V Home Chooser je vybrán Clean Your TV Home.',
      'Otevřete Home Chooser ručně.'
    ],
    'zh-Hans': [
      'Home 键将由 Home Chooser 管理。安装后，请在 Home Chooser 中选择 Clean Your TV Home。',
      '安装前，请在 Home Chooser 中选择 LG Home，然后返回安装程序。',
      '为 Home Chooser 安装 Clean Your TV？“更改 Home”将保持关闭。安装后请打开 Home Chooser 并选择 Clean Your TV Home。',
      '由 Home Chooser 管理 Home 键。请在 Home Chooser 中选择 Clean Your TV Home。',
      '移除 Clean Your TV 前，请在 Home Chooser 中选择 LG Home。',
      '无法确认由哪个应用管理 Home 键。请重新检查状态。',
      '打开 Home Chooser',
      '当前选择了其他启动器。请在 Home Chooser 中选择 Clean Your TV Home。',
      '已在 Home Chooser 中选择 Clean Your TV Home。',
      '请手动打开 Home Chooser。'
    ],
    'zh-Hant': [
      'Home 鍵將由 Home Chooser 管理。安裝後，請在 Home Chooser 中選擇 Clean Your TV Home。',
      '安裝前，請在 Home Chooser 中選取 LG Home，然後返回安裝程式。',
      '為 Home Chooser 安裝 Clean Your TV？「變更 Home」將保持關閉。安裝後請開啟 Home Chooser 並選擇 Clean Your TV Home。',
      '由 Home Chooser 管理 Home 鍵。請在 Home Chooser 中選擇 Clean Your TV Home。',
      '移除 Clean Your TV 前，請在 Home Chooser 中選擇 LG Home。',
      '無法確認由哪個應用程式管理 Home 鍵。請重新檢查狀態。',
      '開啟 Home Chooser',
      '目前選取了其他啟動器。請在 Home Chooser 中選取 Clean Your TV Home。',
      '已在 Home Chooser 中選取 Clean Your TV Home。',
      '請手動開啟 Home Chooser。'
    ]
  };
  keys.push(
    'homeChooserReviewBody',
    'homeChooserSelectLgHome',
    'homeChooserConfirm',
    'homeChooserManaged',
    'homeChooserRemoveFirst',
    'homeChooserUnknown',
    'openChooser',
    'chooserOther',
    'chooserSelected',
    'chooserOpenFailed',
    'homeChooserRequired',
    'homeChooserHandoff'
  );
  var chooserSetup = {
    en: [
      'Install and open Home Chooser first, then select LG Home.',
      'Restore LG Home here before choosing a launcher in Home Chooser.'
    ],
    ru: [
      'Сначала установите и откройте Home Chooser, затем выберите LG Home.',
      'Сначала восстановите LG Home здесь, затем выберите лаунчер в Home Chooser.'
    ],
    de: [
      'Home Chooser installieren und öffnen, dann LG Home auswählen.',
      'Hier zuerst LG Home wiederherstellen, dann in Home Chooser einen Launcher auswählen.'
    ],
    es: [
      'Instala y abre Home Chooser y elige LG Home.',
      'Restaura LG Home aquí antes de elegir un lanzador en Home Chooser.'
    ],
    'pt-BR': [
      'Instale e abra o Home Chooser e escolha LG Home.',
      'Restaure o LG Home aqui antes de escolher um iniciador no Home Chooser.'
    ],
    fr: [
      'Installez et ouvrez Home Chooser, puis choisissez LG Home.',
      'Rétablissez LG Home ici avant de choisir un lanceur dans Home Chooser.'
    ],
    it: [
      'Installa e apri Home Chooser, poi seleziona LG Home.',
      'Ripristina LG Home qui prima di scegliere un launcher in Home Chooser.'
    ],
    ko: [
      'Home Chooser를 설치하고 연 다음 LG Home을 선택하세요.',
      '여기에서 LG Home을 복원한 다음 Home Chooser에서 런처를 선택하세요.'
    ],
    hi: [
      'Home Chooser इंस्टॉल करके खोलें और LG Home चुनें।',
      'Home Chooser में लॉन्चर चुनने से पहले यहाँ LG Home बहाल करें।'
    ],
    pl: [
      'Zainstaluj i otwórz Home Chooser, a następnie wybierz LG Home.',
      'Przywróć tutaj LG Home przed wybraniem launchera w Home Chooser.'
    ],
    cs: [
      'Nainstalujte a otevřete Home Chooser a vyberte LG Home.',
      'Před volbou spouštěče v Home Chooser zde obnovte LG Home.'
    ],
    'zh-Hans': [
      '请先安装并打开 Home Chooser，然后选择 LG Home。',
      '请先在此恢复 LG Home，然后在 Home Chooser 中选择启动器。'
    ],
    'zh-Hant': [
      '請先安裝並開啟 Home Chooser，然後選擇 LG Home。',
      '請先在此還原 LG Home，然後在 Home Chooser 中選擇啟動器。'
    ]
  };
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(homeChooserCopy[code], chooserSetup[code]);
  });
  var localCopy = {
    en: [
      'Read TV data locally',
      'Install No-root? Home Helper will use local TV services for apps, inputs, foreground and power status. No network pairing is required.'
    ],
    ru: [
      'Чтение данных телевизора',
      'Установить No-root? Home Helper получит список приложений и входов, активное окно и состояние питания через службы телевизора. Сетевое сопряжение не требуется.'
    ],
    cs: [
      'Čtení dat z TV',
      'Nainstalovat No-root? Home Helper načte aplikace, vstupy, aktivní okno a stav napájení přímo z TV bez síťového párování.'
    ],
    de: [
      'TV-Daten lokal lesen',
      'No-root installieren? Home Helper liest Apps, Eingänge, aktives Fenster und Betriebszustand lokal ohne Netzwerkkopplung.'
    ],
    es: [
      'Leer datos locales del TV',
      '¿Instalar No-root? Home Helper leerá las apps, entradas, ventana activa y estado de energía del TV sin vinculación por red.'
    ],
    'pt-BR': [
      'Ler dados locais da TV',
      'Instalar No-root? O Home Helper usará serviços locais da TV para ler apps, entradas, janela ativa e estado de energia sem pareamento de rede.'
    ],
    fr: [
      'Lire les données locales du téléviseur',
      'Installer No-root ? Home Helper lira les applications, les entrées, la fenêtre active et l’état d’alimentation du téléviseur sans couplage réseau.'
    ],
    it: [
      'Leggi i dati locali della TV',
      'Installare No-root? Home Helper leggerà app, ingressi, finestra attiva e stato di alimentazione dalla TV senza abbinamento di rete.'
    ],
    pl: [
      'Odczyt danych z telewizora',
      'Zainstalować No-root? Home Helper pobierze aplikacje, wejścia, aktywne okno i stan zasilania z telewizora bez parowania sieciowego.'
    ],
    ko: [
      'TV 데이터 직접 읽기',
      'No-root를 설치할까요? Home Helper는 네트워크 페어링 없이 TV에서 앱, 입력, 활성 창 및 전원 상태를 읽습니다.'
    ],
    hi: [
      'टीवी से स्थानीय डेटा पढ़ें',
      'No-root इंस्टॉल करें? Home Helper नेटवर्क पेयरिंग के बिना टीवी से ऐप, इनपुट, सक्रिय विंडो और पावर की स्थिति पढ़ेगा।'
    ],
    'zh-Hans': [
      '读取电视本地数据',
      '安装 No-root？Home Helper 将直接读取电视的应用、输入、活动窗口和电源状态，无需网络配对。'
    ],
    'zh-Hant': [
      '讀取電視本機資料',
      '安裝 No-root？Home Helper 將直接讀取電視的應用程式、輸入、使用中視窗和電源狀態，無需網路配對。'
    ]
  };
  var previousSetup = {
    'en': 'Could not verify the previous installation or its removal. No new installation started.',
    'ru': 'Не удалось подтвердить состояние прежней установки или её удаление. Новая установка не началась.',
    'de': 'Die vorherige Installation oder ihre Entfernung konnte nicht bestätigt werden. Keine neue Installation gestartet.',
    'es': 'No se pudo verificar la instalación anterior o su eliminación. No se inició otra instalación.',
    'pt-BR':
      'Não foi possível verificar a instalação anterior ou sua remoção. Nenhuma nova instalação foi iniciada.',
    'fr': 'Impossible de vérifier l’installation précédente ou sa suppression. Aucune nouvelle installation lancée.',
    'it': 'Impossibile verificare la precedente installazione o la sua rimozione. Nessuna nuova installazione avviata.',
    'ko': '이전 설치 또는 삭제를 확인할 수 없어 새 설치를 시작하지 않았습니다.',
    'hi': 'पिछली स्थापना या उसके हटाए जाने की पुष्टि नहीं हो सकी। नई स्थापना शुरू नहीं हुई।',
    'pl': 'Nie udało się potwierdzić poprzedniej instalacji lub jej usunięcia. Nie rozpoczęto nowej instalacji.',
    'cs': 'Předchozí instalaci nebo její odebrání nelze ověřit. Nová instalace nebyla zahájena.',
    'zh-Hans': '无法验证之前的安装或卸载状态。尚未开始新安装。',
    'zh-Hant': '無法驗證先前的安裝或移除狀態。尚未開始新安裝。'
  };
  keys.push('localInventory', 'localInstallConfirm', 'previousSetupUnverified');
  Object.keys(rows).forEach(function (code) {
    rows[code] = rows[code].concat(localCopy[code], previousSetup[code]);
  });
  var setupNotSaved = {
    en: 'Setup could not save the request. Installation did not start.',
    ru: 'Не удалось сохранить запрос. Установка не началась.',
    cs: 'Požadavek se nepodařilo uložit. Instalace nezačala.',
    de: 'Die Anfrage konnte nicht gespeichert werden. Die Installation wurde nicht gestartet.',
    es: 'No se pudo guardar la solicitud. La instalación no se inició.',
    fr: 'Impossible d’enregistrer la demande. L’installation n’a pas démarré.',
    hi: 'अनुरोध सहेजा नहीं जा सका। इंस्टॉलेशन शुरू नहीं हुआ।',
    it: 'Impossibile salvare la richiesta. L’installazione non è iniziata.',
    ko: '요청을 저장하지 못했습니다. 설치가 시작되지 않았습니다.',
    pl: 'Nie udało się zapisać żądania. Instalacja nie została rozpoczęta.',
    'pt-BR': 'Não foi possível salvar a solicitação. A instalação não começou.',
    'zh-Hans': '无法保存请求。安装未开始。',
    'zh-Hant': '無法儲存要求。安裝尚未開始。'
  };
  keys.push('setupNotSaved');
  Object.keys(rows).forEach(function (code) {
    rows[code].push(setupNotSaved[code]);
  });
  var names = {
    'en': 'English',
    'de': 'Deutsch',
    'es': 'Español',
    'pt-BR': 'Português (Brasil)',
    'fr': 'Français',
    'it': 'Italiano',
    'ko': '한국어',
    'hi': 'हिन्दी',
    'pl': 'Polski',
    'ru': 'Русский',
    'cs': 'Čeština',
    'zh-Hans': '简体中文',
    'zh-Hant': '繁體中文'
  };
  function resolveLanguage(tag) {
    var parts = String(tag).replace(/_/g, '-').toLowerCase().split('-'),
      base = parts[0];
    if (base === 'zh') {
      if (parts.indexOf('hant') >= 0) return 'zh-Hant';
      if (parts.indexOf('hans') >= 0) return 'zh-Hans';
      return parts.some(function (part) {
        return ['tw', 'hk', 'mo'].indexOf(part) >= 0;
      })
        ? 'zh-Hant'
        : 'zh-Hans';
    }
    return base === 'pt' ? 'pt-BR' : rows[base] ? base : null;
  }
  var language = 'en';
  try {
    var chosen = root.localStorage.getItem('cytv.installer.language');
    language =
      resolveLanguage(chosen) ||
      resolveLanguage(root.navigator.language || 'en') ||
      'en';
  } catch (_) {}
  function apply() {
    root.document.documentElement.lang = language;
  }
  apply();
  root.InstallerI18n = {
    t: function (key) {
      var index = keys.indexOf(key);
      return index < 0 ? key : rows[language][index];
    },
    names: names,
    set: function (code) {
      if (!rows[code]) return;
      language = code;
      try {
        root.localStorage.setItem('cytv.installer.language', code);
      } catch (_) {}
      apply();
    }
  };
})(window);

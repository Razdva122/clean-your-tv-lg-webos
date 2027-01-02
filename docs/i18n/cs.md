# Clean Your TV — průvodce instalací

Clean Your TV je vaše vlastní domovská obrazovka pro LG webOS: aplikace ve vašem pořadí, bez sponzorovaných řádků v této nabídce. Instalujte z počítače nebo telefonu s Androidem; po nastavení může být počítač vypnutý.

## 1. Stáhněte instalátor

Klikněte na obrázek svého zařízení. Tlačítka stahují nejnovější zveřejněné vydání. Na Macu vyberte Apple Silicon (M1 nebo novější) nebo Intel; typ najdete v nabídce Apple → O tomto Macu.

[![Stáhnout — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Stáhnout — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Stáhnout — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Stáhnout — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Stáhnout — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup vyžaduje webOS 4.0 nebo novější. Na starších televizorech použijte instalační program v počítači.

Pokud [Homebrew Channel](../../README.md#install-with-homebrew-channel) nabízí oba instalátory, zvolte **CYTV Root Setup** pouze na televizoru s přístupem root. V režimu Developer Mode bez přístupu root otevřete **CYTV No-root Setup**. Potvrďte přidání katalogu. Při nové instalaci postupujte podle seznamu v Setup. Nainstalujte CYTV Home, poté CYTV Overlay, pokud je v seznamu, a nakonec CYTV Helper. Po každé instalaci se vraťte do Setup. Při zobrazení 3/3 (2/2 bez Overlay) otevřete Helper a potvrďte párování LG.

Pokud ze tří součástí chybí pouze Overlay a Setup nabízí jeho instalaci, nainstalujte ho ze stejného katalogu. Pokud již máte sestavu se dvěma součástmi, ponechte Home a Helper a nepřidávejte Overlay ručně. Pokud Setup nabídne přechod, podle pokynů ověřte v počítači, zda je možný.

Pokud Setup nemůže ověřit stav předchozího Helperu, ujistěte se, že je zastavený, a vyberte **Check again**.

Pokud se při úvodní kontrole v **CYTV Root Setup** zobrazí zpráva „**Přístup k Homebrew byl odepřen**“, instalace balíčků ještě nezačala. Ve webOS 11 nebo novějším podle potřeby aktualizujte Homebrew Channel na verzi 0.8.0 nebo novější. V Root Setup vyberte **Zkontrolovat stav**. Pokud je přístup stále odepřen, použijte instalátor pro počítač nebo Android.

Pokud se instalace v **CYTV Root Setup** přeruší, otevřete znovu instalační aplikaci a vyberte **Zkontrolovat stav**. Pokud se zobrazí možnost **Pokračovat v původní operaci**, vyberte ji místo nové instalace.

## 2. Připravte televizor

Zapněte TV a připojte ji ke stejné domácí síti jako počítač nebo telefon. Na vyžádání povolte aplikaci CYTV přístup k místní síti.

- **No-root** — pokud nemáte root přístup. Připravte Developer Mode podle kroků níže.
- **Root** — pokud už máte root přístup přes SSH. Instalátor televizor nerootuje. Na této TV nezapínejte Developer Mode; zachovejte SSH přístup a data obnovy.

Vyberte Root. Instalační program automaticky zvolí kompatibilní balíček. Pokud nejsou k dispozici automatické aktualizace, před potvrzením si přečtěte omezení.

Pokud instalátor nabídne **No-root**, můžete pokračovat přes stávající root připojení SSH bez zapínání Developer Mode.

[Podrobná instalace](../INSTALL.md) · [Kompatibilita](../COMPATIBILITY.md)

### Developer Mode (No-root)

1. V TV otevřete LG Apps, vyhledejte **Developer Mode** a nainstalujte ho.
2. Otevřete Developer Mode a přihlaste se účtem LG Developer. Účet si můžete vytvořit na [LG Developer](https://webostv.developer.lge.com).
3. Zapněte **Dev Mode Status**. TV se restartuje; poté Developer Mode znovu otevřete.
4. Zapněte **Key Server** a ponechte Developer Mode otevřený. **IP Address** je adresa TV, kterou zadáte do CYTV.
5. Použijte šestiznakový kód **Passphrase** z obrazovky TV. Rozlišujte velká a malá písmena.

Použijte kód z TV, nikoli heslo účtu LG. Pokud kód nevidíte, zapněte Key Server. Při samostatné žádosti o párování povolte CYTV dálkovým ovladačem. Pokud TV žádost odmítne, potvrďte v CYTV opakování párování se stejným televizorem.

Pokud televizor odmítne připojení k dálkovému ovládání, nechte ho zapnutý a ověřte přístup k portu TCP 3001 z počítače. Potom v počítačovém instalátoru zvolte **Zkusit znovu**.

Pokud při první instalaci No-root instalátor upozorní, že nemohl načíst vstupy HDMI, můžete pokračovat s nalezenými aplikacemi.

Před vypršením časovače otevřete Developer Mode a při připojení TV k internetu stiskněte **EXTEND**. Po vypršení může LG takto instalované aplikace odstranit.

## 3. Otevřete instalátor

- **Windows x64:** rozbalte celý `cytv-windows-x64-desktop.zip` pomocí **Extrahovat vše** a otevřete `cytv-desktop/cytv-desktop.exe`. Ponechte vedle něj složku `_internal`.
- **macOS 13+:** rozbalte ZIP pro Apple Silicon nebo Intel, přesuňte `cytv.app` do Aplikací a otevřete ji. Povolte místní síť. Pokud macOS zablokuje důvěryhodné stažení z projektu, použijte **Soukromí a zabezpečení → Přesto otevřít**. Nevypínejte Gatekeeper.
- **Linux x64:** na Ubuntu 22.04+, Debianu 12+ nebo Mintu 21+ otevřete `cytv-linux-x64.deb` ve správci balíčků, nainstalujte ho a spusťte Clean Your TV z nabídky aplikací. Ke stažení knihoven může být potřeba internet. Balíček pro Linux ARM není k dispozici.
- **Android ARM64:** potřebujete 64bitový ARM telefon s Androidem 7+ a WebView/Chrome 108+. Otevřete APK, na vyžádání povolte instalaci z tohoto zdroje a spusťte CYTV. Aktualizujte bez odinstalování nebo mazání dat.

Jazyk vyberte v instalátoru; na Androidu je volba vpravo nahoře. Jazyk TV se nastavuje zvlášť v **Nastavení → Jazyk**. Pokud vaše stažená aplikace ještě nenabízí **Čeština**, zvolte **English**; tento postup platí i pro ni.

## 4. Nainstalujte na TV

1. Na počítači zvolte **Nastavit televizor** a vyberte svou TV ze seznamu. Pokud chybí, zadejte její IP adresu nebo zvolte **Rozšířené hledání**, vyberte domácí síť a klikněte na **Prohledat tuto síť**. Hledání osloví i další zařízení ve vybrané síti. Na Androidu vyhledejte televizor v domácí síti a vyberte jej, nebo zadejte jeho IP adresu.
2. Vyberte **No-root** nebo **Root** a před pokračováním zkontrolujte televizor. Pro No-root vás průvodce provede nastavením Developer Mode. Pokud už máte televizor připravený, můžete průvodce přeskočit.
3. No-root: zadejte kód z Developer Mode a potvrďte žádost na TV. Root: použijte svůj stávající SSH přístup. Novou SSH identitu potvrďte pouze pro vlastní TV v důvěryhodné síti. Pokud se uložený klíč změnil, zastavte se a zjistěte příčinu.
4. Postupujte podle průvodce. Nechte TV zapnutou, neměňte síť a nezavírejte CYTV do dokončení. Na Androidu nevynucujte ukončení aplikace.

Odkaz s hvězdičkou na obrazovce výsledků otevře projekt na GitHubu. Průvodce můžete zavřít i bez otevření odkazu.

**Údržba → Pouze ověřit místo**. Vyberte spárovaný televizor No-root (Developer Mode). Pouze odhad. Žádné balíčky se neodešlou.

Pro Home a Helper se zobrazí jeden společný odhad. Samostatnou variantu 1080p nabízejí jen instalátory se samostatným balíčkem spořiče obrazovky.

Pokud při první instalaci No-root přes Developer Mode chybí místo na celý balíček, CYTV může zobrazit dva odhady. Potvrďte pouze tehdy, pokud chcete videa v rozlišení 1080p a statické obrázky bez přibalených videí 4K. Enter volbu zruší. Při přerušení ponechte uložené připojení a data pro obnovení. Dokončení vyžaduje ověření všech balíčků. Po přerušení může být nutné samostatné odinstalování. Odebrat lze pouze ověřené balíčky z této instalace.

Pokud není možnost 1080p dostupná, přečtěte si důvod pod odhadem místa. Pokud nelze potvrdit první instalaci, ponechte soubory v televizoru a sdílejte diagnostickou zprávu.

Pokud se ikony na počítači stahují pomalu, pokračujte volbou „Přeskočit zbývající ikony“.

V instalátoru pro počítač po úspěšné kontrole připojení zvolte **Pokračovat v nastavení**. Zachová se stejné připojení k televizoru a edice. Průvodce vysvětlí stav předchozí instalace; technické výsledky jsou v podrobnostech. Pokud předchozí operace vyžaduje obnovení, nejprve použijte nabídnutou akci obnovení. Průvodce před změnami zkontroluje nainstalované verze a požádá o potvrzení. Uložené požadavky na restart se znovu ověřují; průvodce požádá o restart pouze tehdy, když ho vyžaduje aktuální čištění.

Pokud instalátor Root nabídne nahrazení současné integrace Home, potvrďte je jen tehdy, pokud chcete obnovit LG Home a pokračovat. Při odmítnutí zůstane současný Home aktivní.

Při instalaci Root instalátor podle potřeby automaticky použije ověřené interní dočasné úložiště; USB disk není potřeba, a pokud kontrola úložiště selže, ponechte data pro obnovení a uložte diagnostickou zprávu.

### Pokud už je na televizoru otevřený CYTV Installer

Zvolte **Nainstalovat a aktivovat** a jednou potvrďte. Instalátor společně nainstaluje Root Home, Root Updater a System Updater. Tlačítko Home pak otevře Root Home, pokud není aktivní nouzové vypnutí. Pokud vás instalátor při nastavování Root odkáže na počítač, pokračujte tam. Nabídne-li No-root, použijte instalátor na počítači nebo zařízení se systémem Android.

Pokud v No-root nebo ve standardní verzi Root Home vyberete motiv Ribbon, při spuštění se zobrazí vaše tapeta a karty. V aplikaci na celou obrazovku nebo na vstupu HDMI stiskněte Home a karty se zobrazí přes obraz. Tlačítkem Zpět lištu skryjete a vrátíte se na stejnou obrazovku. Chcete-li kartu přesunout přímo na liště, podržte na ní OK, dokud se nezobrazí šipky. Uvolněte OK a přesuňte kartu šipkou doleva nebo doprava. Stisknutím OK změnu uložíte, tlačítkem Zpět ji zrušíte.

Po instalaci se v Root Home otevře **Nastavit televizor**. V nabídce **Motivy** vyberte vestavěný motiv. V nabídce **Upravit nastavení LG** označte reklamy a doporučení, které chcete změnit, zvolte **Použít vybraná nastavení** a zkontrolujte výsledek každé změny. Chcete-li vrátit uložené původní hodnoty, označte položky a zvolte **Obnovit vybraná nastavení**. Chcete-li přejít na domovskou obrazovku, zvolte **Otevřít Home**. Později můžete panel otevřít přes **Nastavení → Pokročilé → Nastavit televizor**.

Pokud instalátor ohlásí problém, postupujte podle pokynu na obrazovce. Volba pro uložení diagnostické zprávy uloží kopii v televizoru. Uloženou zprávu pak můžete otevřít v instalátoru nebo v nabídce obnovení dlaždice a přečíst si ji či naskenovat její QR kód telefonem. Seznam ukazuje hotové kontroly, aktuální krok a případnou chybu. Po naskenování QR kódu stáhněte zprávu JSON nebo otevřete předvyplněný návrh na GitHubu. Před odesláním stručně popište problém.

Po odstranění samotného CYTV Root Setup bude Root Home dál fungovat. Pro obnovení a úplné odebrání přímo na televizoru si instalátor ponechte.

Pro odinstalaci na televizoru otevřete v Root Home **Nastavení → Pokročilé → Obnovení Clean Your TV** a potvrďte úplné odebrání. Pokud je vyžadován úplný restart, restartujte televizor, znovu otevřete Clean Your TV a pokračujte v odebrání. Po ověření můžete na obrazovce výsledku odstranit i dlaždici instalátoru.

### Home Chooser (volitelné, Root)

Pokud instalátor na TV vyžaduje Home Chooser, nainstalujte jej a otevřete před instalací Home. Pokud tlačítko Home již ovládá Clean Your TV, nejprve v něm obnovte LG Home. Pak vyberte spouštěč v Home Chooser.

Pokud je Home Chooser nainstalovaný, **CYTV Root Setup** mu ponechá ovládání tlačítka Home. Před instalací vyberte v Home Chooser možnost LG Home a vraťte se do instalátoru. Po instalaci v něm vyberte Clean Your TV Home. Jinak tlačítko ovládá **Clean Your TV**.

**Počítač nebo Android**

Pokud je [Home Chooser](https://github.com/webosbrew/home-chooser) nainstalován z Homebrew Channel, nastavení Root zobrazí další krok: **Jak má tlačítko Home fungovat?** Bez Home Chooser se tento krok nezobrazí.

Při běžné instalaci Root z počítače se v obou režimech nainstaluje Overlay pro Ribbon. Pokud tlačítko Home ovládá Clean Your TV, vyberte v nastavení Ribbon. Home Chooser nepotřebujete.

- **CYTV nahradí Home** (výchozí): Clean Your TV ovládá tlačítko Home pomocí **Změnit Home**.
- **Home Chooser nahradí Home**: tlačítko Home spravuje Home Chooser a **Změnit Home** zůstává vypnuté.

Po instalaci Home Chooser jej jednou otevřete. Před instalací musí být v Home Chooser vybrán **LG Home**; jinak se nastavení zastaví, dokud jej nevyberete. Po instalaci otevřete Home Chooser a vyberte **Clean Your TV Home**.

Instalátor na počítači automaticky ověří váš výběr. Zvolte **Později**, chcete-li dokončit nastavení bez testu tlačítka Home. V tomto režimu je přepínač ovládání tlačítka Home v nastavení skrytý.

**Před odebráním Clean Your TV vyberte v Home Chooser LG Home.**

## 5. Vyzkoušejte ovladač

1. Otevřete jinou aplikaci na TV a krátce stiskněte **Home**. Má se otevřít Clean Your TV. V průvodci uveďte, co jste viděli; pokud jste test neprovedli, přeskočte ho.
2. Vyzkoušejte šipky, OK, Zpět, hlasitost a zvuk.

## 6. Každodenní ovládání

Pokud po obnovení No-root ještě zbývá nastavit aktualizace a návrat k předchozí verzi, spusťte na počítači `cytv enable-system-updates`. Vyberte stejné uložené připojení SSH pro root a potvrďte. Home znovu neinstalujte.

Po potvrzení odstranění vlastní tapety se odpovídající soubor smaže i z knihovny tapet televizoru.

Při obnově zkontrolujte zvlášť cíl tlačítka Home, ověřený stav balíčků a nedokončený krok. Pokud chybí výsledek kontroly, zachovejte uložené připojení a pokračujte podle zobrazeného pokynu. Stejné údaje obsahuje diagnostická zpráva.

V mřížce Home posouvá kolečko ovladače Magic Remote výběr po řádcích. Po zastavení posouvání namiřte na viditelnou dlaždici, aby další otočení kolečka začalo z jejího řádku; samotné namíření mřížku neposouvá. V motivu Ribbon kolečko posouvá výběr podél pásu.

Pokud televizor nedokáže určit, který požadavek Root byl dokončen, ukončete instalační program. Pokud předchozí instalace zůstala nedokončená, otevřete možnosti obnovení u uloženého připojení k televizoru.

Spusťte `cytv status --read-only` s uloženým připojením. Na výzvu zadejte heslo SSH. Profil i záznamy obnovení zůstanou beze změny. Pokud lze dokončit nastavení s LG Home, zvolte tuto možnost a nechte ovládání Home vypnuté. Jinak záznamy uchovejte a instalaci neopakujte.

Chcete-li aktualizovat prostředí automatického spuštění stávající Root, vypněte **Change Home** a spusťte `cytv migrate-root-startup --edition root` přes uložené připojení Root SSH. Aplikace a nastavení zůstanou zachovány. Pokud předchozí odinstalace již změnila instalaci, migrace se zastaví. Po dokončení zapněte Change Home a vyberte zdroje automatického spuštění v nastavení Home.

Chcete-li připnout vstup HDMI, vyberte ho v nabídce **+ / Přidat aplikaci**. Tlačítkem OK přepnete na tento vstup. Podržením OK můžete dlaždici přesunout nebo skrýt.

V nabídce **+ / Přidat aplikaci** přejděte ze seznamu k filtrům šipkou ←. Šipkami ← a → zvolte **Vše**, **Skryté** nebo **Vstupy HDMI**. Šipkou ↓ se vraťte do seznamu. Chcete-li přidat více dlaždic, stiskněte na řádku →, zvolte **Vybrat více** a označte položky tlačítkem OK. Výběr se zachová i při změně filtru. Stiskněte → a potvrďte **Přidat (N)**, nebo výběr zrušte tlačítkem Zpět.

Pokud v edici Root televizor hlásí připojený zdroj bez obrazu, vstup zobrazí **Bez signálu**. Vstup stále můžete otevřít tlačítkem OK.

Šipky vybírají aplikaci, **OK** ji otevře. Podržením OK můžete měnit pořadí. Krátké **Zpět** zachová navigaci aplikace. Krátké **Home** otevře Clean Your TV při zapnutém ovládání Home.

Pro úpravy krátkými stisky otevřete **Nastavení Home → Dlaždice a mřížka → Upravit dlaždice**. Stiskněte OK, přesuňte dlaždici šipkami a znovu stiskněte OK pro umístění. Zpět zruší přesun nebo ukončí úpravy.

Pokud se dálkový ovladač dočasně odpojí, nechte ovládání Home zapnuté. Jakmile televizor ovladač znovu rozpozná, ovládání Home se obnoví.

**Stiskněte Home třikrát během dvou sekund**, mezi stisky tlačítko pusťte. Otevře se LG Home a ovládání Home se zastaví. Nastavení zůstanou zachována.

Pro opětovné zapnutí No-root otevřete **Home Helper**, zvolte spuštění Helperu a potvrďte. Pro Root zapněte **Změnit Home** v nastavení Home. **Jednou otevřít LG Home** otevře původní prostředí jen jednou; pro trvalé používání LG Home vypněte Změnit Home. Nespouštějte oba ovladače Home současně. Při opakované chybě nechte LG Home aktivní. Pokud televizor nabízí **Obnovit LG Home**, tato volba nastaví LG Home jako výchozí.

Pokud je Home Helper zastavený, můžete také zvolit **Spustit Helper** v nastavení obrazovky Home nebo spořiče. Panel ověří, zda Helper běží. Stav ovládání tlačítka Home může být ještě nedostupný.

Na televizorech, kde se LG Home otevírá jako panel, může zapnutí nebo vypnutí **Change Home** v Root krátce restartovat rozhraní televizoru. Po restartu nebo chybě otevřete Clean Your TV a znovu zapněte **Change Home**, aby se ovládání obnovilo. LG Home zůstává dostupný.

Po návratu k předchozí verzi Home uvolníte místo v nabídce **Nastavení → Motivy**. U nedostupného staženého motivu zvolte **Odstranit** a potvrďte.

## Potřebujete pomoc?

V instalátoru na počítači stiskněte **Ctrl+F** (na Macu **⌘F**) a zadejte slovo nebo kód chyby, který chcete najít v podrobnostech operace. Enter přejde na další shodu, Shift+Enter na předchozí. Esc hledání vymaže.

Pokud se při odstraňování No-root přerušilo první přihlášení do Developer Mode, otevřete na stejném počítači možnosti obnovení pro tentýž uložený televizor. Na výzvu zapněte Key Server a zadejte aktuální kód z televizoru. Při chybě `ssh-key-file` ověřte přístup k původnímu místnímu klíči a ponechte uložený profil.

Pokud se instalace No-root zastaví s upozorněním na Ribbon, ponechte stávající instalaci nebo použijte instalační program s novější verzí Home. Chcete-li přeinstalovat stejnou verzi, nejprve úplně odinstalujte CYTV. Tím smažete nastavení CYTV i spárování.

Pokud se zobrazí chyba `ssh-identity-changed`, zastavte se a ověřte klíč televizoru. [Obnova po změně klíče SSH](../RECOVERY.md#ssh-identity-changed)

Po obnovení továrního nastavení vlastní TV s No-root vyberte při změně klíče **Připojit znovu po obnovení továrního nastavení**. Postupujte podle pokynů v důvěryhodné domácí síti. Původní profil a záznam o odinstalaci se zachovají.

Pokud instalace na počítači zůstala nedokončená, na obrazovce s výsledkem vyberte **Prověřit možnosti obnovy** a u otázky **Prověřit možnosti obnovy?** zvolte **Pokračovat**. Průvodce použije stejné uložené připojení k TV. Pokud výsledek operace s balíčky No-root není známý a instalátor nabízí tlačítko **Zkontrolovat stav televizoru**, použijte ho nejdřív. Nabídnutou změnu potvrďte zvlášť. Pokud instalaci stále nelze dokončit, zachovejte uložené připojení i data obnovy.

Pokud instalátor No-root hlásí, že je televizor v pohotovostním režimu, zapněte ho ovladačem a počkejte na domovskou obrazovku. Zvolte **Prověřit možnosti obnovy** a potvrďte **Dokončit nastavení No-root?**, pokud se tato otázka zobrazí. Instalátor použije již nainstalované balíčky.

Pokud No-root nabídne **Zopakovat kontrolu úložiště**, zvolte tuto možnost a zopakujte kontrolu pouze pro čtení na stejném televizoru. Po úspěšné kontrole potvrďte instalaci zvlášť. Pokud instalátor zjistí nedokončenou operaci, zvolte **Prověřit možnosti obnovy**.

V diagnostice tlačítka Home pro No-root na počítači nebo Androidu zvolte běžný stisk Home nebo konkrétní situaci: Home při sledování živé TV, Zpět při ukončení aplikace, první Home po probuzení nebo zvuk při celoobrazovkovém Home. Připravte výchozí obrazovku a po výzvě použijte ovladač podle pokynů. Vyberte, co jste viděli a slyšeli, a uložte zprávu.

Pokud ověřená instalace neotevře Clean Your TV tlačítkem Home, zvolte na obrazovce výsledků v No-root **Diagnostika tlačítka Home** nebo v Root **Zkontrolovat stav televizoru**. No-root zobrazí již zaznamenaný výsledek. Zprávu můžete uložit tlačítkem **Uložit diagnostickou zprávu**.

Chcete-li si zprávu ponechat, na obrazovce s výsledkem na počítači zvolte **Uložit diagnostickou zprávu…**. Pokud potřebujete pomoc, otevřete **Nahlásit problém**, prohlédněte návrh a použijte **Zkopírovat návrh** a **Otevřít formulář**. Do pole **What is visible now?** vložte text návrhu. Pokud máte uložený soubor JSON, přiložte ho v poli **Saved diagnostic report**.

Při žádosti o pomoc uveďte operaci, fázi a poslední úspěšnou kontrolu z obrazovky s výsledkem. Pokud jste po zastavení instalace spustili Doctor, obrazovka ukazuje výsledek diagnostiky. Předchozí chyba instalace je v návrhu hlášení uvedena samostatně.

Pokud TV při [čištění WAM](../WAM-CLEANUP.md) ve verzi Root odmítne `codecache`, instalátor může nabídnout samostatné potvrzení vymazání pouze `cache`. Výchozí volba je **Ne**. Před dalším pokusem o instalaci zkontrolujte volné místo v `/var/lib`.

**No-root · Obnovení zdroje nebylo potvrzeno**

Televizor stále uvádí odebranou aplikaci Clean Your TV jako zdroj. Dálkovým ovladačem vyberte vstup HDMI s připojeným zařízením nebo živé vysílání a poté zopakujte návrat na LG Home.

[Nahlásit problém — anglicky](../FEEDBACK.md) · [Obnovení — anglicky](../RECOVERY.md) · [Aktualizace a odstranění — anglicky](../MAINTENANCE.md) · [Další jazyky](../LANGUAGES.md)

### Jednoduché odebrání

Pokud se instalace Root Beta přeruší, ponechte uložené připojení Root a pro stejný televizor vyberte No-root přes Root SSH. Po rozpoznání přerušené instalace vybere instalátor obnovu automaticky. Před potvrzením odebrání zálohujte nastavení. Po vyžádaném restartu vyberte stejné připojení. Ověřené soubory IPK odstraní instalátor automaticky.

Vyberte v Údržbě **Odinstalovat Clean Your TV** se stejným uloženým připojením TV. Potvrďte jednou. Přítomné známé aplikace a soubory projektu se odeberou, chybějící se přeskočí, i po částečné instalaci.

Pokud instalace Root nabídne obnovu dřívějšího odebrání No-root a připojení SSH v Developer Mode už není dostupné, zvolte **Odinstalovat Clean Your TV** s uloženým připojením Root a potvrďte úplné odebrání. Po ověření odebrání spusťte instalaci Root samostatně.

Na výzvu odpojte TV od napájení, znovu připojte, počkejte na síť. Pohotovost nebo Quick Start není úplný restart; CYTV TV automaticky nerestartuje. Pokud uklízení vyžaduje Root, použijte stávající přístup Root ke stejnému televizoru. Bez něj zůstane úklid nedokončený. Pokud je TV zaneprázdněný, počkejte a zkuste to znovu. Úspěch se zobrazí až po ověření závěrečného úklidu. Zachovejte klíče a původní zprávy. Nouzové ovládání a souhlas se sdílením výše platí dál.

Pokud instalátor na počítači čeká na TV, vyberte **Pokračovat v odinstalaci**, až se tato možnost zobrazí. Tlačítkem **Zrušit** čekání ukončíte a tlačítkem **Zkusit znovu** spojení ověříte ručně.

Pokud se na obrazovce odinstalace zobrazí **Návrat k LG Home**, zvolte tuto možnost a po ověření obnovení vyberte **Pokračovat v odinstalaci**. Při samostatném návratu k LG Home z nabídky Údržba zůstanou aplikace nainstalované.

Pokud při tomto kroku instalátor No-root v počítači nabídne nové párování, zvolte pokračování a na televizoru potvrďte žádost CYTV dálkovým ovladačem.

Pokud instalátor nemůže ověřit odebrání, závěrečný úklid, ovládání TV či výsledek operace s balíčky nebo hlásí změnu cest projektu, zvolte **Prověřit možnosti obnovy** s původním uloženým připojením. Nabídne-li instalátor pokračování, potvrďte je samostatně. Pokud instalátor při obnově instalace No-root nabídne **Zkontrolovat stav televizoru**, zvolte tuto možnost a zachovejte data obnovy.

Pokud instalátor nemůže ověřit požadovaný úplný restart, uložte a přiložte diagnostickou zprávu. Zachovejte uložené připojení a data obnovy. Neopakujte stále odpojování napájení a nemažte ručně nedokončenou operaci.

Když se na počítači zobrazí **Odebrání Clean Your TV je ověřeno.**, můžete instalátor ukončit tlačítkem **Zavřít**. Tlačítko **Nastavit televizor** spustí novou instalaci na stejném televizoru se stejným připojením a edicí.

Pokud se po odebrání zastaví nastavení Root, vyberte u stejného uloženého připojení **Prověřit možnosti obnovy**. Pokud se nabídne úplné odebrání obou edic, potvrďte ho pouze v případě, že chcete začít znovu. Před novým nastavením počkejte na ověření odebrání.

**Přeinstalace Root:** S uloženým připojením zvolte **Nastavit televizor → Root** a potvrďte **Přeinstalovat Root?**. Instalátor obnoví LG Home a zcela odstraní Clean Your TV včetně aktualizátorů, Home Helper a uložených předvoleb. Po ověření odstranění nainstaluje a aktivuje balíčky a prostředí Root dodané v tomto instalátoru. Ostatní aplikace TV a stávající přístup root/SSH zůstanou zachovány.

Pokud během odebrání vypadne SSH, nechte instalátor na počítači otevřený. Pokusí se znovu připojit ke stejnému televizoru a zjistit, co zbývá odebrat. Po ověření úplného odebrání bude přeinstalace automaticky pokračovat.

Pokud instalátor stále nemůže potvrdit odebrání, nepokračujte. Ponechte si uložené připojení a data pro obnovu. Volbou **Prověřit možnosti obnovy** si můžete ověřit další krok před potvrzením dalšího odstraňování. Volba **Pokračovat v přeinstalaci Root** ve stejném instalátoru může ihned obnovit odstraňování. Po ověření odstranění zvolte **Pokračovat v instalaci Root**. Samotné **Odinstalovat Clean Your TV** nikdy nespustí novou instalaci. Při přeinstalaci je předvybraná vaše dosavadní volba pro tlačítko Home.

Pokud vás instalační program požádá o obnovení LG Home, zvolte se stejným připojením Root možnost **Údržba → Návrat k LG Home**. Po potvrzení spusťte instalaci znovu.

Pokud průvodce během čištění požádá o úplný restart, odpojte televizor od napájení, znovu jej připojte a zapněte. Po spuštění zvolte **Televizor jsem restartoval — ověřit a pokračovat**.

### Úprava nastavení LG a dokončení obnovy Root

V desktopovém instalátoru otevřete **Údržba → Pokročilé → Upravit nastavení LG (Debloat)** a použijte uložené připojení k TV. Vyberte nastavení, která chcete změnit, klikněte na **Použít vybraná nastavení** a zkontrolujte výsledky. Pokud je předchozí operace nedokončená, zvolte nejprve **Prověřit možnosti obnovy** s původním uloženým připojením.

- [Pokračovat v přerušeném nastavení Root na LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Použijte stejný instalační program na počítači, ve kterém jste zahájili nastavení.
- [Přerušená aktualizace Root](../RECOVERY.md#interrupted-standalone-root-update)
- [Přerušený návrat k předchozí verzi po obnovení z počítače](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. -->

<a id="automatické-rozlišení-grafiky-kandidát"></a>
<a id="čeština--rozhraní-televizoru"></a>
<a id="jazyk-a-ovládání"></a>
<a id="aktualizace-a-obnovení"></a>
<a id="automatické-rozlišení-grafiky-160"></a>
<a id="místo-v-úložišti"></a>

<a id="kandidát-unreleased-starší-nodejs-v-tv"></a>
<a id="starší-nodejs-v-tv-vydáno-ve-v1120"></a>
<a id="jednoduché-odebrání-v1110"></a>

## Nastavení

Pokud jste spořič obrazovky ještě nenastavili, je ve výchozím nastavení zapnutý. V nastavení obrazovky Home v části **Spořič obrazovky** jej můžete vypnout.

V nabídce **Nastavení → Dlaždice a mřížka** zapněte **Nejčastěji používané aplikace první**. Pořadí v doku se zachová. Podržením OK upravíte ruční pořadí nebo skryjete dlaždici. Vypnutím volby se vrátíte k ručnímu pořadí. Volbu najdete také na konci nastavení v instalátoru cytv.

Pomocí ↑ ↓ vyberte kategorii a pomocí → nebo OK do ní vstupte. ← se vrací ke kategoriím; Zpět se nejprve vrátí k nim a poté zavře nastavení. Při návratu do sekce se obnoví poslední dostupný ovládací prvek. Ve Sloupcích šipky odpovídají mřížce se třemi sloupci. V Jazyku se zaměří vybraný jazyk.

V části **Motivy** přejděte šipkou doprava na nainstalované motivy. Vybraný motiv použijete tlačítkem OK. Přes **Přidat motiv** můžete přijmout motiv z počítače nebo zadat jeho ID.

V nabídce **Přehlídka motivů** označuje šipka mezi verzemi dostupnou aktualizaci. Před odstraněním motivu Minimal zkontrolujte verzi a zdroj. **Originál** je od @invrnt, **Fork** od @razdva122.

V **Nastavení → Tlačítko Home → Formát času** vyberte **Automaticky (podle nastavení TV)**, **12hodinový** nebo **24hodinový** formát.

**Nastavení → Nahlásit chybu → Otevřít formulář na GitHubu**

Naskenujte QR kód a otevřete formulář v telefonu. Obě možnosti předvyplní dostupné údaje o televizoru, firmwaru, webOS SDK, edici, Home, Helperu, motivu a jazyce. Před odesláním údaje zkontrolujte a popište problém i postup, jak ho zopakovat.

V edici No-root otevřete **Nastavení → Tlačítko Home → Po probuzení zůstat na HDMI nebo živém vysílání**.

Pokud televizor po probuzení z pohotovostního režimu už zobrazuje herní konzoli, živé vysílání nebo jiný vstup, zůstane na této obrazovce. Tlačítko Home funguje jako obvykle. Tato volba je ve výchozím nastavení vypnutá.

Pokud No-root nemůže načíst stav Home, zvolte Zkusit znovu. Nedostupný přepínač neznamená vypnuté ovládání Home. V Tapetách nahrajte obrázek z telefonu nebo CYTV; kvalita a ztmavení jsou dostupné po výběru tapety. Odstranění vlastní tapety vyžaduje potvrzení; Zrušit ji zachová.

## Počasí

Otevřete Nastavení → Počasí pod Tapetami. Zapněte počasí, otevřete Město a vyhledejte správnou oblast a zemi, nebo zvolte Automaticky pro přibližné určení podle internetového připojení. VPN může výsledek změnit; pokud město chybí nebo nesouhlasí, použijte ruční hledání. Určené či vybrané město je vidět v nastavení. Vyberte °C / m/s nebo °F / mph a dostupný formát: stručný, aktuální, podrobný nebo na čtyři dny. Náhled odpovídá motivu; označení Příklad znamená ukázková data. Liquid Glass podporuje pouze stručný formát; Ribbon a Atmosphere počasí nezobrazují. Vypnutí zastaví požadavky a skryje volby města, jednotek a formátu; výběr zdroje zůstává dostupný. Při výpadku mohou krátce zůstat nedávná data; později se počasí skryje do dalšího obnovení.

Vyberte zdroj předpovědi: Auto, MET Norway nebo Open-Meteo. Auto začne s MET Norway, při chybě jednou zkusí Open-Meteo a potom používá poslední úspěšný zdroj a jeho mezipaměť. Ruční výběr nikdy automaticky nemění zdroj. Nová nastavení používají Auto; uložená bez zdroje zachovají Open-Meteo. Skutečný zdroj je vidět v nastavení. Dostupnost závisí na síti. MET se obnovuje nejvýše jednou za tři hodiny; mezipaměť vyprší po šesti hodinách. Chybějící pole se skrývají: MET neposkytuje pocitovou teplotu ani pravděpodobnost srážek. Denní rozsahy shrnují body předpovědi, nikoli naměřené extrémy.

Souřadnice se posílají na api.met.no nebo api.open-meteo.com, hledání měst na geocoding-api.open-meteo.com. Volitelné automatické určení města předává veřejnou IP adresu na get.geojs.io. Spojení používají HTTPS; klíč API není potřeba. Místo, zdroj a mezipaměť zůstávají v televizoru. Zdroje dat obsahují podmínky a autorství včetně Norského meteorologického institutu (MET Norway, CC BY 4.0).

Tlačítko Zdroje dat v záhlaví Počasí otevře informace o službách a licencích.

## Nahrání tapety z iPhonu

Otevřete Nastavení → Tapety → Nahrát vlastní tapetu → Nahrát z telefonu a naskenujte kód. Vyberte JPG, PNG nebo HEIC/HEIF, upravte výřez, potvrďte omezení kvality a odešlete. Na TV zvolte Použít. Safari používá vlastní podporu HEIC; Chrome, Firefox a další moderní prohlížeče podle potřeby přibalený místní dekodér. Převod probíhá v telefonu bez externí služby. Zrušení nebo výběr jiného souboru převod zastaví. Vstup: 32 MiB a 50 milionů pixelů; výstup: nejvýše 1080p a 2 MiB. Při chybě zkuste jinou fotku nebo JPG/PNG. Platí pro stránku v telefonu, ne aplikaci pro Mac.

## Nastavte si Clean Your TV

Před výběrem motivu zvolte v kroku **Debloat**, která nastavení reklam, doporučení, soukromí a oznámení LG chcete změnit. Zkontrolujte každý výsledek. Pokud instalátor nemůže přečíst původní hodnotu, nemůže ji uložit pro automatické obnovení. Volbou **Přeskočit Debloat** zachováte aktuální nastavení.

Pokud televizor změnu odmítne, vyhledejte postup pro svůj model v [průvodci nastavením soukromí pomocí ovladače (anglicky)](../PRIVACY.md).

Obě edice mohou vypnout propagační vysílání LG, pokud televizor toto nastavení nabízí.

V nastavení soukromí můžete samostatně vypnout odesílání ladicích protokolů a protokolů o chybách společnosti LG. Nastavení se přeskočí, pokud nelze přečíst jeho původní hodnotu. V režimu No-root může firmware změnu odmítnout. Některé televizory při spuštění odesílání ladicích protokolů opět zapnou. Po restartu nastavení zkontrolujte.

Chcete-li vrátit jednu změnu, otevřete Debloat v nabídce údržby se stejným uloženým připojením k televizoru. Vyberte nastavení, zkontrolujte původní hodnotu a potvrďte obnovení. Na podporovaných televizorech můžete automatické spuštění LG Channels vypnout v nabídce Všechna nastavení → Obecné → Kanály → Automatické spuštění LG Channels.

V edici Root otevřete Údržba → Debloat → Blokování reklamních a sledovacích domén. Zapnutím zablokujete vybrané domény v tomto televizoru. Vypnutím obnovíte původní soubor hosts. Některé aplikace mohou reklamy zobrazovat dál. Po aktualizaci Root nastavení znovu zkontrolujte.

Při odinstalaci můžete potvrdit obnovení uložených původních nastavení Debloat. Pokud obnovení přeskočíte, odinstalace pokračuje bez jejich změny.

Po úspěšné instalaci vyberte Classic, Liquid Glass nebo Ribbon a zapněte či vypněte počasí. Ribbon počasí nepodporuje; Liquid Glass používá stručný formát. Město se odhaduje podle připojení a lze je změnit v Home.

No-root s Developer Mode nabízí automatické prodloužení; nadále sledujte oficiální časovač. U nových instalací No-root přes stávající root SSH se karta Developer Mode nezobrazuje. Root umožňuje přes Homebrew Channel blokovat aktualizace firmwaru LG včetně bezpečnostních; je nutný skutečný restart přes Homebrew Channel. Aktualizace CYTV jsou samostatné.

Ponechat aktuální nastavení přeskočí přizpůsobení. Přepínač zobrazuje aktuální stav funkce režimu. Nezměněná nastavení zůstanou zachována. Přeinstalace Root nadále odstraní nastavení CYTV podle popisu výše. Ověřte vzhled na TV a nepotvrzené volby v Home před opakováním.

## Aktualizace na televizoru s rootem

Pokud v režimu Root vidíte jen **Aktualizace softwaru → Obnovení**, můžete zkontrolovat stav a dostupné možnosti obnovení. Aktualizace z televizoru není k dispozici.

Pokud je nastaven System Updater s vlastní aktualizací, použijte **Aktualizace softwaru → Otevřít centrum aktualizací → Aktualizovat vše** pro Root nebo No-root na televizoru s rootem. Nechte televizor zapnutý až do dokončení. Chcete-li opravit pouze aktualizátor, otevřete Home a vyberte **Aktualizace softwaru → Otevřít centrum aktualizací → Obnovení → Přeinstalovat System Updater**; Home a nastavení zůstanou zachovány. No-root bez rootu nadále používá instalaci z počítače. Pro aktualizaci No-root s motivem Ribbon použijte tuto úplnou aktualizaci nebo instalační program v počítači. Starší samostatný Home Updater může oznámit, že podepsaná aktualizace není dostupná.

- Pokud instalátor zobrazil **Root (experimentální)**, přeskočte aktualizace z televizoru i nastavení nástroje System Updater. Pro přechod na novou verzi je třeba Root přeinstalovat z počítače. Volbu **Přeinstalovat Root?** potvrďte pouze v případě, že souhlasíte se smazáním nastavení CYTV.
- U standardní instalace Root zvolte **Aktualizovat vše** pouze tehdy, když je tlačítko aktivní a v seznamu je položka **Běhové prostředí ovládání Home**.
- Starší samostatný **Root Updater** aktualizuje pouze Home. Pro úplnou aktualizaci standardní instalace Root [nejprve nastavte System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer) a poté zvolte **Aktualizovat Root z tohoto počítače**.
- V aktuálním instalačním programu použijte uložené připojení Root. Chcete-li zachovat nastavení, zvolte aktualizaci místo přeinstalace. Čekající žádost o odebrání zrušte pouze tehdy, chcete-li zachovat Home.

Pokud si nejste jisti typem instalace, aktualizace není dostupná nebo čekáte na dokončení obnovy, nepokračujte. Na počítači zvolte **Údržba → Zkontrolovat stav televizoru** a použijte uložené připojení.

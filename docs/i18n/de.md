# Clean Your TV — Benutzeranleitung

Clean Your TV ist Ihr persönlicher Startbildschirm für LG webOS: Ihre Apps in Ihrer Reihenfolge, ohne Werbereihen in diesem Menü. Installieren Sie es mit einem Computer oder Android-Smartphone; danach kann der Computer ausgeschaltet bleiben.

## 1. Installer herunterladen

Klicken Sie auf das Bild für Ihr Gerät. Die Schaltflächen laden die neueste veröffentlichte Ausgabe herunter. Beim Mac wählen Sie Apple Silicon (M1 oder neuer) oder Intel; nachsehen unter Apple-Menü → Über diesen Mac.

[![Herunterladen — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Herunterladen — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Herunterladen — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Herunterladen — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Herunterladen — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup erfordert webOS 4.0 oder neuer. Verwenden Sie bei älteren Versionen das Installationsprogramm auf dem Computer.

Wenn [Homebrew Channel](../../README.md#install-with-homebrew-channel) beide Installer anzeigt, wählen Sie **CYTV Root Setup** nur auf einem Fernseher mit Root-Zugriff. Öffnen Sie im Developer Mode ohne Root **CYTV No-root Setup**. Bestätigen Sie den Katalog. Folgen Sie bei einer Neuinstallation der Liste in Setup. Installieren Sie CYTV Home, dann CYTV Overlay, falls aufgeführt, und zuletzt CYTV Helper. Öffnen Sie Setup nach jeder Installation erneut. Öffnen Sie bei 3/3 (2/2 ohne Overlay) den Helper und bestätigen Sie die LG-Kopplung.

Fehlt von den drei Komponenten nur Overlay und bietet Setup die Installation an, installieren Sie Overlay aus demselben Katalog. Bei einer bestehenden Installation mit zwei Komponenten behalten Sie Home und Helper. Fügen Sie Overlay nicht manuell hinzu. Wenn Setup einen Umstieg anbietet, prüfen Sie anhand der Hinweise am Computer, ob er möglich ist.

Falls Setup den Status des bisherigen Helpers nicht prüfen kann, vergewissern Sie sich, dass er gestoppt ist, und wählen Sie **Check again**.

Zeigt **CYTV Root Setup** bei der ersten Prüfung „**Homebrew-Zugriff verweigert**“ an, hat die Paketinstallation noch nicht begonnen. Aktualisieren Sie unter webOS 11 oder neuer bei Bedarf Homebrew Channel auf Version 0.8.0 oder neuer. Wählen Sie in Root Setup die Option **Status überprüfen**. Wird der Zugriff weiterhin verweigert, verwenden Sie das Installationsprogramm für Computer oder Android.

Wenn die Installation in **CYTV Root Setup** abbricht, öffnen Sie die App erneut und wählen Sie **Status überprüfen**. Wählen Sie **Ursprünglichen Vorgang fortsetzen**, falls diese Option erscheint, statt die Installation neu zu starten.

<a id="edition-wählen"></a>

<a id="voraussetzungen"></a>

## 2. Edition wählen

Schalten Sie den TV ein und verbinden Sie ihn und Ihren Computer oder Ihr Smartphone mit demselben Heimnetz. Erlauben Sie CYTV bei Nachfrage den Zugriff auf das lokale Netzwerk.

- **No-root** — wenn kein Root-Zugang vorhanden ist. Richten Sie Developer Mode wie unten beschrieben ein.
- **Root** — wenn Root-Zugang per SSH bereits vorhanden ist. Der Installer richtet keinen Root-Zugang ein. Aktivieren Sie auf diesem TV keinen Developer Mode; behalten Sie SSH-Zugang und Wiederherstellungsdaten.

Wählen Sie Root. Das Installationsprogramm wählt automatisch das passende Paket aus. Wenn automatische Updates nicht verfügbar sind, lesen Sie vor der Bestätigung die Hinweise.

Wenn der Installer **No-root** anbietet, können Sie über Ihre vorhandene Root-SSH-Verbindung fortfahren. Developer Mode ist dafür nicht erforderlich.

[Ausführliche Installation](../INSTALL.md) · [Kompatibilität](../COMPATIBILITY.md)

### Developer Mode einrichten (No-root)

Mit Developer Mode kann CYTV Apps auf einem TV ohne Root installieren.

1. Öffnen Sie am TV LG Apps, suchen Sie nach Developer Mode und installieren Sie die App.
2. Öffnen Sie Developer Mode und melden Sie sich mit Ihrem LG Developer-Konto an. Erstellen Sie bei Bedarf ein Konto unter [LG Developer](https://webostv.developer.lge.com).
3. Schalten Sie Dev Mode Status ein. Der TV startet neu. Öffnen Sie danach Developer Mode erneut.
4. Schalten Sie Key Server ein und lassen Sie Developer Mode geöffnet. Tragen Sie die dort angezeigte IP Address als TV-Adresse in CYTV ein.
5. Geben Sie die Passphrase ein: die sechs Zeichen, die Developer Mode am TV anzeigt. Beachten Sie Groß- und Kleinschreibung.

Verwenden Sie den Code vom TV, nicht das Passwort Ihres LG-Kontos. Wird kein Code angezeigt, schalten Sie Key Server ein.

Die Kopplung ist ein eigener Schritt: Bestätigen Sie CYTV mit der Fernbedienung, wenn der TV danach fragt. Wenn der TV die Anfrage ablehnt, bestätigen Sie in CYTV einen neuen Versuch mit demselben TV.

Wenn der TV die Verbindung zur Fernsteuerung ablehnt, lassen Sie ihn eingeschaltet und prüfen Sie vom Computer aus den Zugriff auf TCP-Port 3001. Wählen Sie dann im Desktop-Installationsprogramm **Erneut versuchen**.

Wenn sich die HDMI-Eingänge bei der ersten No-root-Einrichtung nicht lesen lassen, können Sie nach dem Hinweis mit den gefundenen Apps fortfahren.

Halten Sie Developer Mode aktiv: Öffnen Sie die App vor Ablauf des Timers und drücken Sie bei bestehender Internetverbindung EXTEND. Nach Ablauf kann LG diese Apps entfernen.

<a id="installation-und-sprache"></a>

## 3. Installer öffnen

- **Windows x64:** `cytv-windows-x64-desktop.zip` herunterladen, im Explorer **Alle extrahieren** wählen und `cytv-desktop/cytv-desktop.exe` öffnen. Den Ordner `_internal` daneben behalten.
- **macOS 13+:** `cytv-macos-arm64.zip` für Apple Silicon oder `cytv-macos-x64.zip` für Intel entpacken. `cytv.app` nach Programme verschieben und öffnen; Zugriff auf das lokale Netzwerk erlauben. Bei einer Sperre für einen vertrauenswürdigen Projekt-Download Datenschutz & Sicherheit → Dennoch öffnen verwenden. Gatekeeper nicht abschalten.
- **Linux x64:** Unter Ubuntu 22.04+, Debian 12+ oder Mint 21+ `cytv-linux-x64.deb` mit der grafischen Paketverwaltung installieren, dann Clean Your TV im Anwendungsmenü öffnen. Für Bibliotheken kann Internet nötig sein. Linux ARM wird nicht angeboten.

**Android ARM64:** Sie benötigen ein 64-Bit-ARM-Smartphone mit Android 7+ und WebView/Chrome 108+. Öffnen Sie die APK und erlauben Sie bei Nachfrage die Installation aus dieser Quelle. Öffnen Sie CYTV; die Sprachauswahl ist oben rechts. Aktualisieren Sie ohne Deinstallation oder Datenlöschung.

Der Desktop-Assistent verwendet zunächst die Systemsprache und speichert eine ausdrückliche Auswahl. Am Fernseher unter **Einstellungen → Sprache** die gewünschte Sprache oder die automatische Systemauswahl wählen. Die Spracheinstellungen von Installer und Fernseher sind unabhängig. Alle Sprachcodes stehen im [Sprachverzeichnis](../LANGUAGES.md).

## 4. Auf dem Fernseher installieren

1. Wählen Sie am Computer **Meinen Fernseher einrichten** und anschließend Ihren Fernseher aus der Liste. Fehlt er, geben Sie seine IP-Adresse ein oder wählen Sie **Erweiterte Suche**, dann Ihr Heimnetzwerk und **Dieses Netzwerk durchsuchen**. Die Suche kontaktiert auch andere Geräte im ausgewählten Netzwerk. Unter Android suchen Sie im Heimnetz nach Ihrem Fernseher und wählen ihn aus. Sie können auch seine IP-Adresse eingeben.
2. Wählen Sie **No-root** oder **Root** und prüfen Sie vor dem Fortfahren den gewählten TV. Folgen Sie bei No-root der Anleitung für den Developer Mode oder überspringen Sie diese, wenn der Fernseher bereits vorbereitet ist.
3. No-root: Geben Sie den Code aus Developer Mode ein und bestätigen Sie die Anfrage am TV. Root: Verwenden Sie Ihren SSH-Zugang. Bestätigen Sie eine neue SSH-Identität nur für Ihren eigenen TV im vertrauenswürdigen Netz. Bei einem geänderten gespeicherten Schlüssel stoppen und die Ursache klären.
4. Folgen Sie dem Assistenten. Lassen Sie TV und CYTV eingeschaltet und wechseln Sie bis zum Abschluss nicht das Netzwerk. Beenden Sie die Android-App nicht zwangsweise.

Der Link mit dem Stern im Ergebnisfenster öffnet das Projekt auf GitHub. Du kannst das Installationsprogramm auch schließen, ohne den Link zu öffnen.

**Wartung → Nur Speicher prüfen**. Gekoppelten No-root-TV auswählen (Developer Mode). Nur Schätzwerte. Es werden keine Pakete gesendet.

Für Home und Helper siehst du eine gemeinsame Speicherabschätzung. Die Option 1080p gibt es nur bei Installern mit einem separaten Bildschirmschonerpaket.

Wenn bei der ersten No-root-Installation im Developer Mode der Platz für das vollständige Paket fehlt, kann CYTV zwei Speicherberechnungen anzeigen. Bestätigen Sie nur, wenn Sie 1080p-Videos und Standbilder ohne die mitgelieferten 4K-Videos wünschen. Enter bricht ab. Behalten Sie bei einer Unterbrechung die gespeicherte Verbindung und die Wiederherstellungsdaten. Der Abschluss erfordert die Prüfung aller Pakete. Nach einer Unterbrechung kann eine separate Deinstallation nötig sein. Nur bestätigte Pakete dieser Installation können entfernt werden.

Wenn 1080p nicht verfügbar ist, lies den Grund unter der Speicherabschätzung. Kann die Prüfung eine Erstinstallation nicht bestätigen, lass die Dateien auf dem Fernseher und teile den Diagnosebericht.

Wenn das Laden der Symbole am Computer lange dauert, wählen Sie „Restliche Symbole überspringen“.

Wähle im Desktop-Installationsprogramm nach erfolgreicher Verbindungsprüfung **Einrichtung fortsetzen**, um dieselbe TV-Verbindung und Edition zu behalten. Der Assistent erklärt den Zustand einer früheren Installation; technische Ergebnisse stehen unter **Details**. Falls eine frühere Aktion Wiederherstellung erfordert, nutze zuerst die angebotene Wiederherstellung. Vor Änderungen prüft die Einrichtung installierte Versionen und fragt nach Bestätigung. Gespeicherte Neustartanforderungen werden erneut geprüft; der Assistent fordert einen Neustart nur an, wenn die aktuelle Bereinigung ihn benötigt.

Wenn der Installer anbietet, die aktuelle Home-Integration zu ersetzen, bestätigen Sie nur, wenn Sie LG Home wiederherstellen und die Root-Installation fortsetzen möchten. Wenn Sie ablehnen, bleibt das aktuelle Home aktiv.

Bei der Root-Einrichtung verwendet der Installer bei Bedarf automatisch geprüften internen Zwischenspeicher; ein USB-Laufwerk ist nicht erforderlich, und wenn die Speicherprüfung fehlschlägt, behalten Sie die Wiederherstellungsdaten und speichern Sie einen Diagnosebericht.

<a id="unveröffentlichter-kandidat-root-über-homebrew-einrichten"></a>

### Wenn CYTV Installer auf dem Fernseher bereits geöffnet ist

Wählen Sie **Installieren und aktivieren** und bestätigen Sie einmal. Der Installer richtet Root Home, Root Updater und System Updater gemeinsam ein. Die Home-Taste öffnet dann Root Home, sofern der Not-Aus nicht aktiv ist. Verweist der Installer für Root auf einen Computer, setzen Sie die Einrichtung dort fort. Wird No-root angeboten, verwenden Sie den Installer auf einem Computer oder Android-Gerät.

Wenn Sie in No-root oder in der Standardausgabe von Root Home das Design Ribbon wählen, sehen Sie beim Start Ihr Hintergrundbild und die Karten. Drücken Sie in einer Vollbild-App oder am HDMI-Eingang Home, um die Karten einzublenden. Mit Zurück kehren Sie zum selben Bildschirm zurück. Um eine Karte direkt in der Leiste zu verschieben, halten Sie auf der Karte OK gedrückt, bis die Pfeile erscheinen. Lassen Sie OK los und verschieben Sie die Karte mit der linken oder rechten Pfeiltaste. Drücken Sie OK zum Speichern oder Zurück zum Abbrechen.

Nach der Installation öffnet Root Home **Fernseher einrichten**. Wähle unter **Designs** ein integriertes Design. Öffne **LG-Einstellungen ändern**, markiere die gewünschten Optionen für Werbung oder Empfehlungen und wähle **Ausgewählte Einstellungen anwenden**. Prüfe das Ergebnis jeder Option. Um gespeicherte ursprüngliche Werte wiederherzustellen, markiere die Optionen und wähle **Ausgewählte Einstellungen wiederherstellen**. Mit **Home öffnen** gelangst du zum Startbildschirm. Du kannst das Menü später unter **Einstellungen → Erweitert → Fernseher einrichten** erneut öffnen.

Wenn der Installer ein Problem meldet, folge der Anweisung auf dem Bildschirm. Über die Schaltfläche zum Speichern des Diagnoseberichts bleibt eine Kopie auf diesem Fernseher. Öffne den gespeicherten Bericht im Installer oder in der Wiederherstellung der Kachel, um ihn zu lesen oder den QR-Code mit deinem Telefon zu scannen. Die Liste zeigt abgeschlossene Prüfungen, den aktuellen Schritt und mögliche Fehler. Scanne den QR-Code, lade den JSON-Bericht herunter oder öffne den ausgefüllten GitHub-Entwurf. Beschreibe das Problem vor dem Absenden.

Wenn Sie nur CYTV Root Setup löschen, läuft Root Home weiter. Behalten Sie das Installationsprogramm für die Wiederherstellung und die vollständige Deinstallation am Fernseher.

Zum Entfernen am Fernseher öffnen Sie in Root Home **Einstellungen → Erweitert → Clean Your TV wiederherstellen** und bestätigen Sie die vollständige Deinstallation. Wenn ein vollständiger Neustart erforderlich ist, starten Sie den Fernseher neu, öffnen Sie Clean Your TV erneut und setzen Sie den Vorgang fort. Nach der Prüfung können Sie auch die Installer-Kachel vom Ergebnisbildschirm aus entfernen.

### Home Chooser (optional, Root)

Falls das TV-Installationsprogramm Home Chooser benötigt, installieren und öffnen Sie ihn vor der Installation von Home. Steuert Clean Your TV bereits die Home-Taste, stellen Sie dort zuerst LG Home wieder her. Wählen Sie anschließend den Launcher in Home Chooser.

Ist Home Chooser installiert, überlässt **CYTV Root Setup** ihm die Steuerung der Home-Taste. Wähle vor der Installation LG Home in Home Chooser und kehre zum Setup zurück. Wähle nach der Installation Clean Your TV Home in Home Chooser. Andernfalls übernimmt **Clean Your TV** diese Aufgabe.

**Computer oder Android**

Ist [Home Chooser](https://github.com/webosbrew/home-chooser) über Homebrew Channel installiert, zeigt die Root-Einrichtung einen zusätzlichen Schritt: **Wie soll die Home-Taste funktionieren?** Ohne Home Chooser erscheint dieser Schritt nicht.

Bei der Standardinstallation von Root am Computer wird in beiden Modi Overlay für Ribbon installiert. Wenn Clean Your TV die Home-Taste steuert, wählen Sie Ribbon in den Einstellungen. Dafür benötigen Sie keinen Home Chooser.

- **CYTV ersetzt Home** (Standard): Clean Your TV steuert die Home-Taste mit **Home ändern**.
- **Home Chooser ersetzt Home**: Home Chooser verwaltet die Home-Taste, und **Home ändern** bleibt aus.

Öffnen Sie Home Chooser nach dessen Installation einmal. Vor der Installation von Clean Your TV muss in Home Chooser **LG Home** ausgewählt sein; sonst wartet die Einrichtung, bis Sie es auswählen. Öffnen Sie nach der Installation Home Chooser und wählen Sie **Clean Your TV Home**.

Das Installationsprogramm auf dem Computer prüft Ihre Auswahl automatisch. Wählen Sie **Später**, um die Einrichtung ohne Test der Home-Taste abzuschließen. In diesem Modus ist der Schalter **Clean Your TV mit der Home-Taste öffnen** in den Einstellungen ausgeblendet.

**Wählen Sie vor dem Entfernen von Clean Your TV zuerst LG Home in Home Chooser aus.**

## 5. Fernbedienung prüfen

1. Öffnen Sie eine andere TV-App und drücken Sie kurz **Home**. Clean Your TV sollte erscheinen. Geben Sie im Assistenten Ihre Beobachtung an; überspringen Sie den Test, wenn Sie ihn nicht durchgeführt haben.
2. Prüfen Sie Pfeile, OK, Zurück, Lautstärke und Ton.

<a id="bedienung-und-wiederherstellung"></a>

## 6. Bedienung und Wiederherstellung

Falls nach der No-root-Wiederherstellung noch Updates und Rollback eingerichtet werden müssen, führen Sie `cytv enable-system-updates` am Computer aus. Wählen Sie dieselbe gespeicherte Root-SSH-Verbindung und bestätigen Sie. Installieren Sie Home nicht erneut.

Wenn Sie das Entfernen eines eigenen Hintergrunds bestätigen, wird die zugehörige Datei auch aus der Hintergrundbibliothek des Fernsehers gelöscht.

Prüfen Sie bei der Wiederherstellung das Ziel der Home-Taste, den Paketnachweis und den offenen Schritt einzeln. Fehlt eine Prüfung, behalten Sie die gespeicherte Verbindung und folgen Sie dem angezeigten nächsten Schritt. Der Diagnosebericht enthält dieselben Angaben.

Im Home-Raster bewegt das Rad der Magic Remote die Auswahl zeilenweise. Wenn das Scrollen endet, zeigen Sie auf eine sichtbare Kachel, um die nächste Radbewegung in deren Zeile zu beginnen; Zeigen allein scrollt nicht. In Ribbon bewegt das Rad die Auswahl entlang der Leiste.

Wenn der Fernseher den abgeschlossenen Root-Auftrag nicht zuordnen kann, beenden Sie die Einrichtung. Öffnen Sie bei einer früheren unvollständigen Installation die Wiederherstellungsoptionen der gespeicherten TV-Verbindung.

Führen Sie `cytv status --read-only` mit der gespeicherten Verbindung aus. Geben Sie bei Bedarf das SSH-Passwort ein. Profil und Wiederherstellungsdaten bleiben unverändert. Wählen Sie, falls angeboten, den Abschluss mit LG Home, um die Home-Steuerung ausgeschaltet zu lassen. Andernfalls behalten Sie die Daten und wiederholen die Installation nicht.

Um die Startumgebung der vorhandenen Root-Installation zu migrieren, schalten Sie **Change Home** aus und führen Sie `cytv migrate-root-startup --edition root` über die gespeicherte Root-SSH-Verbindung aus. App und Einstellungen bleiben erhalten. Hat eine frühere Deinstallation die Installation bereits verändert, stoppt die Migration. Schalten Sie anschließend Change Home ein und wählen Sie die Startquellen in den Home-Einstellungen.

Wählen Sie unter **+ / App hinzufügen** einen HDMI-Eingang aus, um ihn anzuheften. Mit OK wechseln Sie zum Eingang. Halten Sie OK gedrückt, um die Kachel zu verschieben oder auszublenden.

Drücken Sie unter **+ / App hinzufügen** in der Liste ←, um zu den Filtern zu gelangen. Wählen Sie mit ← oder → **Alle**, **Ausgeblendet** oder **HDMI-Eingänge**. Mit ↓ kehren Sie zur Liste zurück. Für mehrere Kacheln drücken Sie in einer Zeile →, wählen **Mehrere auswählen** und markieren die Einträge mit OK. Die Auswahl bleibt beim Filterwechsel erhalten. Drücken Sie → und bestätigen Sie **Hinzufügen (N)**. Zurück bricht die Auswahl ab.

Meldet der Fernseher in der Root-Edition eine angeschlossene Quelle ohne Bild, erscheint **Kein Signal**. Mit OK können Sie weiterhin zum Eingang wechseln.

Pfeile wählen eine Kachel, OK öffnet sie; OK gedrückt halten zum Verschieben. Kurzes Zurück behält Navigation und Beendigungsdialog der App bei. Kurzes Home öffnet bei aktiver Home-Steuerung den Launcher.

Öffnen Sie **Home-Einstellungen → Kacheln und Raster → Kacheln bearbeiten**, um Kacheln mit kurzen Tastendrücken zu bearbeiten. Nehmen Sie die Kachel mit OK auf, verschieben Sie sie mit den Pfeiltasten und legen Sie sie mit OK ab. Zurück bricht das Verschieben ab oder beendet die Bearbeitung.

Wenn die Verbindung zur Fernbedienung kurzzeitig abbricht, lassen Sie die Home-Steuerung eingeschaltet. Sie wird fortgesetzt, sobald der Fernseher die Fernbedienung wieder erkennt.

**Home innerhalb von zwei Sekunden dreimal kurz drücken**, dazwischen loslassen. Dies stellt LG Home wieder her und stoppt die Steuerung, ohne Einstellungen zurückzusetzen.

No-root: Öffnen Sie zum Neustart der Home-Steuerung Home Helper, wählen Sie Helper starten und bestätigen Sie. Ihre gespeicherte Home-Auswahl bleibt erhalten. Root: **Home ändern** in den Home-Einstellungen einschalten, um fortzufahren. **LG Home einmal öffnen** öffnet LG Home einmalig, ohne das Home-Ziel zu ändern. Für LG Home als dauerhaftes Ziel **Home ändern** ausschalten. Beide Steuerungen nie gleichzeitig betreiben. Bei wiederholtem Fehler LG Home aktiv lassen. Zeigt der Fernseher **LG Home wiederherstellen**, legt diese Aktion LG Home als Standard fest.

Wenn Home Helper angehalten ist, können Sie auch in den Einstellungen für den Home-Bildschirm oder den Bildschirmschoner **Helper starten** wählen. Das Fenster prüft, ob Helper läuft. Der Status der Home-Tastensteuerung kann noch fehlen.

Auf Fernsehern, auf denen LG Home als Leiste erscheint, kann das Ein- oder Ausschalten von **Change Home** in Root die TV-Oberfläche kurz neu starten. Öffnen Sie nach einem Neustart oder Fehler Clean Your TV und schalten Sie **Change Home** erneut ein. LG Home bleibt verfügbar.

Um nach einem Rollback von Home Speicherplatz freizugeben, öffne **Einstellungen → Designs**. Wähle beim nicht verfügbaren heruntergeladenen Design **Entfernen** und bestätige.

## Brauchen Sie Hilfe?

Drücken Sie im Installationsprogramm auf dem Computer **Strg+F** (Mac **⌘F**), um in den Details nach einem Wort oder Fehlercode zu suchen. Mit Enter springen Sie zum nächsten Treffer, mit Umschalt+Enter zum vorherigen. Esc leert die Suche.

Falls die erste Anmeldung im Developer Mode beim Entfernen von No-root unterbrochen wurde, öffnen Sie auf demselben Computer die Wiederherstellungsoptionen für den gespeicherten Fernseher. Aktivieren Sie bei Aufforderung Key Server und geben Sie den aktuell angezeigten TV-Code ein. Prüfen Sie bei `ssh-key-file` den Zugriff auf den ursprünglichen lokalen Schlüssel und behalten Sie das Profil.

Wenn die No-root-Einrichtung mit einer Ribbon-Warnung stoppt, behalten Sie die aktuelle Einrichtung bei oder verwenden Sie ein Installationsprogramm mit einer neueren Home-Version. Um dieselbe Version erneut zu installieren, müssen Sie CYTV zuerst vollständig deinstallieren. Dabei gehen Ihre CYTV-Einstellungen und die Kopplung verloren.

Halten Sie bei `ssh-identity-changed` an und überprüfen Sie den SSH-Schlüssel des Fernsehers. [Wiederherstellung bei geändertem SSH-Schlüssel](../RECOVERY.md#ssh-identity-changed)

Wenn Sie Ihren No-root-Fernseher auf die Werkseinstellungen zurückgesetzt haben, wählen Sie bei geändertem Schlüssel **Nach dem Werksreset erneut verbinden**. Folgen Sie den Schritten in Ihrem vertrauenswürdigen Heimnetz. Das alte Profil und der Deinstallationseintrag bleiben erhalten.

Ist die Installation am Computer noch offen, wählen Sie im Ergebnis **Wiederherstellungsoptionen prüfen** und bei **Wiederherstellungsoptionen prüfen?** die Schaltfläche **Weiter**. Der Assistent verwendet dieselbe gespeicherte TV-Verbindung. Ist bei No-root das Paketergebnis unklar, wählen Sie zuerst **TV-Status prüfen**, sofern die Schaltfläche angeboten wird. Bestätigen Sie angebotene Änderungen separat. Bleibt die Einrichtung blockiert, behalten Sie die gespeicherte Verbindung und die Wiederherstellungsdaten.

Meldet das No-root-Installationsprogramm, dass der Fernseher im Standby ist, schalten Sie ihn mit der Fernbedienung ein und warten Sie auf den Startbildschirm. Wählen Sie **Wiederherstellungsoptionen prüfen** und bestätigen Sie gegebenenfalls **No-root-Einrichtung abschließen?**. Die installierten Pakete werden weiterverwendet.

Wenn No-root **Speicherprüfung wiederholen** anbietet, wähle die Schaltfläche, um denselben Fernseher ohne Änderungen erneut zu prüfen. Bestätige die Installation nach erfolgreicher Prüfung separat. Bei einem offenen Vorgang wähle **Wiederherstellungsoptionen prüfen**.

Wählen Sie in der Home-Tastendiagnose für No-root auf dem Computer oder unter Android den normalen Druck auf Home oder eine bestimmte Situation: Home beim Fernsehen, Zurück beim Verlassen einer App, den ersten Druck auf Home nach Standby oder Ton bei Home im Vollbild. Bereiten Sie den Ausgangsbildschirm vor und benutzen Sie die Fernbedienung erst nach der Aufforderung. Geben Sie an, was Sie gesehen und gehört haben, und speichern Sie den Bericht.

Wenn das Desktop-Installationsprogramm die Pakete geprüft hat, die Home-Taste aber Clean Your TV nicht öffnet, wählen Sie auf der Ergebnisseite bei No-root **Home-Taste diagnostizieren** und bei Root **TV-Status prüfen**. Bei No-root wird das bereits erfasste Ergebnis angezeigt. Den Bericht können Sie über **Diagnosebericht speichern** sichern.

Sichern Sie den Bericht am Computer mit **Diagnosebericht speichern…** auf der Ergebnisseite. Wenn Sie Hilfe brauchen, wählen Sie **Problem melden**, prüfen den Entwurf und wählen **Entwurf kopieren** und **Meldeformular öffnen**. Fügen Sie den Entwurf in das Feld **What is visible now?** ein. Hängen Sie unter **Saved diagnostic report** die gespeicherte JSON-Datei an, falls vorhanden.

Geben Sie bei einer Hilfsanfrage den Vorgang, die Phase und die letzte bestandene Prüfung von der Ergebnisseite an. Wenn Sie nach einem abgebrochenen Setup Doctor ausgeführt haben, sehen Sie dort das Ergebnis dieser Prüfung. Der Entwurf führt den früheren Installationsfehler getrennt auf.

Lehnt der Fernseher bei der [WAM-Bereinigung](../WAM-CLEANUP.md) mit Root `codecache` ab, können Sie auf Nachfrage separat bestätigen, dass nur `cache` geleert wird. Die Vorgabe ist **Nein**. Prüfen Sie vor der erneuten Installation den freien Platz in `/var/lib`.

**No-root · Wiederherstellung der Quelle nicht bestätigt**

Der Fernseher führt die entfernte App Clean Your TV noch als Quelle auf. Wähle mit der Fernbedienung einen angeschlossenen HDMI-Eingang oder Live-TV und versuche erneut, zu LG Home zurückzukehren.

[Problem melden](../FEEDBACK.md) · [Wiederherstellung — Englisch](../RECOVERY.md) · [Aktualisieren oder entfernen — Englisch](../MAINTENANCE.md) · [Andere Sprachen](../LANGUAGES.md)

### Einfache Entfernung

Nach einer unterbrochenen Root Beta-Installation behalten Sie die gespeicherte Root-Verbindung und wählen für denselben Fernseher No-root über Root SSH. Bei erkannter Unterbrechung wählt der Installer die Wiederherstellung automatisch. Sichern Sie Ihre Einstellungen vor der Bestätigung der Entfernung. Wählen Sie nach einem angeforderten Neustart dieselbe Verbindung. Der Installer entfernt geprüfte IPK-Dateien automatisch.

Unter Wartung **Clean Your TV deinstallieren** mit derselben gespeicherten TV-Verbindung wählen. Einmal bestätigen. Vorhandene bekannte Projekt-Apps und Dateien werden entfernt, fehlende übersprungen, auch nach einer Teilinstallation.

Wenn die Root-Einrichtung die Wiederherstellung einer früheren No-root-Entfernung anzeigt und Developer Mode per SSH nicht mehr erreichbar ist, wählen Sie **Clean Your TV deinstallieren** mit der gespeicherten Root-Verbindung und bestätigen Sie die vollständige Entfernung. Starten Sie die Root-Einrichtung nach bestätigter Entfernung separat.

Wenn aufgefordert, den TV vom Strom trennen, wieder anschließen, auf das Netzwerk warten. Standby oder Quick Start ist kein vollständiger Neustart; CYTV startet den TV nicht automatisch neu. Wenn die Bereinigung Root-Zugriff erfordert, verwenden Sie den vorhandenen Root-Zugang zu demselben TV. Ohne diesen Zugang bleibt die Bereinigung unvollständig. Wenn der TV beschäftigt ist, warten Sie und versuchen Sie es erneut. Erfolg erscheint erst nach bestätigter abschließender Bereinigung. Schlüssel und Originalberichte behalten. Notfallsteuerung und Zustimmung zum Teilen gelten weiter.

Wenn das Installationsprogramm am Computer auf den TV wartet, wählen Sie **Entfernung fortsetzen**, sobald die Schaltfläche erscheint. Mit **Abbrechen** beenden Sie das Warten und mit **Erneut versuchen** prüfen Sie die Verbindung manuell.

Wenn bei der Entfernung **Zu LG Home zurückkehren** angezeigt wird, wählen Sie diese Option. Nach bestätigter Wiederherstellung wählen Sie **Entfernung fortsetzen**. Wenn Sie direkt über die Wartung zu LG Home zurückkehren, bleiben die Apps installiert.

Wenn der No-root-Installer auf dem Computer bei diesem Schritt eine erneute Kopplung anbietet, fahren Sie fort und bestätigen Sie die CYTV-Anfrage am Fernseher mit der Fernbedienung.

Wenn der Installer die Entfernung, die abschließende Bereinigung, die TV-Steuerung oder das Ergebnis des Paketvorgangs nicht bestätigen kann oder geänderte Projektpfade meldet, wählen Sie **Wiederherstellungsoptionen prüfen** mit der ursprünglichen gespeicherten Verbindung. Bestätigen Sie die Fortsetzung separat, wenn der Installer sie anbietet. Wenn bei der Wiederherstellung einer No-root-Installation **TV-Status prüfen** angeboten wird, wählen Sie diese Option und behalten Sie die Wiederherstellungsdaten.

Kann der Installer den angeforderten vollständigen Neustart nicht bestätigen, speichern Sie den Diagnosebericht und hängen Sie ihn an. Behalten Sie die gespeicherte Verbindung und Wiederherstellungsdaten. Wiederholen Sie die Stromunterbrechung nicht ständig und löschen Sie den unvollständigen Vorgang nicht manuell.

Sobald am Computer **Entfernung von Clean Your TV ist bestätigt.** angezeigt wird, wählen Sie **Schließen**. Mit **Meinen Fernseher einrichten** können Sie die Einrichtung am selben Fernseher mit derselben Verbindung und Edition neu starten.

Wenn die Root-Einrichtung nach dem Entfernen abbricht, wählen Sie für dieselbe gespeicherte Verbindung **Wiederherstellungsoptionen prüfen**. Bestätigen Sie das vollständige Entfernen beider Editionen nur, wenn Sie neu beginnen möchten. Warten Sie auf die Bestätigung, bevor Sie die Einrichtung erneut starten.

**Root neu installieren:** Wählen Sie mit der gespeicherten Verbindung **Meinen Fernseher einrichten → Root** und bestätigen Sie **Root neu installieren?**. Der Installer stellt LG Home wieder her und entfernt Clean Your TV samt Updatern, Home Helper und gespeicherten Einstellungen vollständig. Nach verifizierter Entfernung installiert und aktiviert er die enthaltenen Pakete und die Root-Laufzeit. Andere TV-Apps und bestehender Root-/SSH-Zugriff bleiben erhalten.

Bricht die SSH-Verbindung beim Entfernen ab, lassen Sie das Installationsprogramm auf dem Computer geöffnet. Es versucht, die Verbindung zu demselben Fernseher wiederherzustellen, und prüft, was noch entfernt werden muss. Nach bestätigter Entfernung läuft die Neuinstallation automatisch weiter.

Wenn das Installationsprogramm die Entfernung weiterhin nicht bestätigen kann, halten Sie an. Behalten Sie die gespeicherte Verbindung und die Wiederherstellungsdaten. Mit **Wiederherstellungsoptionen prüfen** können Sie den nächsten Schritt prüfen, bevor Sie die weitere Entfernung bestätigen. Mit **Root-Neuinstallation fortsetzen** kann derselbe Installer die Entfernung sofort fortsetzen. Nach bestätigter Entfernung wählen Sie **Root-Installation fortsetzen**. **Clean Your TV deinstallieren** allein startet keine neue Installation. Beim erneuten Installieren von Root ist Ihre bisherige Wahl für die Home-Taste vorausgewählt.

Wenn Sie zuerst LG Home wiederherstellen sollen, wählen Sie mit derselben Root-Verbindung **Wartung → Zu LG Home zurückkehren**. Warten Sie auf die Bestätigung und starten Sie die Einrichtung erneut.

Wenn der Assistent bei der Bereinigung einen vollständigen Neustart verlangt, trennen Sie den Fernseher vom Strom, schließen Sie ihn wieder an und schalten Sie ihn ein. Wählen Sie nach dem Start **Ich habe den TV neu gestartet — prüfen und fortfahren**.

### LG-Einstellungen ändern und Root-Rollback abschließen

Öffnen Sie im Desktop-Installer **Wartung → Erweitert → LG-Einstellungen anpassen (Debloat)** mit der gespeicherten TV-Verbindung. Wählen Sie die gewünschten Einstellungen aus, klicken Sie auf **Ausgewählte Einstellungen anwenden** und prüfen Sie die Ergebnisse. Ist ein früherer Vorgang offen, wählen Sie zuerst **Wiederherstellungsoptionen prüfen** mit dessen ursprünglicher gespeicherter Verbindung.

- [Unterbrochene Root-Einrichtung auf dem LG C3 fortsetzen](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Verwende das Desktop-Installationsprogramm, mit dem du die Einrichtung begonnen hast.
- [Unterbrochenes Root-Update](../RECOVERY.md#interrupted-standalone-root-update)
- [Unterbrochenes Rollback nach der Wiederherstellung am Computer](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="optionales-python-für-root-in-v110"></a>
<a id="lg-firmware-sperre-in-120"></a>
<a id="neu-in-130-geführte-desktop-wiederherstellung"></a>
<a id="neu-in-130--12"></a>
<a id="unveröffentlichter-kandidat-hdmi-ton-wiederherstellen-root"></a>
<a id="designs-154"></a>
<a id="einstellungskategorien-unveröffentlichter-kandidat"></a>
<a id="automatische-grafikauflösung-kandidat"></a>
<a id="aktualisierung-und-entfernung"></a>
<a id="hilfe-und-weitere-anleitungen"></a>
<a id="designs"></a>
<a id="einstellungskategorien-154"></a>
<a id="automatische-grafikauflösung-160"></a>
<a id="speicherplatz"></a>

Ausführliche Referenzen auf Englisch: [Voraussetzungen](../COMPATIBILITY.md) · [Bedienung](../CONTROLS.md) · [Designs](../THEMES.md) · [Updates](../UPDATES.md).

<a id="unreleased-kandidat-älteres-tv-nodejs"></a>
<a id="älteres-tv-nodejs-veröffentlicht-in-v1120"></a>
<a id="einfache-entfernung-v1110"></a>

## Einstellungen

Ohne gespeicherte Einstellung ist der Bildschirmschoner standardmäßig eingeschaltet. Sie können ihn in den Home-Einstellungen unter **Bildschirmschoner** ausschalten.

Aktiviere unter **Einstellungen → Kacheln und Raster** die Option **Häufig genutzte Apps zuerst**. Die Reihenfolge im Dock bleibt erhalten. Halte OK gedrückt, um Kacheln in der manuellen Reihenfolge zu verschieben oder auszublenden. Schalte die Option aus, um zur manuellen Reihenfolge zurückzukehren. Die Option gibt es auch am Ende der Einstellungen im cytv-Installationsprogramm.

Wähle mit ↑ ↓ eine Kategorie und öffne sie mit → oder OK. ← führt zu den Kategorien zurück; Zurück führt zuerst dorthin und schließt danach die Einstellungen. Beim erneuten Betreten bleibt der Fokus auf dem letzten verfügbaren Element. Unter Spalten folgen die Pfeile dem dreispaltigen Raster. Unter Sprache wird die gewählte Sprache fokussiert.

Im Bereich **Themen** gelangen Sie mit der rechten Pfeiltaste zu den installierten Themen. Mit OK wenden Sie ein Thema an. Über **Design hinzufügen** empfangen Sie ein Thema vom Computer oder geben seine ID ein.

In der **Design-Galerie** zeigt ein Pfeil zwischen zwei Versionen ein verfügbares Update an. Prüfen Sie vor dem Löschen von Minimal die Version und die Quelle. Das **Original** stammt von @invrnt, der **Fork** von @razdva122.

Wählen Sie unter **Einstellungen → Home-Taste → Uhrzeitformat** zwischen **Automatisch (TV-Region)**, **12 Stunden** und **24 Stunden**.

**Einstellungen → Fehler melden → Formular auf GitHub öffnen**

Scannen Sie den QR-Code, um das Formular auf Ihrem Smartphone zu öffnen. Beide Wege füllen die verfügbaren Angaben zu TV, Firmware, webOS SDK, Edition, Home, Helper, Design und Sprache aus. Prüfen Sie die Angaben und beschreiben Sie vor dem Absenden das Problem und die Schritte zum Nachstellen.

Öffnen Sie in der No-root-Edition **Einstellungen → Home-Taste → Nach dem Aufwachen auf HDMI oder Live-TV bleiben**.

Wenn der Fernseher nach dem Standby bereits eine Spielkonsole, Live-TV oder einen anderen Eingang anzeigt, bleibt dieser Bildschirm geöffnet. Die Home-Taste funktioniert wie gewohnt. Die Funktion ist standardmäßig ausgeschaltet.

Kann No-root den Home-Status nicht lesen, wähle Erneut versuchen. Ein nicht verfügbarer Schalter bedeutet nicht, dass die Home-Steuerung ausgeschaltet ist. Unter Hintergründe kannst du ein Bild vom Smartphone oder CYTV übertragen; Qualität und Abdunklung erscheinen, wenn ein Hintergrund verfügbar ist. Das Entfernen eines eigenen Hintergrunds muss bestätigt werden; Abbrechen behält ihn.

## Wetter

Öffnen Sie Einstellungen → Wetter unter Hintergrundbilder. Schalten Sie das Wetter ein und suchen Sie unter Stadt nach dem richtigen Ort mit Region und Land. Automatisch ermittelt einen ungefähren Ort anhand der Internetverbindung. Ein VPN kann das Ergebnis verändern; verwenden Sie bei fehlendem oder falschem Ort die manuelle Suche. Der erkannte oder gewählte Ort wird angezeigt. Wählen Sie °C / m/s oder °F / mph sowie ein verfügbares Format: kompakt, aktuell, ausführlich oder vier Tage. Die Vorschau folgt dem Design; Beispiel kennzeichnet Musterdaten. Liquid Glass unterstützt nur kompakt. Ribbon und Atmosphere zeigen kein Wetter. Ausschalten beendet Anfragen und blendet Stadt, Einheiten und Format aus; die Quellenauswahl bleibt verfügbar. Bei einer Störung bleiben aktuelle Daten kurz erhalten; nach längerer Zeit wird das Wetter bis zur Aktualisierung ausgeblendet.

Wählen Sie die Vorhersagequelle: Auto, MET Norway oder Open-Meteo. Auto beginnt mit MET Norway, versucht bei einem Fehler einmal Open-Meteo und verwendet danach die zuletzt erfolgreiche Quelle und deren Cache. Eine manuelle Auswahl wechselt die Quelle nie automatisch. Neue Einstellungen verwenden Auto; ältere gespeicherte Einstellungen ohne Quelle behalten Open-Meteo. Die tatsächliche Quelle wird angezeigt. Die Verfügbarkeit hängt vom Netzwerk ab. MET aktualisiert höchstens alle drei Stunden; der Cache verfällt nach sechs Stunden. Fehlende Werte werden ausgeblendet: MET liefert keine gefühlte Temperatur oder Niederschlagswahrscheinlichkeit. Tagesbereiche fassen Vorhersagepunkte zusammen, keine gemessenen Extremwerte.

Vorhersagekoordinaten gehen an api.met.no oder api.open-meteo.com, Stadtsuchen an geocoding-api.open-meteo.com. Die optionale automatische Ortssuche übermittelt die öffentliche IP an get.geojs.io. Alle Verbindungen nutzen HTTPS; ein API-Schlüssel ist nicht nötig. Ort, Quelle und Cache bleiben auf dem Fernseher. Datenquellen enthält Bedingungen und Urheberangaben, darunter das Norwegische Meteorologische Institut (MET Norway, CC BY 4.0).

Die Schaltfläche Datenquellen in der Wetterüberschrift öffnet Informationen zu Diensten und Lizenzen.

## iPhone-Foto als Hintergrund

Einstellungen → Hintergrundbilder → Eigenes Hintergrundbild hochladen → Vom Telefon hochladen öffnen und den Code scannen. JPG, PNG oder HEIC/HEIF wählen, zuschneiden, Qualitätsgrenze bestätigen und senden. Am TV Anwenden wählen. Safari nutzt native HEIC-Unterstützung; Chrome, Firefox und andere moderne Browser bei Bedarf den mitgelieferten lokalen Decoder. Die Umwandlung erfolgt auf dem Telefon ohne externen Dienst. Abbrechen oder eine andere Datei beendet die Umwandlung. Eingabe: 32 MiB und 50 Millionen Pixel; Ausgabe: maximal 1080p und 2 MiB. Bei Fehlern ein anderes Foto oder JPG/PNG wählen. Gilt für die Telefonseite, nicht die Mac-App.

## Clean Your TV einrichten

Wählen Sie vor dem Design unter **Debloat**, welche LG-Einstellungen für Werbung, Empfehlungen, Datenschutz und Benachrichtigungen Sie ändern möchten. Prüfen Sie jedes Ergebnis. Kann der ursprüngliche Wert nicht gelesen werden, steht dafür keine automatische Wiederherstellung zur Verfügung. Wählen Sie **Debloat überspringen**, um die Einstellungen beizubehalten.

Lehnt der Fernseher eine Änderung ab, folgen Sie der [Anleitung für die Datenschutzeinstellungen mit der Fernbedienung (Englisch)](../PRIVACY.md) für Ihr Modell.

Beide Editionen können LG-Werbestreams abschalten, sofern der Fernseher die Einstellung bereitstellt.

Unter Datenschutz können Sie den Versand von Debug- und Fehlerprotokollen an LG einzeln abschalten. Kann der ursprüngliche Wert nicht gelesen werden, wird die jeweilige Einstellung übersprungen. Bei No-root kann die Firmware eine Änderung ablehnen. Manche Fernseher aktivieren den Versand von Debug-Protokollen beim Start erneut. Prüfen Sie die Einstellung nach einem Neustart.

Um eine einzelne Änderung rückgängig zu machen, öffnen Sie Debloat unter Wartung mit derselben gespeicherten TV-Verbindung. Wählen Sie eine gespeicherte Einstellung, prüfen Sie den ursprünglichen Wert und bestätigen Sie. Auf unterstützten Fernsehern lässt sich der Autostart von LG Channels unter Alle Einstellungen → Allgemein → Sender → LG Channels automatisch starten ausschalten.

Öffne in der Root-Edition Wartung → Debloat → Werbe- und Tracking-Domains blockieren. Mit Ein blockierst du ausgewählte Domains auf diesem Fernseher. Aus stellt die ursprüngliche hosts-Datei wieder her. Apps können weiterhin Werbung zeigen. Prüfe die Einstellung nach einem Root-Update erneut.

Bei der Deinstallation können Sie die gespeicherten ursprünglichen Debloat-Einstellungen wiederherstellen. Wenn Sie die Wiederherstellung überspringen, läuft die Deinstallation ohne diese Änderungen weiter.

Wähle nach erfolgreicher Installation Classic, Liquid Glass oder Ribbon und schalte das Wetter ein oder aus. Ribbon unterstützt kein Wetter; Liquid Glass nutzt das Kurzformat. Der ungefähre Ort wird über die Internetverbindung ermittelt und lässt sich in Home ändern.

No-root mit Developer Mode bietet automatische Verlängerung; prüfe weiterhin den offiziellen Timer. Bei neuen No-root-Installationen über vorhandenes root-SSH wird der Tab Developer Mode ausgeblendet. Root bietet über Homebrew Channel eine Sperre für LG-Firmwareupdates, einschließlich Sicherheitsupdates; ein echter Neustart über Homebrew Channel ist erforderlich. CYTV-Updates bleiben separat.

Mit Aktuelle Einstellungen beibehalten überspringst du die Anpassung. Der Schalter zeigt den aktuellen Ein/Aus-Zustand der Modusfunktion. Unveränderte Einstellungen bleiben erhalten. Die Root-Neuinstallation entfernt weiterhin gespeicherte CYTV-Einstellungen wie oben beschrieben. Prüfe das Aussehen am TV und unbestätigte Optionen vor einem neuen Versuch in Home.

## Updates auf einem Fernseher mit Root

Wenn unter Root nur **Softwareupdates → Wiederherstellung** angezeigt wird, können Sie dort den Status und die Wiederherstellungsoptionen prüfen. Ein Update über den Fernseher ist in diesem Fall nicht verfügbar.

Wenn ein selbstaktualisierender System Updater eingerichtet ist, nutzen Sie **Softwareupdates → Update-Center öffnen → Alles aktualisieren** für Root oder No-root auf einem Fernseher mit Root. Lassen Sie den Fernseher bis zum Abschluss eingeschaltet. Zur Reparatur nur des Updaters öffnen Sie Home und wählen **Softwareupdates → Update-Center öffnen → Wiederherstellung → System Updater neu installieren**; Home und Einstellungen bleiben erhalten. No-root ohne Root-Zugriff verwendet weiterhin die Installation über den Computer. Verwenden Sie für ein No-root-Update mit Ribbon diese vollständige Aktualisierung oder das Installationsprogramm auf dem Computer. Ein älterer eigenständiger Home Updater kann melden, dass das signierte Update nicht verfügbar ist.

- Wenn der Installer **Root (experimentell)** angezeigt hat, überspringen Sie TV-Updates und die Einrichtung des System Updaters. Eine neue Version lässt sich nur über eine Neuinstallation vom Computer aus einspielen. Bestätigen Sie **Root neu installieren?** nur, wenn Sie Ihre CYTV-Einstellungen löschen möchten.
- Bei der Standardinstallation von Root wählen Sie **Alles aktualisieren** nur, wenn die Schaltfläche aktiv ist und die Liste den Eintrag **Home-Steuerungsumgebung** enthält.
- Der ältere eigenständige **Root-Updater** aktualisiert nur Home. Für ein vollständiges Update der Standardinstallation [richten Sie zuerst den System Updater ein](../UPDATES.md#update-an-older-root-installation-from-a-computer) und wählen dann **Root von diesem Computer aktualisieren**.
- Verwende im aktuellen Installationsprogramm die gespeicherte Root-Verbindung. Wähle das Update statt einer Neuinstallation, um deine Einstellungen zu behalten. Brich eine noch nicht begonnene Deinstallation nur ab, wenn du Home behalten möchtest.

Bei unklarer Installationsart, fehlendem Update oder ausstehender Wiederherstellung halten Sie an. Wählen Sie am Computer mit der gespeicherten Verbindung **Wartung → TV-Status prüfen**.

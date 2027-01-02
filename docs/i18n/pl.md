# Clean Your TV — instrukcja użytkownika

Clean Your TV to własny ekran główny dla LG webOS: Twoje aplikacje w Twojej kolejności, bez sponsorowanych rzędów w tym menu. Zainstaluj go z komputera lub telefonu z Androidem; potem komputer może być wyłączony.

## 1. Pobierz instalator

Kliknij obrazek swojego urządzenia. Przyciski pobierają najnowsze opublikowane wydanie. Na Macu wybierz Apple Silicon (M1 lub nowszy) albo Intel; sprawdź w menu Apple → Ten Mac.

[![Pobierz — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Pobierz — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Pobierz — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Pobierz — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Pobierz — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup wymaga systemu webOS 4.0 lub nowszego. W przypadku starszej wersji użyj instalatora na komputerze.

Jeśli [Homebrew Channel](../../README.md#install-with-homebrew-channel) pokazuje oba instalatory, wybierz **CYTV Root Setup** tylko na telewizorze z dostępem root. W trybie Developer Mode bez roota otwórz **CYTV No-root Setup**. Potwierdź dodanie katalogu. Przy nowej instalacji postępuj zgodnie z listą w Setup. Zainstaluj CYTV Home, następnie CYTV Overlay, jeśli jest na liście, a na końcu CYTV Helper. Po każdej instalacji wróć do Setup. Gdy zobaczysz 3/3 (2/2 bez Overlay), otwórz Helper i potwierdź parowanie LG.

Jeśli z trzech składników brakuje tylko Overlay i Setup proponuje jego instalację, zainstaluj go z tego samego katalogu. Jeśli masz już zestaw dwóch składników, zachowaj Home i Helper. Nie dodawaj Overlay ręcznie. Jeśli Setup proponuje migrację, postępuj zgodnie z instrukcjami i sprawdź na komputerze, czy jest możliwa.

Jeśli Setup nie może sprawdzić stanu poprzedniego Helpera, upewnij się, że jest zatrzymany, i wybierz **Check again**.

Jeśli podczas wstępnej kontroli w **CYTV Root Setup** pojawi się komunikat „**Odmowa dostępu do Homebrew**”, instalacja pakietów jeszcze się nie rozpoczęła. W systemie webOS 11 lub nowszym w razie potrzeby zaktualizuj Homebrew Channel do wersji 0.8.0 lub nowszej. W Root Setup wybierz **Sprawdź stan**. Jeśli nadal nie masz dostępu, użyj instalatora na komputer lub Androida.

Jeśli instalacja w **CYTV Root Setup** zostanie przerwana, ponownie otwórz aplikację i wybierz **Sprawdź stan**. Jeśli pojawi się opcja **Kontynuuj pierwotną operację**, wybierz ją zamiast zaczynać od nowa.

<a id="wybierz-edycję"></a>

<a id="wymagania"></a>

## 2. Wybierz edycję

Włącz TV i podłącz go do tej samej sieci domowej co komputer lub telefon. Zezwól CYTV na dostęp do sieci lokalnej, gdy o to poprosi.

- **No-root** — jeśli nie masz dostępu root. Przygotuj Developer Mode zgodnie z instrukcją poniżej.
- **Root** — jeśli masz już dostęp root przez SSH. Instalator nie rootuje TV. Nie włączaj Developer Mode na tym TV; zachowaj dostęp SSH i dane odzyskiwania.

Wybierz Root. Instalator automatycznie dobierze zgodny pakiet. Jeśli automatyczne aktualizacje są niedostępne, przeczytaj informacje o ograniczeniach przed potwierdzeniem.

Jeśli instalator zaproponuje **No-root**, możesz kontynuować przez istniejące połączenie root SSH. Ta opcja nie wymaga Developer Mode.

[Szczegółowa instrukcja instalacji](../INSTALL.md) · [Zgodność](../COMPATIBILITY.md)

### Konfiguracja Developer Mode (No-root)

Developer Mode pozwala CYTV instalować aplikacje na TV bez roota.

1. Na TV otwórz LG Apps, wyszukaj Developer Mode i zainstaluj aplikację.
2. Otwórz Developer Mode i zaloguj się na konto LG Developer. W razie potrzeby utwórz konto na [LG Developer](https://webostv.developer.lge.com).
3. Włącz Dev Mode Status. TV uruchomi się ponownie. Następnie otwórz ponownie Developer Mode.
4. Włącz Key Server i pozostaw Developer Mode otwarty. Wpisz widoczny IP Address jako adres TV w CYTV.
5. Wpisz Passphrase: sześć znaków widocznych w Developer Mode na TV. Zachowaj wielkość liter.

Użyj kodu z TV, a nie hasła konta LG. Jeśli kodu nie widać, włącz Key Server.

Parowanie to osobny krok: gdy TV zapyta, zatwierdź CYTV pilotem. Jeśli telewizor odrzuci prośbę, potwierdź w CYTV ponowienie parowania z tym samym telewizorem.

Jeśli połączenie ze zdalnym sterowaniem telewizora zostało odrzucone, zostaw telewizor włączony i sprawdź na komputerze dostęp do portu TCP 3001. Następnie wybierz **Spróbuj ponownie** w instalatorze komputerowym.

Jeśli przy pierwszej instalacji No-root pojawi się ostrzeżenie, że nie udało się odczytać wejść HDMI, możesz kontynuować instalację z wykrytymi aplikacjami.

Utrzymuj Developer Mode aktywny: przed końcem odliczania otwórz aplikację i naciśnij EXTEND, gdy TV ma internet. Po wygaśnięciu LG może usunąć te aplikacje.

<a id="instalacja-i-język"></a>

## 3. Otwórz instalator

- **Windows x64:** pobierz `cytv-windows-x64-desktop.zip`, wybierz **Wyodrębnij wszystkie** w Eksploratorze i otwórz `cytv-desktop/cytv-desktop.exe`. Zachowaj obok folder `_internal`.
- **macOS 13+:** rozpakuj `cytv-macos-arm64.zip` dla Apple Silicon lub `cytv-macos-x64.zip` dla Intela. Przenieś `cytv.app` do Aplikacji i otwórz; zezwól na dostęp do sieci lokalnej. Jeśli zaufany plik zostanie zablokowany, użyj Prywatność i ochrona → Otwórz mimo to; nie wyłączaj Gatekeepera.
- **Linux x64:** na Ubuntu 22.04+, Debianie 12+ lub Mint 21+ zainstaluj `cytv-linux-x64.deb` przez graficzny menedżer pakietów i otwórz Clean Your TV z menu. Pobranie bibliotek może wymagać Internetu. Nie ma pakietu Linux ARM.

**Android ARM64:** potrzebny jest telefon ARM 64-bit z Androidem 7+ i WebView/Chrome 108+. Otwórz pobrany APK i zezwól na instalację z tego źródła, jeśli Android o to poprosi. Otwórz CYTV; język wybierzesz w prawym górnym rogu. Aktualizuj bez odinstalowywania i czyszczenia danych.

Kreator początkowo używa języka systemu i zapamiętuje wybrany język. Na telewizorze otwórz **Ustawienia → Język** i wybierz język lub automatyczny wybór według systemu. Preferencje instalatora i telewizora są niezależne. Kody zawiera [spis języków](../LANGUAGES.md).

## 4. Zainstaluj na telewizorze

1. Na komputerze wybierz **Skonfiguruj telewizor**, a następnie swój telewizor z listy. Jeśli go brakuje, wpisz jego adres IP lub wybierz **Wyszukiwanie rozszerzone**, wskaż sieć domową i kliknij **Przeszukaj tę sieć**. Wyszukiwanie wysyła zapytania do innych urządzeń w tej sieci. Na Androidzie wyszukaj telewizor w swojej sieci i wybierz go lub wpisz jego adres IP.
2. Wybierz **No-root** lub **Root** i sprawdź wybrany TV przed kontynuowaniem. W przypadku No-root wykonaj kolejne kroki konfiguracji Developer Mode. Jeśli telewizor jest już przygotowany, możesz je pominąć.
3. No-root: wpisz kod z Developer Mode i zaakceptuj prośbę na TV. Root: użyj swoich danych SSH. Akceptuj nową tożsamość SSH tylko dla własnego TV w zaufanej sieci. Jeśli zapisany klucz się zmienił, zatrzymaj się i ustal przyczynę.
4. Postępuj według kreatora. Zostaw TV włączony, nie zmieniaj sieci i nie zamykaj CYTV do końca. Nie wymuszaj zatrzymania aplikacji Android.

Link z gwiazdką na ekranie wyników otwiera stronę projektu na GitHubie. Możesz zamknąć instalator bez otwierania linku.

**Konserwacja → Sprawdź tylko miejsce**. Wybierz sparowany telewizor No-root (Developer Mode). To tylko szacunki. Żadne pakiety nie zostaną wysłane.

Dla Home i Helper zobaczysz łączne zapotrzebowanie na miejsce. Opcję 1080p oferują tylko instalatory z osobnym pakietem wygaszacza ekranu.

Jeśli przy pierwszej instalacji No-root przez Developer Mode brakuje miejsca na pełny pakiet, CYTV może pokazać dwa oszacowania. Potwierdź tylko wtedy, gdy chcesz filmy 1080p i obrazy statyczne bez dołączonych filmów 4K. Enter anuluje wybór. Po przerwaniu zachowaj zapisane połączenie i dane odzyskiwania. Zakończenie konfiguracji wymaga weryfikacji wszystkich pakietów. Po przerwaniu może być konieczna osobna deinstalacja. Można usunąć tylko zweryfikowane pakiety z tej instalacji.

Jeśli opcja 1080p jest niedostępna, sprawdź przyczynę pod szacowaną ilością miejsca. Jeśli nie można potwierdzić pierwszej instalacji, zostaw pliki na telewizorze i udostępnij raport diagnostyczny.

Jeśli pobieranie ikon na komputerze trwa długo, wybierz „Pomiń pozostałe ikony”, aby kontynuować.

W instalatorze na komputer po udanym sprawdzeniu połączenia wybierz **Kontynuuj konfigurację**, aby zachować to samo połączenie i edycję. Kreator wyjaśnia stan wcześniejszej instalacji; wyniki techniczne są w szczegółach. Jeśli poprzednia operacja wymaga odzyskiwania, najpierw użyj proponowanego działania odzyskiwania. Konfigurator sprawdzi zainstalowane wersje i poprosi o potwierdzenie przed zmianami. Zapisane żądania restartu są sprawdzane ponownie; kreator prosi o restart tylko wtedy, gdy wymaga go bieżące czyszczenie.

Jeśli instalator Root zaproponuje zastąpienie obecnej integracji Home, potwierdź tylko wtedy, gdy chcesz przywrócić LG Home i kontynuować. Odmowa zachowa obecny ekran Home.

Podczas instalacji Root instalator w razie potrzeby automatycznie korzysta ze sprawdzonej wewnętrznej pamięci tymczasowej; nośnik USB nie jest wymagany, a jeśli kontrola pamięci się nie powiedzie, zachowaj dane odzyskiwania i zapisz raport diagnostyczny.

<a id="nieopublikowany-kandydat-instalacja-root-przez-homebrew"></a>

### Gdy CYTV Installer jest już otwarty na telewizorze

Wybierz **Zainstaluj i aktywuj** i potwierdź raz. Instalator zainstaluje razem Root Home, Root Updater i System Updater. Przycisk Home będzie otwierał Root Home, chyba że działa blokada awaryjna. Jeśli instalator wskaże komputer do konfiguracji Root, kontynuuj na komputerze. Jeśli zaproponuje No-root, użyj instalatora na komputerze lub urządzeniu z Androidem.

Po wybraniu motywu Ribbon w No-root lub w standardowej wersji Root Home przy uruchomieniu zobaczysz swoją tapetę i karty. W aplikacji pełnoekranowej lub na wejściu HDMI naciśnij Home, aby wyświetlić karty na obrazie. Wstecz ukrywa pasek i przywraca ten sam ekran. Aby przesunąć kartę bezpośrednio na pasku, przytrzymaj na niej OK, aż pojawią się strzałki. Puść OK i przesuń kartę strzałką w lewo lub w prawo. Naciśnij OK, aby zapisać zmianę, lub Wstecz, aby ją anulować.

Po instalacji Root Home otwiera ekran **Skonfiguruj telewizor**. Wybierz wbudowany motyw w sekcji **Motywy**. Otwórz **Zmień ustawienia LG**, zaznacz opcje reklam i rekomendacji i wybierz **Zastosuj wybrane ustawienia**. Sprawdź wynik każdej zmiany. Aby przywrócić zapisane wartości pierwotne, zaznacz opcje i wybierz **Przywróć wybrane ustawienia**. Wybierz **Otwórz Home**, aby przejść do ekranu głównego. Panel możesz otworzyć ponownie w **Ustawienia → Zaawansowane → Skonfiguruj telewizor**.

Jeśli instalator zgłosi problem, postępuj zgodnie z instrukcją na ekranie. Zapisz raport diagnostyczny, aby zachować kopię na telewizorze. Otwórz zapisany raport w instalatorze lub w sekcji odzyskiwania kafelka, aby go przeczytać lub zeskanować kod QR telefonem. Lista pokazuje ukończone kontrole, bieżący etap i błędy. Zeskanuj kod QR, aby pobrać raport JSON lub otworzyć uzupełniony szkic zgłoszenia GitHub. Przed wysłaniem krótko opisz problem.

Po usunięciu samego CYTV Root Setup aplikacja Root Home nadal działa. Zachowaj instalator, aby korzystać z odzyskiwania i pełnej dezinstalacji na telewizorze.

Aby odinstalować na telewizorze, w Root Home otwórz **Ustawienia → Zaawansowane → Odzyskiwanie Clean Your TV** i potwierdź pełne usunięcie. Jeśli potrzebny jest pełny restart, uruchom ponownie telewizor, otwórz Clean Your TV i wznów usuwanie. Po jego potwierdzeniu możesz usunąć też kafelek instalatora z ekranu wyniku.

### Home Chooser (opcjonalnie, Root)

Jeśli instalator na telewizorze wymaga Home Chooser, zainstaluj go i otwórz przed instalacją Home. Jeśli Clean Your TV już steruje przyciskiem Home, najpierw przywróć w nim LG Home. Następnie wybierz launcher w Home Chooser.

Jeśli aplikacja Home Chooser jest zainstalowana, **CYTV Root Setup** pozostawia jej obsługę przycisku Home. Przed instalacją wybierz LG Home w Home Chooser i wróć do instalatora. Po instalacji wybierz Clean Your TV Home w Home Chooser. W przeciwnym razie przycisk obsługuje **Clean Your TV**.

**Komputer lub Android**

Jeśli [Home Chooser](https://github.com/webosbrew/home-chooser) jest zainstalowany z Homebrew Channel, konfiguracja Root pokazuje dodatkowy krok: **Jak ma działać przycisk Home?** Bez Home Chooser ten krok się nie pojawia.

Przy standardowej instalacji Root z komputera oba tryby instalują Overlay dla motywu Ribbon. Jeśli przyciskiem Home steruje Clean Your TV, wybierz Ribbon w ustawieniach. Home Chooser nie jest potrzebny.

- **CYTV zastępuje Home** (domyślnie): Clean Your TV steruje przyciskiem Home za pomocą **Zmień Home**.
- **Home Chooser zastępuje Home**: przyciskiem Home zarządza Home Chooser, a **Zmień Home** pozostaje wyłączone.

Po zainstalowaniu Home Chooser otwórz go raz. Przed instalacją w Home Chooser musi być wybrany **LG Home**; w przeciwnym razie konfiguracja zatrzyma się, dopóki go nie wybierzesz. Po instalacji otwórz Home Chooser i wybierz **Clean Your TV Home**.

Instalator na komputerze automatycznie sprawdzi Twój wybór. Wybierz **Później**, aby zakończyć bez testowania przycisku Home. W tym trybie przełącznik sterowania przyciskiem Home jest ukryty w ustawieniach.

**Przed usunięciem Clean Your TV wybierz LG Home w Home Chooser.**

## 5. Sprawdź pilota

1. Otwórz inną aplikację na TV i krótko naciśnij **Home**. Powinien otworzyć się Clean Your TV. W kreatorze zaznacz, co zobaczyłeś; pomiń test, jeśli go nie wykonałeś.
2. Sprawdź strzałki, OK, Wstecz, głośność i dźwięk.

<a id="obsługa-i-odzyskiwanie"></a>

## 6. Obsługa i odzyskiwanie

Jeśli po odzyskaniu No-root trzeba jeszcze skonfigurować aktualizacje i przywracanie poprzedniej wersji, uruchom `cytv enable-system-updates` na komputerze. Wybierz to samo zapisane połączenie SSH root i potwierdź. Nie instaluj ponownie Home.

Potwierdzenie usunięcia własnej tapety usuwa też odpowiedni plik z biblioteki tapet telewizora.

Podczas odzyskiwania sprawdź osobno cel przycisku Home, potwierdzony stan pakietów i niedokończony krok. Jeśli brakuje wyniku kontroli, zachowaj zapisane połączenie i wykonaj wskazany następny krok. Te same informacje znajdziesz w raporcie diagnostycznym.

W siatce Home obracaj kółko Magic Remote, aby przechodzić między wierszami. Po zatrzymaniu przewijania wskaż widoczny kafelek, aby następny obrót kółka rozpoczął się od jego wiersza; samo wskazanie nie przewija siatki. W Ribbon kółko przesuwa wybór wzdłuż paska.

Jeśli telewizor nie potrafi wskazać, które żądanie Root zostało ukończone, zamknij instalator. Jeśli poprzednia instalacja pozostała niedokończona, otwórz opcje odzyskiwania dla zapisanego połączenia z telewizorem.

Uruchom `cytv status --read-only` z zapisanym połączeniem. Jeśli pojawi się monit, wpisz hasło SSH. Profil i dane odzyskiwania pozostaną bez zmian. Jeśli jest dostępna opcja zakończenia z LG Home, wybierz ją, aby pozostawić sterowanie Home wyłączone. W przeciwnym razie zachowaj dane i nie ponawiaj instalacji.

Aby zmigrować środowisko uruchamiania istniejącej Root, wyłącz **Change Home** i uruchom `cytv migrate-root-startup --edition root` przez zapisane połączenie Root SSH. Aplikacja i ustawienia zostaną zachowane. Migracja zatrzyma się, jeśli wcześniejsze usuwanie zmieniło już instalację. Po zakończeniu włącz Change Home i wybierz źródła uruchamiania w ustawieniach Home.

Aby przypiąć wejście HDMI, wybierz je w menu **+ / Dodaj aplikację**. Naciśnij OK, aby przełączyć wejście. Przytrzymaj OK, aby przesunąć lub ukryć kafelek.

W menu **+ / Dodaj aplikację** naciśnij ← w wierszu listy, aby przejść do filtrów. Strzałkami ← i → wybierz **Wszystkie**, **Ukryte** lub **Wejścia HDMI**. Naciśnij ↓, aby wrócić do listy. Aby dodać kilka kafelków, naciśnij → w wierszu, wybierz **Wybierz kilka** i zaznacz pozycje przyciskiem OK. Zmiana filtra zachowuje zaznaczenie. Naciśnij → i potwierdź **Dodaj (N)** lub naciśnij Wstecz, aby anulować.

W wydaniu Root, gdy telewizor wykryje podłączone źródło bez obrazu, wejście pokazuje **Brak sygnału**. Nadal możesz otworzyć to wejście przyciskiem OK.

Strzałki wybierają, OK otwiera; przytrzymaj OK, aby zmienić kolejność. Krótkie Wstecz zachowuje nawigację aplikacji i jej potwierdzenie wyjścia. Home otwiera ekran Clean Your TV, gdy sterowanie jest aktywne.

Aby edytować krótkimi naciśnięciami, otwórz **Ustawienia Home → Kafelki i siatka → Edytuj kafelki**. Naciśnij OK, aby chwycić kafelek, przesuń go strzałkami i naciśnij OK, aby go umieścić. Wstecz anuluje przesunięcie lub kończy edycję.

Jeśli pilot chwilowo straci połączenie, pozostaw sterowanie Home włączone. Zostanie wznowione, gdy telewizor ponownie wykryje pilota.

**Naciśnij Home trzy razy w ciągu dwóch sekund**, puszczając przycisk po każdym naciśnięciu. Przywraca to LG Home i zatrzymuje sterowanie bez usuwania preferencji.

No-root: Aby wznowić sterowanie Home, otwórz Home Helper, wybierz Uruchom Helper i potwierdź. Zapisany wybór ekranu Home zostaje zachowany. Root: włącz **Zmień Home** w ustawieniach Home, aby wznowić. **Otwórz LG Home jednorazowo** otwiera LG Home jednorazowo bez zmiany celu przycisku Home. Aby przywrócić LG Home jako stały cel, wyłącz **Zmień Home**. Nie uruchamiaj obu kontrolerów jednocześnie. Przy powtarzającym się błędzie pozostań przy LG Home. Jeśli telewizor wyświetla opcję **Przywróć LG Home**, jej wybranie ustawia LG Home jako ekran domyślny.

Gdy Home Helper jest zatrzymany, możesz też wybrać **Uruchom Helper** w ustawieniach ekranu Home lub wygaszacza. Panel sprawdza, czy Helper działa. Stan sterowania przyciskiem Home może być jeszcze niedostępny.

Na telewizorach, na których LG Home otwiera się jako panel, włączenie lub wyłączenie **Change Home** w Root może na chwilę ponownie uruchomić interfejs telewizora. Po ponownym uruchomieniu lub awarii otwórz Clean Your TV i ponownie włącz **Change Home**, aby wznowić sterowanie. LG Home pozostaje dostępny.

Aby zwolnić miejsce po przywróceniu wcześniejszej wersji Home, otwórz **Ustawienia → Motywy**, wybierz **Usuń** przy niedostępnym pobranym motywie i potwierdź.

## Potrzebujesz pomocy?

W instalatorze na komputerze naciśnij **Ctrl+F** (na Macu **⌘F**), aby znaleźć słowo lub kod błędu w szczegółach operacji. Enter przechodzi do następnego wyniku, Shift+Enter do poprzedniego. Esc czyści wyszukiwanie.

Jeśli pierwsze logowanie przez Developer Mode zostało przerwane podczas usuwania No-root, na tym samym komputerze otwórz opcje odzyskiwania dla tego samego zapisanego telewizora. Po wyświetleniu prośby włącz Key Server i wpisz bieżący kod z ekranu telewizora. Przy błędzie `ssh-key-file` sprawdź dostęp do oryginalnego klucza lokalnego i zachowaj profil.

Jeśli instalacja No-root zatrzyma się z ostrzeżeniem o Ribbon, zachowaj obecną instalację lub użyj instalatora z nowszą wersją Home. Aby zainstalować ponownie tę samą wersję, najpierw całkowicie odinstaluj CYTV. Spowoduje to usunięcie ustawień CYTV i sparowania z telewizorem.

Jeśli zobaczysz `ssh-identity-changed`, przerwij i zweryfikuj klucz SSH telewizora. [Odzyskiwanie po zmianie klucza SSH](../RECOVERY.md#ssh-identity-changed)

Po przywróceniu ustawień fabrycznych własnego telewizora No-root wybierz **Połącz ponownie po resecie fabrycznym**, gdy klucz się zmieni. Postępuj zgodnie z instrukcjami w zaufanej sieci domowej. Poprzedni profil i zapis odinstalowania zostaną zachowane.

Jeśli instalacja na komputerze pozostała niedokończona, na ekranie wyników wybierz **Sprawdź opcje odzyskiwania**, a przy pytaniu **Sprawdzić opcje odzyskiwania?** wybierz **Kontynuuj**. Kreator użyje tego samego zapisanego połączenia z telewizorem. Jeśli wynik operacji na pakietach No-root jest nieznany i widzisz przycisk **Sprawdź stan telewizora**, wybierz go najpierw. Potwierdź proponowaną zmianę osobno. Jeśli instalacja nadal jest zablokowana, zachowaj zapisane połączenie i dane odzyskiwania.

Jeśli instalator No-root informuje, że telewizor jest w trybie czuwania, włącz go pilotem i zaczekaj na ekran główny. Wybierz **Sprawdź opcje odzyskiwania** i potwierdź **Dokończyć konfigurację No-root?**, jeśli pojawi się takie pytanie. Instalator użyje już zainstalowanych pakietów.

Jeśli No-root oferuje **Ponów sprawdzanie pamięci**, wybierz tę opcję, aby sprawdzić ten sam telewizor w trybie tylko do odczytu. Po udanej kontroli potwierdź instalację osobno. Jeśli instalator wykryje niezakończoną operację, wybierz **Sprawdź opcje odzyskiwania**.

W diagnostyce przycisku Home dla No-root na komputerze lub Androidzie wybierz zwykłe naciśnięcie Home lub sytuację, którą chcesz nagrać: Home podczas oglądania telewizji, Wstecz przy wychodzeniu z aplikacji, pierwsze naciśnięcie Home po wybudzeniu lub dźwięk przy pełnoekranowym Home. Przygotuj ekran początkowy i poczekaj na instrukcję przed użyciem pilota. Wskaż, co było widać i słychać, po czym zapisz raport.

Jeśli instalator na komputerze zweryfikuje pakiety, ale przycisk Home nie otwiera Clean Your TV, na ekranie wyników wybierz **Diagnostyka przycisku Home** dla No-root lub **Sprawdź stan telewizora** dla Root. W No-root zobaczysz zapisany wynik. Wybierz **Zapisz raport diagnostyczny**, aby zachować kopię.

Aby zachować kopię na komputerze, na ekranie wyników wybierz **Zapisz raport diagnostyczny…**. Jeśli potrzebujesz pomocy, wybierz **Zgłoś problem**, przejrzyj szkic, a następnie wybierz **Kopiuj szkic** i **Otwórz formularz**. W polu **What is visible now?** wklej treść szkicu. Jeśli masz zapisany plik JSON, dołącz go w polu **Saved diagnostic report**.

Prosząc o pomoc, podaj operację, etap i ostatnią pomyślną kontrolę z ekranu wyników. Jeśli po zatrzymaniu instalacji uruchomiono Doctor, ekran pokazuje wynik diagnostyki. Wcześniejszy błąd instalacji znajduje się w osobnym wierszu w szkicu zgłoszenia.

Jeśli podczas [czyszczenia WAM](../WAM-CLEANUP.md) w wersji Root telewizor odrzuci `codecache`, instalator może poprosić o osobne potwierdzenie wyczyszczenia samej pamięci `cache`. Domyślna odpowiedź to **Nie**. Przed ponowną instalacją sprawdź wolne miejsce w `/var/lib`.

**No-root · Nie potwierdzono przywrócenia źródła**

Telewizor nadal wskazuje usuniętą aplikację Clean Your TV jako źródło. Pilotem wybierz wejście HDMI z podłączonym urządzeniem lub telewizję na żywo, a następnie ponów powrót do LG Home.

[Zgłoś problem](../FEEDBACK.md) · [Odzyskiwanie — angielski](../RECOVERY.md) · [Aktualizacja i usuwanie — angielski](../MAINTENANCE.md) · [Inne języki](../LANGUAGES.md)

### Proste usuwanie

Jeśli instalacja Root Beta została przerwana, zachowaj zapisane połączenie Root i wybierz No-root przez Root SSH dla tego samego telewizora. Po wykryciu przerwy instalator sam wybierze tryb odzyskiwania. Zapisz ustawienia przed potwierdzeniem usunięcia. Po wymaganym ponownym uruchomieniu wybierz to samo połączenie. Instalator automatycznie usunie zweryfikowane pliki IPK.

Wybierz **Odinstaluj Clean Your TV** w Konserwacji dla tego samego zapisanego połączenia. Potwierdź raz. Znane aplikacje i pliki projektu, które istnieją, zostaną usunięte; brakujące zostaną pominięte, także po częściowej instalacji.

Jeśli konfiguracja Root wyświetli odzyskiwanie wcześniejszego usuwania No-root, a dostęp SSH przez Developer Mode jest niedostępny, wybierz **Odinstaluj Clean Your TV** przy użyciu zapisanego połączenia Root i potwierdź pełne usunięcie. Po zweryfikowaniu usunięcia uruchom konfigurację Root osobno.

Gdy pojawi się prośba, odłącz zasilanie TV, podłącz ponownie, poczekaj na połączenie z siecią. Czuwanie lub Quick Start nie jest pełnym restartem; CYTV nie uruchamia TV ponownie automatycznie. Jeśli czyszczenie wymaga dostępu Root, użyj istniejącego połączenia Root z tym samym telewizorem. Bez tego dostępu czyszczenie pozostanie niekompletne. Gdy TV jest zajęty, poczekaj i spróbuj ponownie. Sukces pojawi się dopiero po weryfikacji końcowego czyszczenia. Zachowaj klucze i oryginalne raporty. Sterowanie awaryjne i zgoda na udostępnianie nadal obowiązują.

Jeśli instalator na komputerze czeka na TV, wybierz **Kontynuuj odinstalowanie**, gdy pojawi się ta opcja. Wybierz **Anuluj**, aby przerwać oczekiwanie, lub **Spróbuj ponownie**, aby ręcznie sprawdzić połączenie.

Jeśli na ekranie odinstalowywania pojawi się opcja **Wróć do LG Home**, wybierz ją. Gdy instalator potwierdzi przywrócenie, wybierz **Kontynuuj odinstalowanie**. Powrót do LG Home bezpośrednio z menu konserwacji pozostawia aplikacje zainstalowane.

Jeśli w tym kroku instalator No-root na komputerze zaproponuje ponowne parowanie, przejdź dalej i zaakceptuj pilotem prośbę CYTV na ekranie telewizora.

Jeśli instalator nie może zweryfikować odinstalowania, końcowego czyszczenia, sterowania telewizorem lub wyniku operacji na pakietach albo zgłasza zmianę ścieżek projektu, wybierz **Sprawdź opcje odzyskiwania** z pierwotnym zapisanym połączeniem. Gdy instalator zaproponuje kontynuację, potwierdź ją osobno. Jeśli podczas odzyskiwania instalacji No-root pojawi się opcja **Sprawdź stan telewizora**, wybierz ją i zachowaj dane odzyskiwania.

Jeśli instalator nie może potwierdzić wymaganego pełnego restartu, zapisz i dołącz raport diagnostyczny. Zachowaj zapisane połączenie i dane odzyskiwania. Nie odłączaj wielokrotnie zasilania ani nie kasuj ręcznie niedokończonej operacji.

Gdy instalator na komputerze wyświetli **Usunięcie Clean Your TV potwierdzono.**, wybierz **Zamknij**, aby zakończyć, lub **Skonfiguruj telewizor**, aby rozpocząć nową instalację na tym samym telewizorze z tą samą edycją i połączeniem.

Jeśli konfiguracja Root zatrzyma się po odinstalowaniu, wybierz **Sprawdź opcje odzyskiwania** dla tego samego zapisanego połączenia. Jeśli pojawi się opcja całkowitego usunięcia obu edycji, potwierdź ją tylko wtedy, gdy chcesz zacząć od nowa. Poczekaj na potwierdzenie usunięcia.

**Ponowna instalacja Root:** Wybierz **Skonfiguruj telewizor → Root** z zapisanym połączeniem i potwierdź **Zainstalować Root ponownie?**. Instalator przywraca LG Home i całkowicie usuwa Clean Your TV, jego aktualizatory, Home Helper i zapisane ustawienia. Po zweryfikowaniu usunięcia instaluje i aktywuje pakiety oraz środowisko Root dołączone do tego instalatora. Inne aplikacje TV i istniejący dostęp root/SSH zostają zachowane.

Jeśli podczas usuwania połączenie SSH zostanie przerwane, pozostaw instalator na komputerze otwarty. Spróbuje ponownie połączyć się z tym samym telewizorem i sprawdzić, co jeszcze trzeba usunąć. Po potwierdzeniu całkowitego usunięcia poprzedniej wersji instalator automatycznie wznowi instalację.

Jeśli instalator nadal nie może potwierdzić usunięcia, zatrzymaj się. Zachowaj zapisane połączenie i dane odzyskiwania. Wybierz **Sprawdź opcje odzyskiwania**, aby sprawdzić następny krok przed potwierdzeniem dalszego usuwania. W tym samym instalatorze opcja **Kontynuuj ponowną instalację Root** może natychmiast wznowić usuwanie. Po zweryfikowaniu usunięcia wybierz **Kontynuuj instalację Root**. Samo **Odinstaluj Clean Your TV** nigdy nie uruchamia nowej instalacji. Przy ponownej instalacji wstępnie wybrany jest dotychczasowy sposób działania przycisku Home.

Jeśli instalator poprosi o przywrócenie LG Home, wybierz **Konserwacja → Wróć do LG Home** z tym samym połączeniem Root. Poczekaj na potwierdzenie i ponownie uruchom instalację.

Jeśli podczas czyszczenia kreator poprosi o pełny restart, odłącz telewizor od zasilania, podłącz go ponownie i włącz. Po uruchomieniu wybierz **Telewizor został ponownie uruchomiony — sprawdź i kontynuuj**.

### Zmiana ustawień LG i dokończenie odzyskiwania Root

W instalatorze na komputerze otwórz **Konserwacja → Zaawansowane → Dostosuj ustawienia LG (Debloat)** z zapisanym połączeniem z TV. Wybierz ustawienia do zmiany, kliknij **Zastosuj wybrane ustawienia** i sprawdź wyniki. Jeśli poprzednia operacja pozostaje nierozstrzygnięta, najpierw wybierz **Sprawdź opcje odzyskiwania** z jej pierwotnym zapisanym połączeniem.

- [Wznawianie przerwanej konfiguracji Root na LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Użyj instalatora na komputerze, w którym rozpoczęto konfigurację.
- [Przerwana aktualizacja Root](../RECOVERY.md#interrupted-standalone-root-update)
- [Przerwane wycofywanie aktualizacji po odzyskiwaniu z komputera](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="opcjonalny-python-dla-root"></a>
<a id="testy-sprzętowe-i-ograniczenia"></a>
<a id="blokada-oprogramowania-lg-w-120"></a>
<a id="nowości-w-130-odzyskiwanie-w-instalatorze-komputerowym"></a>
<a id="nowości-w-130--12"></a>
<a id="nieopublikowany-kandydat-odzyskiwanie-dźwięku-hdmi-root"></a>
<a id="motywy--kandydat-rozwojowy"></a>
<a id="kategorie-ustawień-nieopublikowany-kandydat"></a>
<a id="automatyczna-rozdzielczość-grafiki-kandydat"></a>
<a id="aktualizacja-i-usuwanie"></a>
<a id="pomoc-i-dalsze-instrukcje"></a>
<a id="motywy"></a>
<a id="kategorie-ustawień-154"></a>
<a id="automatyczna-rozdzielczość-grafiki-160"></a>
<a id="miejsce-na-dane"></a>

Szczegółowe instrukcje po angielsku: [wymagania](../COMPATIBILITY.md) · [sterowanie](../CONTROLS.md) · [motywy](../THEMES.md) · [aktualizacje](../UPDATES.md).

<a id="kandydat-unreleased-starszy-nodejs-w-tv"></a>
<a id="starszy-nodejs-w-tv-opublikowano-w-v1120"></a>
<a id="proste-usuwanie-v1110"></a>

## Ustawienia

Jeśli nie zapisano ustawienia, wygaszacz ekranu jest domyślnie włączony. Możesz go wyłączyć w **Ustawieniach Home → Wygaszacz ekranu**.

W **Ustawienia → Kafelki i siatka** włącz opcję **Najczęściej używane na początku**. Kolejność w doku jest zachowana. Przytrzymaj OK, aby przesunąć lub ukryć kafelek w kolejności ręcznej. Wyłącz opcję, aby wrócić do kolejności ręcznej. Opcja jest również na końcu ustawień w instalatorze cytv.

Wybierz kategorię przyciskami ↑ ↓ i wejdź do niej przez → lub OK. ← wraca do kategorii; Wstecz najpierw wraca do nich, a potem zamyka ustawienia. Po ponownym wejściu sekcja przywraca fokus na ostatnim dostępnym elemencie. W Kolumnach strzałki odpowiadają siatce trzech kolumn. W Języku fokus trafia na wybrany język.

W sekcji **Motywy** naciśnij strzałkę w prawo, aby przejść do zainstalowanych motywów. Naciśnij OK na karcie, aby zastosować motyw. Wybierz **Dodaj motyw**, aby odebrać motyw z komputera lub wpisać jego identyfikator.

W sekcji **Galeria motywów** strzałka między wersjami oznacza dostępną aktualizację. Przed usunięciem kopii motywu Minimal sprawdź wersję i źródło. **Oryginał** pochodzi od @invrnt, a **Fork** od @razdva122.

W **Ustawienia → Przycisk Home → Format godziny** wybierz **Automatycznie (region telewizora)**, **12-godzinny** lub **24-godzinny**.

**Ustawienia → Zgłoś błąd → Otwórz formularz na GitHubie**

Zeskanuj kod QR, aby otworzyć formularz na telefonie. Obie opcje uzupełniają dostępne dane telewizora, oprogramowania, SDK webOS, edycji, Home, Helpera, motywu i języka. Przed wysłaniem sprawdź dane i opisz problem oraz kroki potrzebne do jego odtworzenia.

W No-root otwórz **Ustawienia → Przycisk Home → Po wybudzeniu pozostań na HDMI lub w telewizji na żywo**.

Jeśli po wyjściu z trybu czuwania telewizor wyświetla już obraz z konsoli, telewizję na żywo lub inne wejście, ten ekran pozostanie otwarty. Przycisk Home działa jak zwykle. Ta opcja jest domyślnie wyłączona.

Jeśli No-root nie może odczytać stanu Home, wybierz Spróbuj ponownie. Niedostępny przełącznik nie oznacza wyłączonego sterowania Home. W Tapetach prześlij obraz z telefonu lub CYTV; jakość i przyciemnienie pojawiają się, gdy tapeta jest dostępna. Usunięcie własnej tapety wymaga potwierdzenia; Anuluj ją zachowuje.

## Pogoda

Otwórz Ustawienia → Pogoda, pod Tapetami. Włącz pogodę i otwórz Miasto, aby wyszukać właściwy region i kraj, lub wybierz Automatycznie, aby określić przybliżone miasto według połączenia internetowego. VPN może zmienić wynik; jeśli miasta brakuje lub jest błędne, użyj wyszukiwania ręcznego. Wykryte lub wybrane miasto widać w ustawieniach. Wybierz °C / m/s lub °F / mph oraz dostępny format: krótki, aktualny, szczegółowy lub cztery dni. Podgląd pasuje do motywu; Przykład oznacza dane demonstracyjne. Liquid Glass obsługuje tylko krótki format. Ribbon i Atmosphere nie pokazują pogody. Wyłączenie zatrzymuje zapytania i ukrywa miasto, jednostki oraz format; wybór źródła pozostaje dostępny. Podczas awarii ostatnie dane mogą pozostać przez pewien czas; później pogoda znika do czasu odświeżenia.

Wybierz źródło prognozy: Auto, MET Norway lub Open-Meteo. Auto zaczyna od MET Norway, po błędzie raz próbuje Open-Meteo, a następnie korzysta z ostatniego działającego źródła i jego pamięci podręcznej. Wybór ręczny nigdy nie zmienia źródła automatycznie. Nowe ustawienia używają Auto; zapisane bez źródła zachowują Open-Meteo. Rzeczywiste źródło jest widoczne w ustawieniach. Dostępność zależy od sieci. MET odświeża dane najwyżej co trzy godziny; pamięć podręczna wygasa po sześciu godzinach. Brakujące pola są ukryte: MET nie podaje temperatury odczuwalnej ani prawdopodobieństwa opadów. Zakresy dobowe podsumowują punkty prognozy, nie zmierzone ekstrema.

Współrzędne trafiają do api.met.no lub api.open-meteo.com, wyszukiwania miast do geocoding-api.open-meteo.com. Opcjonalna automatyczna lokalizacja wysyła publiczny adres IP do get.geojs.io. Połączenia używają HTTPS; klucz API nie jest potrzebny. Miejsce, źródło i pamięć podręczna pozostają w telewizorze. Źródła danych zawierają warunki i autorstwo, w tym Norweski Instytut Meteorologiczny (MET Norway, CC BY 4.0).

Przycisk Źródła danych w nagłówku Pogoda otwiera informacje o usługach i licencjach.

## Tapeta z iPhone’a

Otwórz Ustawienia → Tapety → Prześlij własną tapetę → Prześlij z telefonu i zeskanuj kod. Wybierz JPG, PNG albo HEIC/HEIF, wykadruj, zaakceptuj ograniczenie jakości i wyślij. Na TV wybierz Zastosuj. Safari korzysta z natywnego HEIC; Chrome, Firefox i inne nowoczesne przeglądarki w razie potrzeby z dołączonego lokalnego dekodera. Konwersja odbywa się w telefonie bez zewnętrznej usługi. Anulowanie lub zmiana pliku ją zatrzymuje. Wejście: 32 MiB i 50 milionów pikseli; wyjście: do 1080p i 2 MiB. Przy błędzie wybierz inne zdjęcie lub JPG/PNG. Dotyczy strony telefonu, nie aplikacji Mac.

## Skonfiguruj Clean Your TV

Przed wyborem motywu użyj opcji **Debloat**, aby wybrać ustawienia reklam, poleceń, prywatności i powiadomień LG do zmiany. Sprawdź każdy wynik. Jeśli instalator nie może odczytać wartości początkowej, nie zapisze jej do automatycznego przywrócenia. Wybierz **Pomiń Debloat**, aby zachować bieżące ustawienia.

Jeśli telewizor odrzuci zmianę, sprawdź [jak ustawić prywatność pilotem w Twoim modelu (po angielsku)](../PRIVACY.md).

W obu edycjach można wyłączyć transmisje promocyjne LG, jeśli telewizor udostępnia to ustawienie.

W grupie Prywatność możesz osobno wyłączyć wysyłanie dzienników debugowania i dzienników awarii do LG. Ustawienie jest pomijane, jeśli nie można odczytać jego pierwotnej wartości. W trybie No-root oprogramowanie telewizora może odrzucić zmianę. Niektóre telewizory ponownie włączają wysyłanie dzienników debugowania przy starcie. Sprawdź ustawienie po ponownym uruchomieniu.

Aby cofnąć jedną zmianę, otwórz Debloat w menu konserwacji, korzystając z tego samego zapisanego połączenia z telewizorem. Wybierz ustawienie, sprawdź pierwotną wartość i potwierdź. Na obsługiwanych modelach możesz wyłączyć automatyczne uruchamianie LG Channels w menu Wszystkie ustawienia → Ogólne → Kanały → Automatyczne uruchamianie LG Channels.

W wydaniu Root otwórz Konserwacja → Debloat → Blokowanie domen reklamowych i śledzących. Włącz tę opcję, aby blokować wybrane domeny na tym telewizorze. Wyłącz ją, aby przywrócić oryginalny plik hosts. Aplikacje nadal mogą wyświetlać reklamy. Sprawdź ustawienie po aktualizacji Root.

Podczas odinstalowywania możesz przywrócić zapisane początkowe ustawienia Debloat. Jeśli pominiesz przywracanie, odinstalowywanie będzie kontynuowane bez zmiany tych ustawień.

Po udanej instalacji wybierz Classic, Liquid Glass lub Ribbon i włącz albo wyłącz pogodę. Ribbon nie obsługuje pogody; Liquid Glass używa formatu kompaktowego. Miasto jest szacowane z połączenia i można je zmienić w Home.

No-root z Developer Mode oferuje automatyczne przedłużanie; nadal sprawdzaj oficjalny licznik. W nowych instalacjach No-root przez istniejący dostęp root SSH karta Developer Mode jest ukryta. Root pozwala blokować aktualizacje firmware LG przez Homebrew Channel, w tym aktualizacje bezpieczeństwa; wymagany jest pełny restart przez Homebrew Channel. Aktualizacje CYTV są oddzielne.

Zachowaj obecne ustawienia pomija dostosowanie. Przełącznik pokazuje obecny stan funkcji trybu. Niezmienione ustawienia są zachowywane. Ponowna instalacja Root nadal usuwa preferencje CYTV zgodnie z opisem powyżej. Sprawdź wygląd na TV, a niepotwierdzone opcje w Home przed kolejną próbą.

## Aktualizacje na telewizorze z rootem

Jeśli w trybie Root widzisz tylko **Aktualizacje oprogramowania → Odzyskiwanie**, otwórz tę opcję, aby sprawdzić stan i możliwości odzyskiwania. W tej konfiguracji nie można wykonać aktualizacji z telewizora.

Jeśli skonfigurowano System Updater z funkcją samodzielnej aktualizacji, użyj **Aktualizacje oprogramowania → Otwórz centrum aktualizacji → Aktualizuj wszystko** dla Root lub No-root na telewizorze z rootem. Pozostaw telewizor włączony do zakończenia. Aby naprawić tylko aktualizator, otwórz Home i wybierz **Aktualizacje oprogramowania → Otwórz centrum aktualizacji → Odzyskiwanie → Zainstaluj ponownie System Updater**; Home i ustawienia zostaną zachowane. No-root bez roota nadal wymaga instalacji z komputera. Aby zaktualizować No-root z motywem Ribbon, użyj tej pełnej aktualizacji lub instalatora na komputerze. Starszy samodzielny Home Updater może wyświetlić komunikat, że podpisana aktualizacja jest niedostępna.

- Jeśli instalator wyświetlił **Root (eksperymentalny)**, pomiń aktualizacje z telewizora i konfigurację narzędzia System Updater. Aby zmienić wersję, zainstaluj Root ponownie z komputera. Potwierdź **Zainstalować Root ponownie?** tylko wtedy, gdy zgadzasz się na usunięcie ustawień CYTV.
- W standardowej instalacji Root wybierz **Aktualizuj wszystko** tylko wtedy, gdy przycisk jest aktywny, a na liście widnieje **Środowisko sterowania Home**.
- Starszy samodzielny **Aktualizator Root** aktualizuje tylko Home. Aby zaktualizować całą standardową instalację Root, [najpierw skonfiguruj System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer), a następnie wybierz **Zaktualizuj Root z tego komputera**.
- W bieżącym instalatorze użyj zapisanego połączenia Root. Aby zachować ustawienia, wybierz aktualizację zamiast ponownej instalacji. Anuluj oczekujące usuwanie tylko wtedy, gdy chcesz zachować Home.

Jeśli nie wiesz, jaki masz typ instalacji, aktualizacja jest niedostępna lub trwa odzyskiwanie, zatrzymaj się. Na komputerze wybierz **Konserwacja → Sprawdź stan telewizora** i użyj zapisanego połączenia.

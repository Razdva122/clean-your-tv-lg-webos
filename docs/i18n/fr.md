# Clean Your TV — guide d’utilisation

Clean Your TV donne à votre LG webOS un écran d’accueil personnel: vos applications dans votre ordre, sans rangées sponsorisées dans ce menu. Installez-le depuis un ordinateur ou un téléphone Android ; l’ordinateur peut ensuite rester éteint.

## 1. Télécharger l’installateur

Cliquez sur l’image de votre appareil. Les boutons téléchargent la dernière version publiée. Sur Mac, choisissez Apple Silicon (M1 ou plus récent) ou Intel: menu Apple → À propos de ce Mac.

[![Télécharger — Windows x64](../../assets/brand/downloads/windows.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-windows-x64-desktop.zip)
[![Télécharger — macOS Apple Silicon](../../assets/brand/downloads/macos-arm64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-arm64.zip)
[![Télécharger — macOS Intel](../../assets/brand/downloads/macos-x64.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-macos-x64.zip)
[![Télécharger — Linux x64](../../assets/brand/downloads/linux.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-linux-x64.deb)
[![Télécharger — Android ARM64](../../assets/brand/downloads/android.svg)](https://github.com/Razdva122/clean-your-tv-lg-webos/releases/latest/download/cytv-android-arm64.apk)

CYTV No-root Setup nécessite webOS 4.0 ou une version ultérieure. Sur les versions antérieures, utilisez le programme d’installation sur ordinateur.

Si [Homebrew Channel](../../README.md#install-with-homebrew-channel) affiche les deux programmes, choisissez **CYTV Root Setup** uniquement sur un téléviseur avec accès root. En Developer Mode sans root, ouvrez **CYTV No-root Setup**. Acceptez l’ajout du catalogue. Pour une nouvelle installation, suivez la liste de Setup. Installez CYTV Home, puis CYTV Overlay s’il figure dans la liste et enfin CYTV Helper. Revenez dans Setup après chaque installation. À 3/3 (2/2 sans Overlay), ouvrez Helper et confirmez le jumelage LG.

Si seul Overlay manque parmi les trois composants et que Setup propose de l’installer, installez-le depuis le même catalogue. Si vous avez déjà une installation à deux composants, conservez Home et Helper. N’ajoutez pas Overlay manuellement. Si Setup propose une migration, suivez ses instructions pour vérifier sur l’ordinateur si elle est possible.

Si Setup ne peut pas vérifier l’état de l’ancien Helper, assurez-vous qu’il est arrêté et sélectionnez **Check again**.

Si **CYTV Root Setup** affiche « **Accès Homebrew refusé** » lors de la vérification initiale, l’installation des paquets n’a pas encore commencé. Sous webOS 11 ou version ultérieure, mettez si nécessaire Homebrew Channel à jour vers la version 0.8.0 ou ultérieure. Dans Root Setup, sélectionnez **Vérifier l’état**. Si l’accès reste refusé, utilisez l’installateur pour ordinateur ou Android.

Si l’installation dans **CYTV Root Setup** est interrompue, rouvrez l’application et sélectionnez **Vérifier l’état**. Si l’option **Continuer l’opération initiale** apparaît, sélectionnez-la au lieu de recommencer.

<a id="choisir-une-édition"></a>

<a id="prérequis"></a>

## 2. Choisir une édition

Allumez la TV et connectez-la au même réseau domestique que votre ordinateur ou téléphone. Autorisez CYTV à accéder au réseau local si demandé.

- **No-root** — si vous n’avez pas d’accès root. Configurez Developer Mode ci-dessous.
- **Root** — si vous avez déjà un accès root par SSH. L’installateur ne roote pas la TV. N’activez pas Developer Mode sur cette TV ; conservez l’accès SSH et les données de récupération.

Choisissez Root. Le programme sélectionne automatiquement le paquet compatible. Si les mises à jour automatiques sont indisponibles, lisez les limites indiquées avant de confirmer.

Si l’installateur propose **No-root**, vous pouvez continuer avec votre connexion SSH root existante. Cette option ne nécessite pas Developer Mode.

[Guide d’installation détaillé](../INSTALL.md) · [Compatibilité](../COMPATIBILITY.md)

### Configurer Developer Mode (No-root)

Developer Mode permet à CYTV d’installer des apps sur un TV sans root.

1. Sur le TV, ouvrez LG Apps, cherchez Developer Mode et installez cette app.
2. Ouvrez Developer Mode et connectez-vous avec votre compte LG Developer. Si nécessaire, créez un compte sur [LG Developer](https://webostv.developer.lge.com).
3. Activez Dev Mode Status. Le TV redémarre. Ouvrez ensuite Developer Mode à nouveau.
4. Activez Key Server et laissez Developer Mode ouvert. Saisissez son IP Address comme adresse du TV dans CYTV.
5. Saisissez la Passphrase: les six caractères affichés dans Developer Mode sur le TV. Respectez les majuscules et minuscules.

Utilisez le code du TV, pas le mot de passe du compte LG. Si aucun code n’apparaît, activez Key Server.

L’appairage est une étape distincte: quand le TV le demande, autorisez CYTV avec la télécommande. Si le téléviseur refuse la demande, confirmez dans CYTV que vous souhaitez réessayer avec le même téléviseur.

Si la connexion à la commande à distance est refusée, laissez le téléviseur allumé et vérifiez depuis votre ordinateur l’accès au port TCP 3001. Choisissez ensuite **Réessayer** dans l’installateur pour ordinateur.

Si un avertissement indique que les entrées HDMI n’ont pas pu être lues lors de la première installation de No-root, vous pouvez continuer avec les applications détectées.

Gardez Developer Mode actif: avant la fin du compte à rebours, ouvrez-le et appuyez sur EXTEND avec le TV connecté à Internet. À expiration, LG peut supprimer ces apps.

<a id="installation-et-langue"></a>

## 3. Ouvrir l’installateur

- **Windows x64:** téléchargez `cytv-windows-x64-desktop.zip`, choisissez **Extraire tout** dans l’Explorateur, puis ouvrez `cytv-desktop/cytv-desktop.exe`. Gardez le dossier `_internal` à côté.
- **macOS 13+:** décompressez `cytv-macos-arm64.zip` pour Apple Silicon ou `cytv-macos-x64.zip` pour Intel. Placez `cytv.app` dans Applications et ouvrez-la ; autorisez l’accès au réseau local. En cas de blocage d’un téléchargement fiable, utilisez Confidentialité et sécurité → Ouvrir quand même, sans désactiver Gatekeeper.
- **Linux x64:** sous Ubuntu 22.04+, Debian 12+ ou Mint 21+, installez `cytv-linux-x64.deb` avec le gestionnaire graphique de paquets, puis ouvrez Clean Your TV depuis le menu. Internet peut être nécessaire pour les bibliothèques. Linux ARM n’est pas fourni.

**Android ARM64:** utilisez un téléphone ARM 64 bits avec Android 7+ et WebView/Chrome 108+. Ouvrez l’APK téléchargé et autorisez l’installation depuis cette source si Android le demande. Ouvrez CYTV ; la langue se choisit en haut à droite. Mettez à jour sans désinstaller ni effacer les données.

L’assistant utilise initialement la langue du système et mémorise votre choix explicite. Sur le téléviseur, ouvrez **Paramètres → Langue** et choisissez une langue ou l’option automatique du système. Les préférences du téléviseur et de l’installateur sont indépendantes. Les codes figurent dans l’[index des langues](../LANGUAGES.md).

## 4. Installer sur le téléviseur

1. Sur ordinateur, choisissez **Configurer mon téléviseur**, puis sélectionnez votre téléviseur dans la liste. S’il n’y figure pas, saisissez son adresse IP ou choisissez **Recherche étendue**, sélectionnez votre réseau domestique et cliquez sur **Rechercher sur ce réseau**. La recherche contacte d’autres appareils de ce réseau. Sur Android, recherchez votre téléviseur sur le réseau et sélectionnez-le, ou saisissez son adresse IP.
2. Choisissez **No-root** ou **Root** et vérifiez le téléviseur sélectionné avant de continuer. Pour No-root, suivez le guide de Developer Mode étape par étape. Si le téléviseur est déjà prêt, vous pouvez passer cette étape.
3. No-root: saisissez le code de Developer Mode et acceptez la demande sur la TV. Root: utilisez vos identifiants SSH. N’acceptez une nouvelle identité SSH que pour votre propre TV sur un réseau fiable. Si une clé enregistrée a changé, arrêtez-vous et recherchez la cause.
4. Suivez l’assistant. Gardez la TV allumée, le même réseau et CYTV ouvert jusqu’à la fin. Ne forcez pas l’arrêt de l’application Android.

Le lien avec une étoile sur l’écran des résultats ouvre le projet sur GitHub. Vous pouvez fermer l’assistant sans ouvrir ce lien.

**Maintenance → Vérifier l’espace uniquement**. Choisissez un téléviseur No-root associé (Developer Mode). Estimations uniquement. Aucun paquet ne sera envoyé.

Une seule estimation couvre Home et Helper. Seuls les programmes d’installation avec un paquet distinct pour l’économiseur d’écran proposent l’option 1080p.

Si le paquet complet ne tient pas lors de la première installation de No-root via Developer Mode, CYTV peut afficher deux estimations. Confirmez uniquement si vous souhaitez les vidéos 1080p et les images fixes sans les vidéos 4K fournies. Entrée annule. En cas d’interruption, conservez la connexion enregistrée et les données de récupération. La configuration ne peut se terminer qu’après vérification de tous les paquets. Une interruption peut nécessiter une désinstallation distincte. Seuls les paquets vérifiés de cette installation peuvent être supprimés.

Si l’option 1080p est indisponible, consultez la raison sous l’estimation de l’espace. Si la vérification ne confirme pas une première installation, conservez les fichiers sur le téléviseur et partagez le rapport de diagnostic.

Si le téléchargement des icônes est lent sur ordinateur, choisissez « Ignorer les icônes restantes » pour continuer.

Dans l’installateur pour ordinateur, après une vérification réussie de la connexion, choisissez **Continuer la configuration** pour conserver la même connexion et la même édition. L’assistant explique l’état d’une installation précédente ; les résultats techniques sont dans **Détails**. Si une opération précédente nécessite une récupération, utilisez d’abord l’action proposée. L’assistant vérifie les versions installées et demande confirmation avant toute modification. Les demandes de redémarrage enregistrées sont revérifiées ; l’assistant ne demande un redémarrage que si le nettoyage en cours le nécessite.

Si l’installateur Root propose de remplacer l’intégration Home actuelle, confirmez uniquement si vous souhaitez rétablir LG Home et poursuivre. En cas de refus, le Home actuel reste actif.

Pour la configuration Root, l’installateur utilise automatiquement un stockage temporaire interne vérifié si nécessaire ; aucune clé USB n’est requise et, si la vérification du stockage échoue, conservez les données de récupération et enregistrez un rapport de diagnostic.

<a id="candidat-non-publié--installer-root-avec-homebrew"></a>

### Si CYTV Installer est déjà ouvert sur le téléviseur

Choisissez **Installer et activer** et confirmez une fois. L’installateur configure ensemble Root Home, Root Updater et System Updater. La touche Accueil ouvrira Root Home, sauf si l’arrêt d’urgence est enclenché. Si l’installateur vous invite à poursuivre la configuration de Root sur un ordinateur, suivez cette indication. S’il propose No-root, utilisez l’installateur pour ordinateur ou Android.

Si vous choisissez Ribbon dans No-root ou dans l’édition standard de Root Home, votre fond d’écran et les cartes apparaissent au démarrage. Dans une application en plein écran ou sur une entrée HDMI, appuyez sur Home pour afficher les cartes par-dessus l’image. Retour masque le bandeau et vous ramène au même écran. Pour déplacer une carte directement dans le bandeau, maintenez OK enfoncé sur la carte jusqu’à ce que les flèches apparaissent. Relâchez OK et utilisez les flèches gauche et droite pour déplacer la carte. Appuyez sur OK pour enregistrer ou sur Retour pour annuler.

Après l’installation, Root Home ouvre **Configurer le téléviseur**. Choisissez un thème intégré dans **Thèmes**. Ouvrez **Modifier les réglages LG**, cochez les options de publicité et de recommandations à modifier et choisissez **Appliquer les réglages sélectionnés**. Vérifiez le résultat de chaque option. Pour retrouver les valeurs d’origine enregistrées, cochez les options et choisissez **Rétablir les réglages sélectionnés**. Sélectionnez **Ouvrir Home** pour accéder à l’accueil. Pour rouvrir le panneau plus tard, ouvrez **Paramètres → Avancé → Configurer le téléviseur**.

Si l’installateur signale un problème, suivez l’instruction affichée. Enregistrez le rapport de diagnostic pour conserver une copie sur ce téléviseur. Rouvrez le rapport dans l’installateur ou dans la rubrique de récupération de la vignette pour le lire ou scanner son code QR avec votre téléphone. La liste indique les vérifications terminées, l’étape en cours et les échecs. Scannez le code QR pour télécharger le rapport JSON ou ouvrir le brouillon GitHub prérempli. Décrivez le problème avant l’envoi.

Si vous supprimez uniquement CYTV Root Setup, Root Home continue de fonctionner. Gardez le programme d’installation pour accéder à la récupération et à la désinstallation complète sur le téléviseur.

Pour désinstaller depuis le téléviseur, ouvrez **Paramètres → Avancé → Récupération de Clean Your TV** dans Root Home et confirmez la suppression complète. Si un redémarrage complet est demandé, redémarrez le téléviseur, rouvrez Clean Your TV et reprenez la suppression. Une fois celle-ci vérifiée, vous pouvez aussi retirer la vignette de l’installateur depuis l’écran de résultat.

### Home Chooser (facultatif, Root)

Si le programme d’installation du téléviseur exige Home Chooser, installez-le et ouvrez-le avant d’installer Home. Si Clean Your TV gère déjà la touche Home, rétablissez d’abord LG Home dans Clean Your TV. Choisissez ensuite le lanceur dans Home Chooser.

Si Home Chooser est installé, **CYTV Root Setup** lui laisse la gestion du bouton Home. Avant l’installation, choisissez LG Home dans Home Chooser et revenez dans Setup. Après l’installation, sélectionnez Clean Your TV Home dans Home Chooser. Sinon, **Clean Your TV** gère ce bouton.

**Ordinateur ou Android**

Si [Home Chooser](https://github.com/webosbrew/home-chooser) est installé depuis Homebrew Channel, la configuration Root affiche une étape supplémentaire : **Comment le bouton Home doit-il fonctionner ?** Sans Home Chooser, cette étape n’apparaît pas.

Lors de l’installation standard de Root depuis un ordinateur, les deux modes installent Overlay pour Ribbon. Si Clean Your TV gère le bouton Home, sélectionnez Ribbon dans les réglages. Home Chooser est alors facultatif.

- **CYTV remplace Home** (par défaut) : Clean Your TV contrôle le bouton Home avec **Modifier Home**.
- **Home Chooser remplace Home** : Home Chooser gère le bouton Home et **Modifier Home** reste désactivé.

Après avoir installé Home Chooser, ouvrez-le une fois. Avant l’installation, **LG Home** doit être sélectionné dans Home Chooser ; sinon, la configuration s’arrête jusqu’à ce que vous le sélectionniez. Après l’installation, ouvrez Home Chooser et sélectionnez **Clean Your TV Home**.

Le programme d’installation sur ordinateur vérifie automatiquement votre choix. Sélectionnez **Plus tard** pour terminer sans tester le bouton Home. Dans ce mode, le commutateur de contrôle du bouton Home est masqué dans les réglages.

**Avant de supprimer Clean Your TV, sélectionnez LG Home dans Home Chooser.**

## 5. Vérifier la télécommande

1. Ouvrez une autre application sur la TV et appuyez brièvement sur **Home**. Clean Your TV doit s’ouvrir. Indiquez votre observation dans l’assistant ; ignorez le test si vous ne l’avez pas effectué.
2. Vérifiez flèches, OK, Retour, volume et son.

<a id="utilisation-et-récupération"></a>

## 6. Utilisation et récupération

Si après la récupération de No-root il reste à configurer les mises à jour et le retour en arrière, exécutez `cytv enable-system-updates` sur votre ordinateur. Sélectionnez la même connexion SSH root enregistrée et confirmez. Ne réinstallez pas Home.

La confirmation de la suppression d’un fond personnel efface aussi le fichier correspondant de la bibliothèque de fonds du téléviseur.

Pendant la récupération, consultez séparément la destination de la touche Accueil, l’état vérifié des paquets et l’étape en attente. Si une vérification manque, conservez la connexion enregistrée et suivez l’étape indiquée. Le rapport de diagnostic reprend ces informations.

Dans la grille Home, tournez la molette de la Magic Remote pour vous déplacer par ligne. Une fois le défilement arrêté, pointez une tuile visible pour commencer le prochain mouvement de molette depuis sa ligne ; pointer seul ne fait pas défiler la grille. Dans Ribbon, la molette parcourt le ruban.

Si le téléviseur ne peut pas identifier quelle demande Root a abouti, quittez le programme d’installation. Si une installation précédente est restée en suspens, ouvrez les options de récupération de la connexion enregistrée du téléviseur.

Exécutez `cytv status --read-only` avec la connexion enregistrée. Saisissez le mot de passe SSH si demandé. Le profil et les données de récupération restent intacts. Si possible, terminez avec LG Home pour laisser le contrôle de Home désactivé. Sinon, conservez les données et ne relancez pas l’installation.

Pour migrer l’environnement de démarrage de Root existant, désactivez **Change Home** et exécutez `cytv migrate-root-startup --edition root` avec la connexion Root SSH enregistrée. L’application et les préférences sont conservées. La migration s’arrête si une désinstallation précédente a déjà modifié l’installation. Ensuite, activez Change Home et choisissez les sources de démarrage dans les paramètres Home.

Pour épingler une entrée HDMI, sélectionnez-la dans **+ / Ajouter une application**. Appuyez sur OK pour basculer vers cette entrée. Maintenez OK pour déplacer ou masquer sa tuile.

Dans **+ / Ajouter une application**, appuyez sur ← depuis une ligne pour accéder aux filtres. Avec ← ou →, choisissez **Tout**, **Masqués** ou **Entrées HDMI**. Appuyez sur ↓ pour revenir à la liste. Pour ajouter plusieurs tuiles, appuyez sur → depuis une ligne, choisissez **Sélection multiple** et cochez les éléments avec OK. La sélection est conservée lorsque vous changez de filtre. Appuyez sur → puis confirmez **Ajouter (N)**, ou sur Retour pour annuler.

Dans l’édition Root, si le téléviseur détecte une source connectée qui n’envoie pas d’image, l’entrée affiche **Aucun signal**. Vous pouvez toujours l’ouvrir avec OK.

Les flèches sélectionnent, OK ouvre ; maintenez OK pour réorganiser. Un appui bref sur Retour conserve la navigation et la confirmation de sortie de l’application. Home ouvre le lanceur si le contrôle est actif.

Pour modifier les tuiles avec des appuis courts, ouvrez **Paramètres de Home → Tuiles et grille → Modifier les tuiles**. Appuyez sur OK pour sélectionner une tuile, déplacez-la avec les flèches puis appuyez sur OK pour la poser. Retour annule le déplacement ou quitte la modification.

Si la télécommande se déconnecte temporairement, laissez la commande de Home activée. Elle reprend dès que le téléviseur détecte à nouveau la télécommande.

**Appuyez trois fois sur Home en deux secondes**, en relâchant entre les appuis. Cela rétablit LG Home et arrête le contrôle sans effacer vos préférences.

No-root: Pour relancer le contrôle de Home, ouvrez Home Helper, choisissez Démarrer Helper et confirmez. Votre choix d’écran Home est conservé. Root: activez **Changer Home** dans les paramètres de Home pour reprendre. **Ouvrir LG Home une fois** ouvre LG Home une fois sans modifier la destination de Home. Pour rétablir LG Home comme destination permanente, désactivez **Changer Home**. N’exécutez jamais les deux contrôleurs ensemble. Si la panne revient, laissez LG Home actif. Si le téléviseur affiche **Restaurer LG Home**, cette action définit LG Home comme écran par défaut.

Si Home Helper est arrêté, vous pouvez aussi choisir **Démarrer Helper** dans les paramètres de l’écran Home ou de l’économiseur d’écran. Le panneau vérifie si Helper est en cours d’exécution. L’état de la commande du bouton Home peut encore être indisponible.

Sur les téléviseurs où LG Home s’ouvre sous forme de panneau, activer ou désactiver **Change Home** dans Root peut redémarrer brièvement l’interface du téléviseur. Après un redémarrage ou une panne, ouvrez Clean Your TV et réactivez **Change Home** pour reprendre le contrôle. LG Home reste accessible.

Pour libérer de la place après le retour à une version antérieure de Home, ouvrez **Paramètres → Thèmes**, choisissez **Supprimer** pour le thème téléchargé indisponible et confirmez.

## Besoin d’aide ?

Dans le programme d’installation sur ordinateur, appuyez sur **Ctrl+F** (**⌘F** sur Mac) pour rechercher un mot ou un code d’erreur dans les détails de l’opération. Entrée passe au résultat suivant, Maj+Entrée au précédent. Échap efface la recherche.

Si la première connexion à Developer Mode a été interrompue pendant la désinstallation de No-root, consultez les options de récupération sur le même ordinateur pour le même téléviseur enregistré. Si nécessaire, activez Key Server et saisissez le code affiché sur le téléviseur. En cas d’erreur `ssh-key-file`, vérifiez l’accès à la clé locale d’origine et conservez le profil.

Si l’installation de No-root s’arrête avec un avertissement concernant Ribbon, gardez votre installation actuelle ou utilisez un programme d’installation avec une version plus récente de Home. Pour réinstaller la même version, désinstallez d’abord entièrement CYTV. Vous perdrez vos préférences CYTV et l’appairage.

Si `ssh-identity-changed` s’affiche, arrêtez-vous et vérifiez la clé SSH du téléviseur. [Récupération après un changement de clé SSH](../RECOVERY.md#ssh-identity-changed)

Après avoir réinitialisé votre téléviseur No-root aux réglages d’usine, choisissez **Reconnecter après la réinitialisation d’usine** si la clé a changé. Suivez les étapes sur votre réseau domestique de confiance. L’ancien profil et le dossier de désinstallation sont conservés.

Si l’installation reste inachevée sur ordinateur, choisissez **Examiner les options de récupération** sur l’écran des résultats, puis **Continuer** à la question **Vérifier les options de récupération ?**. L’assistant utilise la même connexion enregistrée au téléviseur. Avec No-root, si le résultat concernant les paquets est inconnu, choisissez d’abord **Vérifier l’état du téléviseur** si ce bouton est proposé. Confirmez séparément la modification proposée. Si l’installation reste bloquée, conservez la connexion et les données de récupération.

Si le programme d’installation de No-root indique que le téléviseur est en veille, allumez-le avec la télécommande et attendez l’écran d’accueil. Choisissez **Examiner les options de récupération** et confirmez **Terminer la configuration de No-root ?** si cette option apparaît. Les paquets déjà installés seront réutilisés.

Si No-root propose **Relancer la vérification du stockage**, choisissez cette option pour vérifier le même téléviseur en lecture seule. Une fois la vérification réussie, confirmez l’installation séparément. Si une opération reste en cours, choisissez **Examiner les options de récupération**.

Dans le diagnostic du bouton Home pour No-root sur ordinateur ou Android, choisissez l’appui habituel sur Home ou la situation à enregistrer : Home depuis la TV en direct, Retour en quittant une application, le premier appui sur Home après la veille ou le son lorsque Home est en plein écran. Préparez l’écran de départ et attendez la consigne avant d’utiliser la télécommande. Indiquez ce que vous avez vu et entendu, puis enregistrez le rapport.

Si l’installateur de bureau a vérifié les paquets mais que la touche Home n’ouvre pas Clean Your TV, choisissez **Diagnostic du bouton Home** avec No-root ou **Vérifier l’état du téléviseur** avec Root sur l’écran des résultats. Avec No-root, le résultat déjà enregistré s’affiche. Utilisez **Enregistrer le rapport de diagnostic** pour en conserver une copie.

Pour garder une copie sur ordinateur, choisissez **Enregistrer le rapport de diagnostic…** sur l’écran des résultats. Pour demander de l’aide, choisissez **Signaler un problème**, relisez le brouillon, puis choisissez **Copier le brouillon** et **Ouvrir le formulaire**. Collez le texte du brouillon dans **What is visible now?**. Si vous avez enregistré le fichier JSON, joignez-le dans **Saved diagnostic report**.

Pour demander de l’aide, indiquez l’opération, l’étape et la dernière vérification réussie affichées sur l’écran de résultat. Si vous avez lancé Doctor après un arrêt de l’installation, cet écran présente le résultat du diagnostic. Le brouillon mentionne séparément l’échec de l’installation.

Si le téléviseur refuse `codecache` lors du [nettoyage de WAM](../WAM-CLEANUP.md) avec Root, le programme peut vous demander de confirmer séparément la suppression de `cache` uniquement. La réponse par défaut est **Non**. Vérifiez l’espace libre dans `/var/lib` avant de relancer l’installation.

**No-root · Restauration de la source non confirmée**

Le téléviseur indique toujours l’application supprimée Clean Your TV comme source. Avec la télécommande, choisissez une entrée HDMI connectée ou la TV en direct, puis réessayez de revenir à LG Home.

[Signaler un problème](../FEEDBACK.md) · [Récupération — anglais](../RECOVERY.md) · [Mettre à jour ou supprimer — anglais](../MAINTENANCE.md) · [Autres langues](../LANGUAGES.md)

### Suppression simple

Si l’installation de Root Beta est interrompue, gardez la connexion Root enregistrée et choisissez No-root via Root SSH pour le même téléviseur. Le programme sélectionne la récupération dès qu’il reconnaît l’interruption. Sauvegardez vos préférences avant de confirmer la suppression. Après un redémarrage demandé, reprenez la même connexion. Les fichiers IPK vérifiés sont supprimés automatiquement.

Choisissez **Désinstaller Clean Your TV** dans Maintenance avec la même connexion enregistrée. Confirmez une fois. Les applications et fichiers connus du projet présents sont supprimés ; les éléments absents sont ignorés, même après une installation partielle.

Si l’installation Root propose de reprendre une ancienne suppression No-root et que l’accès SSH via Developer Mode est indisponible, choisissez **Désinstaller Clean Your TV** avec la connexion Root enregistrée et confirmez la suppression complète. Relancez l’installation Root séparément après vérification de la suppression.

Quand demandé, débranchez l’alimentation TV, rebranchez-la, attendez le retour du réseau. Veille ou Quick Start n’est pas un redémarrage complet ; CYTV ne redémarre pas le téléviseur automatiquement. Si le nettoyage nécessite un accès Root, utilisez votre connexion Root existante au même téléviseur. Sans cet accès, le nettoyage reste incomplet. Si le téléviseur est occupé, patientez et réessayez. Le succès apparaît seulement après vérification du nettoyage final. Gardez les clés et rapports d’origine. Les commandes d’urgence et le consentement au partage restent applicables.

Si l’installateur sur ordinateur attend le téléviseur, choisissez **Poursuivre la désinstallation** quand le bouton apparaît. Choisissez **Annuler** pour arrêter l’attente ou **Réessayer** pour vérifier la connexion manuellement.

Si **Revenir à LG Home** apparaît pendant la désinstallation, sélectionnez cette option. Une fois la restauration vérifiée, choisissez **Poursuivre la désinstallation**. Si vous revenez à LG Home directement depuis le menu de maintenance, les applications restent installées.

Si le programme d’installation No-root sur ordinateur propose un nouvel appairage à cette étape, poursuivez et acceptez la demande de CYTV sur le téléviseur avec la télécommande.

Si l’installateur ne peut pas vérifier la suppression, le nettoyage final, les commandes du téléviseur ou le résultat de l’opération sur les paquets, ou signale des chemins de projet modifiés, choisissez **Examiner les options de récupération** avec la connexion d’origine enregistrée. Confirmez séparément la poursuite si l’installateur la propose. Si la récupération d’une installation No-root propose **Vérifier l’état du téléviseur**, choisissez cette option et conservez les données de récupération.

Si l’installateur ne peut pas vérifier le redémarrage complet demandé, enregistrez et joignez le rapport de diagnostic. Conservez la connexion enregistrée et les données de récupération. Ne répétez pas les coupures de courant et n’effacez pas manuellement l’opération inachevée.

Quand l’installateur sur ordinateur affiche **La suppression de Clean Your TV est vérifiée.**, choisissez **Fermer** pour terminer ou **Configurer mon téléviseur** pour lancer une nouvelle installation sur le même téléviseur avec la même édition et la même connexion.

Si la configuration de Root s’arrête après la désinstallation, choisissez **Examiner les options de récupération** avec la même connexion enregistrée. Si la suppression complète des deux éditions est proposée, confirmez uniquement pour repartir de zéro. Attendez la vérification avant de relancer la configuration.

**Réinstaller Root :** Choisissez **Configurer mon téléviseur → Root** avec la connexion enregistrée et confirmez **Réinstaller Root ?**. L’installateur rétablit LG Home et supprime entièrement Clean Your TV, ses outils de mise à jour, Home Helper et les préférences enregistrées. Après vérification de la suppression, il installe et active les paquets et l’environnement Root fournis avec cet installateur. Les autres apps du TV et l’accès root/SSH existant sont conservés.

Si la connexion SSH est interrompue pendant la suppression, laissez le programme d’installation ouvert sur l’ordinateur. Il tentera de se reconnecter au même téléviseur et de vérifier ce qu’il reste à supprimer. Une fois la suppression complète confirmée, la réinstallation reprendra automatiquement.

Si le programme ne parvient toujours pas à confirmer la suppression, arrêtez-vous. Conservez la connexion enregistrée et les données de récupération. Choisissez **Examiner les options de récupération** pour vérifier la prochaine étape avant de confirmer la suite de la suppression. Dans le même installateur, **Reprendre la réinstallation de Root** peut relancer la suppression immédiatement. Après vérification de la suppression, choisissez **Poursuivre l’installation de Root**. **Désinstaller Clean Your TV** seul ne lance jamais une nouvelle installation. Lors d’une réinstallation, votre choix actuel pour le bouton Home est présélectionné.

Si le programme vous demande de rétablir LG Home au préalable, choisissez **Maintenance → Revenir à LG Home** avec la même connexion Root. Attendez la confirmation et relancez l’installation.

Si l’assistant demande un redémarrage complet pendant le nettoyage, débranchez le téléviseur, rebranchez-le et allumez-le. Une fois le démarrage terminé, choisissez **J’ai redémarré le téléviseur — vérifier et continuer**.

### Modifier les réglages LG et terminer la récupération Root

Dans l’installateur de bureau, ouvrez **Maintenance → Options avancées → Ajuster les réglages LG (Debloat)** avec la connexion TV enregistrée. Sélectionnez les réglages à modifier, choisissez **Appliquer les réglages sélectionnés**, puis vérifiez les résultats. Si une opération reste en attente, choisissez d’abord **Examiner les options de récupération** avec sa connexion d’origine enregistrée.

- [Reprendre la configuration de Root sur un LG C3](../RECOVERY.md#continue-interrupted-root-setup-on-lg-c3) Utilisez le programme d’installation sur ordinateur qui a lancé la configuration.
- [Mise à jour Root interrompue](../RECOVERY.md#interrupted-standalone-root-update)
- [Retour à la version précédente interrompu après récupération sur ordinateur](../RECOVERY.md#interrupted-rollback-after-computer-recovery)
- [Root Updater](../RECOVERY.md#standalone-root-updater-rollback-readiness)
- [Root System Updater](../RECOVERY.md#root-system-rollback-readiness-candidate)

<!-- Legacy anchors retained for existing links. Detailed references: -->
<a id="python-facultatif-pour-root-dans-v110"></a>
<a id="blocage-du-micrologiciel-lg-dans-120"></a>
<a id="nouveautés-de-130-récupération-guidée-sur-ordinateur"></a>
<a id="nouveautés-de-130--12"></a>
<a id="candidat-non-publié--récupération-du-son-hdmi-root"></a>
<a id="thèmes-154"></a>
<a id="catégories-des-paramètres-candidat-non-publié"></a>
<a id="résolution-graphique-automatique-candidat"></a>
<a id="mises-à-jour-et-suppression"></a>
<a id="aide-et-autres-instructions"></a>
<a id="thèmes"></a>
<a id="catégories-des-paramètres-154"></a>
<a id="résolution-graphique-automatique-160"></a>
<a id="espace-de-stockage"></a>

Références détaillées en anglais: [prérequis](../COMPATIBILITY.md) · [commandes](../CONTROLS.md) · [thèmes](../THEMES.md) · [mises à jour](../UPDATES.md).

<a id="candidat-unreleased--ancien-nodejs-du-tv"></a>
<a id="ancien-nodejs-du-tv-publié-dans-v1120"></a>
<a id="suppression-simple-v1110"></a>

## Réglages

En l’absence de préférence enregistrée, l’économiseur d’écran est activé par défaut. Pour le désactiver, ouvrez **Réglages de Home → Économiseur d’écran**.

Dans **Réglages → Tuiles et grille**, activez **Applications les plus utilisées en premier**. L’ordre du dock est conservé. Maintenez OK pour déplacer ou masquer une tuile dans l’ordre manuel. Désactivez l’option pour revenir à l’ordre manuel. L’option figure aussi à la fin des réglages du programme d’installation cytv.

Utilisez ↑ ↓ pour choisir une catégorie, puis → ou OK pour y entrer. ← revient aux catégories ; Retour y revient d’abord, puis ferme les réglages. En revenant dans une section, le dernier contrôle disponible reprend le focus. Dans Colonnes, les flèches suivent la grille de trois colonnes. Dans Langue, le focus se place sur la langue choisie.

Dans **Thèmes**, appuyez sur la flèche droite pour accéder aux thèmes installés. Appuyez sur OK sur une carte pour appliquer le thème. Choisissez **Ajouter un thème** pour recevoir un thème depuis un ordinateur ou saisir son identifiant.

Dans la **Galerie de thèmes**, une flèche entre deux versions indique une mise à jour disponible. Avant de supprimer une copie de Minimal, vérifiez sa version et sa source. La mention **Original** désigne la version de @invrnt et **Fork** celle de @razdva122.

Dans **Réglages → Touche Home → Format de l’heure**, choisissez **Automatique (région du téléviseur)**, **12 heures** ou **24 heures**.

**Réglages → Signaler un bug → Ouvrir le formulaire sur GitHub**

Scannez le code QR pour ouvrir le formulaire sur votre téléphone. Les deux options préremplissent les informations disponibles sur le téléviseur, le micrologiciel, le SDK webOS, l’édition, Home, Helper, le thème et la langue. Vérifiez-les et décrivez le problème et les étapes pour le reproduire avant l’envoi.

Dans l’édition No-root, ouvrez **Réglages → Touche Home → Rester sur HDMI ou la TV en direct à la sortie de veille**.

Si le téléviseur affiche déjà une console, la TV en direct ou une autre entrée à la sortie de veille, cet écran reste affiché. Le bouton Home fonctionne comme d’habitude. L’option est désactivée par défaut.

Si No-root ne peut pas lire l’état de Home, choisissez Réessayer. Un contrôle indisponible ne signifie pas que Home est désactivé. Dans Fonds d’écran, transférez une image depuis le téléphone ou CYTV ; qualité et assombrissement apparaissent lorsqu’un fond est disponible. La suppression d’un fond personnel demande confirmation ; Annuler le conserve.

## Météo

Ouvrez Réglages → Météo, sous Fonds d’écran. Activez la météo puis ouvrez Ville pour rechercher et choisir la bonne région et le bon pays, ou choisissez Automatique pour une ville approximative selon votre connexion. Un VPN peut modifier le résultat ; utilisez la recherche manuelle si la ville manque ou est incorrecte. La ville détectée ou choisie apparaît dans les réglages. Choisissez °C / m/s ou °F / mph et un format disponible : compact, actuel, détaillé ou quatre jours. L’aperçu suit le thème ; Exemple indique des données fictives. Liquid Glass accepte uniquement le format compact. Ribbon et Atmosphere n’affichent pas la météo. La désactivation arrête les requêtes et masque la ville, les unités et le format ; le choix de la source reste disponible. En cas de panne, les données récentes peuvent rester temporairement ; ensuite la météo est masquée jusqu’à son actualisation.

Choisissez la source des prévisions : Auto, MET Norway ou Open-Meteo. Auto commence par MET Norway, essaie une fois Open-Meteo en cas d’échec, puis réutilise la dernière source fonctionnelle et son cache. Le choix manuel ne change jamais automatiquement de source. Les nouveaux réglages utilisent Auto ; les anciens réglages sans source conservent Open-Meteo. La source réelle est affichée. La disponibilité dépend du réseau. MET s’actualise au plus toutes les trois heures ; le cache expire après six heures. Les champs absents sont masqués : MET ne fournit ni température ressentie ni probabilité de précipitations. Les plages quotidiennes résument des points de prévision, pas des extrêmes mesurés.

Les coordonnées sont envoyées à api.met.no ou api.open-meteo.com, les recherches de villes à geocoding-api.open-meteo.com. La localisation automatique facultative transmet votre IP publique à get.geojs.io. Les connexions utilisent HTTPS ; aucune clé API n’est nécessaire. Le lieu, la source et le cache restent sur le téléviseur. Sources des données présente les conditions et crédits, dont l’Institut météorologique norvégien (MET Norway, CC BY 4.0).

Le bouton Sources des données dans l’en-tête Météo ouvre les informations sur les services et licences.

## Photo iPhone comme fond d’écran

Ouvrez Paramètres → Fonds d’écran → Importer un fond d’écran personnel → Envoyer depuis le téléphone et scannez le code. Choisissez JPG, PNG ou HEIC/HEIF, recadrez, acceptez la limite de qualité et envoyez. Choisissez Appliquer sur le TV. Safari utilise HEIC natif ; Chrome, Firefox et les autres navigateurs modernes utilisent le décodeur local inclus si nécessaire. La conversion reste sur le téléphone, sans service externe. Annuler ou changer de fichier arrête la conversion. Entrée : 32 Mio et 50 millions de pixels ; sortie : 1080p et 2 Mio maximum. En cas d’échec, essayez une autre photo ou JPG/PNG. Cela concerne la page du téléphone, pas l’app Mac.

## Configurer votre Clean Your TV

Avant de choisir un thème, utilisez **Debloat** pour sélectionner les réglages LG de publicité, de recommandations, de confidentialité et de notifications à modifier. Vérifiez chaque résultat. Si la valeur d’origine ne peut pas être lue, elle ne peut pas être enregistrée pour une restauration automatique. Choisissez **Ignorer Debloat** pour conserver vos réglages.

Si le téléviseur refuse un réglage, consultez le [guide de confidentialité à la télécommande pour votre modèle (en anglais)](../PRIVACY.md).

Les deux éditions peuvent désactiver les flux promotionnels LG si le téléviseur propose ce réglage.

Dans Confidentialité, vous pouvez désactiver séparément l’envoi des journaux de débogage et des journaux d’erreurs à LG. Si la valeur initiale est illisible, le réglage est ignoré. En mode No-root, le micrologiciel peut refuser le changement. Certains téléviseurs réactivent l’envoi des journaux de débogage au démarrage. Vérifiez le réglage après avoir redémarré.

Pour annuler une seule modification, ouvrez Debloat dans Maintenance avec la même connexion enregistrée au téléviseur. Choisissez le réglage, vérifiez sa valeur d’origine et confirmez. Sur les modèles compatibles, désactivez le démarrage automatique de LG Channels dans Tous les paramètres → Général → Chaînes → Démarrage automatique de LG Channels.

Dans l’édition Root, ouvrez Maintenance → Debloat → Blocage des domaines de publicité et de suivi. Activez cette option pour bloquer certains domaines sur ce téléviseur. Désactivez-la pour restaurer le fichier hosts d’origine. Certaines applications peuvent encore afficher des publicités. Vérifiez ce réglage après une mise à jour de Root.

Lors de la désinstallation, vous pouvez rétablir les valeurs d’origine enregistrées par Debloat. Si vous ignorez la restauration, la désinstallation se poursuit sans modifier ces réglages.

Après une installation réussie, choisissez Classic, Liquid Glass ou Ribbon et activez ou désactivez la météo. Ribbon ne prend pas en charge la météo ; Liquid Glass utilise le format compact. La ville est estimée selon votre connexion et peut être modifiée dans Home.

No-root avec Developer Mode propose la prolongation automatique ; surveillez toujours le compteur officiel. Dans les nouvelles installations No-root via un accès SSH root existant, l’onglet Developer Mode est masqué. Root permet de bloquer les mises à jour du micrologiciel LG via Homebrew Channel, y compris celles de sécurité ; un vrai redémarrage via Homebrew Channel est requis. Les mises à jour CYTV restent distinctes.

Conserver les réglages actuels permet de passer la personnalisation. L’interrupteur affiche l’état actuel de la fonction du mode. Les réglages inchangés sont conservés. La réinstallation Root supprime toujours les préférences CYTV comme indiqué plus haut. Vérifiez l’apparence sur le TV et les options non confirmées dans Home avant de réessayer.

## Mises à jour sur un téléviseur avec root

Si Root affiche uniquement **Mises à jour logicielles → Récupération**, ouvrez cette rubrique pour consulter l’état et les options de récupération. Dans ce cas, la mise à jour depuis le téléviseur est indisponible.

Si un System Updater capable de se mettre à jour est configuré, utilisez **Mises à jour logicielles → Ouvrir le centre de mises à jour → Tout mettre à jour** pour Root ou No-root sur un téléviseur avec root. Gardez le téléviseur allumé jusqu’à la fin. Pour réparer uniquement l’outil de mise à jour, ouvrez Home puis **Mises à jour logicielles → Ouvrir le centre de mises à jour → Récupération → Réinstaller System Updater** ; Home et vos réglages sont conservés. No-root sans accès root utilise toujours l’installation depuis l’ordinateur. Pour mettre à jour No-root avec Ribbon, utilisez cette mise à jour complète ou le programme d’installation sur ordinateur. Un ancien Home Updater autonome peut indiquer que la mise à jour signée est indisponible.

- Si le programme d’installation affichait **Root (expérimental)**, ignorez les mises à jour sur le téléviseur et la configuration de System Updater. Pour changer de version, il faut réinstaller Root depuis l’ordinateur. Ne confirmez **Réinstaller Root ?** que si vous acceptez de perdre vos réglages CYTV.
- Pour une installation standard de Root, choisissez **Tout mettre à jour** uniquement si le bouton est actif et si la liste comprend **Environnement de contrôle de Home**.
- L’ancien outil autonome **Mise à jour Root** met à jour uniquement Home. Pour mettre à jour toute l’installation standard de Root, [configurez d’abord System Updater](../UPDATES.md#update-an-older-root-installation-from-a-computer) puis choisissez **Mettre à jour Root depuis cet ordinateur**.
- Utilisez la connexion Root enregistrée dans le programme d’installation actuel. Choisissez la mise à jour plutôt que la réinstallation pour conserver vos réglages. Annulez la demande de suppression en attente uniquement si vous souhaitez garder Home.

En cas de doute sur le type d’installation, de mise à jour indisponible ou de récupération en attente, arrêtez-vous. Sur l’ordinateur, choisissez **Maintenance → Vérifier l’état du téléviseur** et utilisez la connexion enregistrée.

<p align="center">
  <img src="docs/images/symbol.png" width="112" alt="ADV TTS (W01 V2)">
</p>

<h1 align="center">ADV TTS (W01 V2)</h1>

<p align="center">
  <b>Convertir du texte et des documents en voix naturelle au format MP3 – en local sous Windows 11, sur votre propre GPU</b><br>
  Qwen3-TTS 1.7B avec graphes CUDA · TXT, PDF (avec OCR), DOC, DOCX, Samsung Notes · voix allemande et anglaise · entièrement hors ligne
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence : MIT" src="https://img.shields.io/badge/Licence-MIT-blue"></a>
  <img alt="Windows 11 x64" src="https://img.shields.io/badge/Windows-11%20x64-0078D4">
  <img alt="Version 2.0.0" src="https://img.shields.io/badge/Version-2.0.0-success">
  <img alt="GPU : NVIDIA CUDA" src="https://img.shields.io/badge/GPU-NVIDIA%20CUDA-76B900">
  <img alt="Interface : 11 langues" src="https://img.shields.io/badge/Interface-11%20langues-orange">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <b>Français</b> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.zh-CN.md">中文</a> ·
  <a href="README.hi.md">हिन्दी</a>
</p>

---

ADV TTS lit à voix haute des textes et des documents entiers à l’aide d’un modèle vocal d’IA et
enregistre le résultat dans un fichier MP3. Tout fonctionne **en local** : la synthèse vocale est
calculée sur la carte graphique NVIDIA, sans service cloud ni télémétrie. Une connexion Internet n’est
nécessaire qu’une seule fois, pour télécharger l’environnement d’exécution TTS et les modèles.

L’application est conçue pour les **textes longs** : elle découpe les documents en segments pertinents,
détecte pour chaque paragraphe (et au besoin pour chaque phrase) s’il faut parler allemand ou anglais,
écrit en toutes lettres les nombres, les dates et les abréviations, puis assemble les segments en un seul
MP3 sans clics, sans silences parasites et sans écarts de volume.

![Fenêtre principale pendant une conversion (interface en français)](docs/images/fr/main-dark.png)

## Sommaire

- [Fonctions](#fonctions)
- [Captures d’écran](#captures-décran)
- [Performances](#performances)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Langue de l’interface](#langue-de-linterface)
- [Confidentialité et journal de débogage](#confidentialité-et-journal-de-débogage)
- [Technique](#technique)
- [Compiler à partir du code source](#compiler-à-partir-du-code-source)
- [Structure du projet](#structure-du-projet)
- [Licence et composants tiers](#licence-et-composants-tiers)
- [Limites connues](#limites-connues)

## Fonctions

**Entrée**
- Grand champ de texte pour la saisie directe, avec un nom de fichier au choix
- Fichiers isolés, sélection multiple, dossiers entiers (avec sous-dossiers en option), glisser-déposer
- **TXT** avec détection automatique de UTF-8 (avec/sans BOM), UTF-16 et des pages de code Windows (cp1252, cp850 …)
- **DOCX** dans l’ordre de lecture : titres, paragraphes, listes, tableaux, zones de texte
- **DOC** via LibreOffice en arrière-plan (Microsoft Word n’est pas nécessaire ; l’application peut
  déployer LibreOffice elle-même, sans droits d’administrateur)
- **PDF** avec PyMuPDF : détection des colonnes, suppression des en-têtes, pieds de page et numéros de page,
  titres reconnus d’après la taille de police ; les pages sans texte sont lues par **OCR hors ligne**
  (Tesseract, allemand + anglais)
- **Samsung Notes (SDOCX)** avec un analyseur dédié pour le texte saisi, les tableaux et les blocs de code ;
  l’écriture manuscrite est rendue localement puis reconnue par OCR ; les notes verrouillées ou
  endommagées sont refusées avec un message clair

**Texte**
- Aperçu et modification avant la conversion ; les lignes commençant par `# ` sont des titres
- Nettoyage facultatif (espaces, lignes vides, césures de PDF, retours à la ligne dans une phrase) ;
  les fichiers d’origine ne sont jamais modifiés
- Langue de la voix **Automatique / Allemand / Anglais** – détection par paragraphe et, dans les paragraphes
  mixtes, par phrase
- Normalisation propre à chaque langue : « 3.10.2026 » → « dritter Oktober zweitausendsechsundzwanzig »,
  « 14:30 Uhr », « 12,50 € », « 87,5 % », « z. B. », « km/h » … et « $42.50 » → « forty-two dollars and fifty cents »
- **Dictionnaire de prononciation** avec des règles pour l’allemand, l’anglais ou les deux, et test en direct
  (par ex. `ADV` → « A De Fau »)

**Voix et sortie**
- Quatre voix fournies (Lena et Jonas pour l’allemand, Emma et Daniel pour l’anglais), locuteurs intégrés
  du modèle CustomVoice, Piper comme alternative rapide sur CPU
- « ▶ » joue un échantillon de voix ; clonez votre propre voix à partir d’un court enregistrement de référence (5–15 s)
- Vitesse, débit de 128/192/256/320 kbit/s, qualité MP3, normalisation du volume facultative
- Dossier de sortie au choix ou à côté du fichier source ; si le fichier existe déjà : ajouter un numéro,
  écraser ou ignorer
- Découpage : un MP3 par document, par titres, toutes les X minutes ou tous les X caractères

**Textes longs et file d’attente**
- Découpage paragraphe → phrase → ponctuation → limite de mot seulement en dernier recours ; pauses
  distinctes pour les phrases, les paragraphes et les titres
- Assemblage sans couture (suppression des silences, égalisation des niveaux, fondus), fichiers
  intermédiaires sans perte, MP3 seulement à la fin
- File d’attente avec statut, langue détectée, progression en segments de texte réels (« 37 / 112 »),
  durée audio estimée et résultat ; progression globale, temps écoulé et temps restant
- Pause, reprise, annulation du fichier en cours, annulation de tout – les MP3 terminés sont conservés ;
  un fichier défectueux n’interrompt jamais tout le lot

**Fonctionnement**
- Continue à travailler en arrière-plan, réduite ou dans la zone de notification ; une fermeture accidentelle
  pendant une conversion est interceptée
- Détection du GPU avec affichage du GPU, de la VRAM, du périphérique et de la précision ; lots plus petits
  automatiquement en cas de manque de mémoire
- Thème clair, sombre ou celui de Windows ; s’adapte aux écrans étroits et en mode portrait
- **Interface en 11 langues** (allemand par défaut) ; arabe et ourdou de droite à gauche
- Gestionnaire de modèles avec téléchargement guidé, progression, emplacement, suppression et changement de modèle
- **Journal de débogage** détaillé à chaque lancement – sans contenu de documents et sans chemins personnels

## Captures d’écran

| Fenêtre principale (clair) | Saisie directe de texte (sombre) |
|---|---|
| ![Fenêtre principale, clair](docs/images/fr/main-light.png) | ![Saisie de texte](docs/images/fr/text-input.png) |

| Paramètres : langue de l’interface (liste ouverte) | Gestionnaire de modèles |
|---|---|
| ![Paramètres](docs/images/fr/settings.png) | ![Gestionnaire de modèles](docs/images/fr/models.png) |

| Dictionnaire de prononciation avec test en direct | Arabe (de droite à gauche) |
|---|---|
| ![Dictionnaire de prononciation](docs/images/fr/pronunciation.png) | ![Interface en arabe](docs/images/ar/main-light.png) |

> Les captures d’écran sont produites sous Windows 11 par `scripts/screenshots.py`, directement à partir de
> l’interface, avec des fichiers, des chemins et une progression d’exemple inventés – aucune donnée réelle.
> Les mêmes captures existent dans chaque langue de la documentation : [English](README.md) ·
> [Deutsch](README.de.md) · [Русский](README.ru.md) · [中文](README.zh-CN.md) · [हिन्दी](README.hi.md).

## Performances

Mesures réalisées sous Windows 11 avec une NVIDIA GeForce RTX 3090 (24 Go) :

| | Valeur |
|---|---|
| Vitesse Qwen3-TTS 1.7B (bf16, graphes CUDA) | environ 2,5 à 3 fois plus rapide que le temps réel (14 133 caractères → 851 s d’audio en 283 s) |
| VRAM | environ 4,3 Go (Base) ou 8,5 Go (Base + CustomVoice) |
| Chargement du modèle | 6–16 s, une fois par session |
| Exhaustivité (contrôle avec Whisper) | taux d’erreur de mots de 4,5 à 6,3 %, aucun segment manquant, 0 clic, 0 pause indésirable |

Toutes les mesures et tous les résultats de test (en allemand) : [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Installation

La page [Releases](../../releases) propose deux variantes :

- **`ADV-TTS-W01-V2-Setup.exe`** – programme d’installation sans droits d’administrateur, installe dans
  `%LOCALAPPDATA%\Programs\ADV TTS (W01 V2)` avec un raccourci dans le menu Démarrer et, en option, sur le Bureau.
- **`ADV-TTS-W01-V2-win64-portable.zip`** – à décompresser, puis lancer `ADV-TTS.exe`.

Au premier lancement, le **gestionnaire de modèles** s’ouvre. « Installer les composants recommandés »
télécharge (avec affichage du modèle, de la taille, de la progression et de la destination) :

- l’environnement d’exécution TTS (Python 3.12 + PyTorch 2.8 avec CUDA 12.8), environ 3,5 Go
- Qwen3-TTS 1.7B Base, environ 4,3 Go
- les voix Piper Thorsten (allemand) et Lessac (anglais), environ 110 Mo chacune

Tout est enregistré dans `%LOCALAPPDATA%\ADV TTS (W01)` ; ensuite, l’application fonctionne **entièrement
hors ligne**. Les modèles ne sont pas inclus dans l’EXE.

**Configuration requise :** Windows 11 (ou 10) 64 bits ; de préférence un GPU NVIDIA avec au moins 8 Go de
VRAM et un pilote ≥ 570 ; 16 Go de RAM (32 à 64 Go recommandés) ; environ 15 à 20 Go d’espace disque libre.
Sans GPU compatible CUDA, la synthèse s’exécute sur le CPU (bien plus lentement, l’application le signale) ;
Piper est prévu pour ce cas.

Les sommes de contrôle SHA-256 se trouvent dans `SHA256SUMS.txt`, joint à la release. Le programme
d’installation n’est pas signé numériquement ; Windows SmartScreen peut donc demander une confirmation au
premier lancement.

**Mise à jour depuis la V1 (« TextToMP3 ») :** le programme d’installation supprime l’ancienne version. Au
premier lancement, la V2 reprend l’ancien dossier de données `%LOCALAPPDATA%\TextToMP3` avec
l’environnement d’exécution, les modèles, les voix personnelles, les paramètres et le dictionnaire de
prononciation – rien n’est à télécharger de nouveau.

## Utilisation

1. Faites glisser des fichiers dans la fenêtre ou choisissez « Ajouter des fichiers… » / « Ajouter un dossier… »
   – ou collez du texte dans l’onglet « Saisir du texte ».
2. Si vous le souhaitez, cliquez sur « Afficher le texte » pour vérifier ou modifier le texte reconnu dans l’aperçu.
3. Choisissez la langue, le modèle TTS et les voix ; écoutez un échantillon avec « ▶ ».
4. Définissez le dossier de sortie, le débit et le découpage, puis cliquez sur **Démarrer**.

En option, dans le gestionnaire de modèles : le modèle CustomVoice (4,3 Go) pour les locuteurs intégrés et
LibreOffice pour les anciens fichiers `.doc` (décompressé sans installation).

| Problème | Solution |
|---|---|
| « L’environnement d’exécution TTS n’est pas encore installé » | Outils → Gestionnaire de modèles → « Installer les composants recommandés » |
| « Les fichiers .doc nécessitent LibreOffice » | Gestionnaire de modèles → Composants supplémentaires → « Déployer LibreOffice » |
| Très lent, « CPU » dans l’affichage du système | mettre à jour le pilote NVIDIA (≥ 570), réinstaller l’environnement d’exécution |
| « Mémoire graphique insuffisante » | fermer les autres programmes utilisant le GPU, Paramètres → GPU et technique → réduire la taille de lot |
| Texte dans le mauvais ordre (PDF) ou écriture manuscrite mal reconnue | corriger dans l’aperçu du texte, puis démarrer |
| Le processus TTS ne démarre pas | exécuter `ADV-TTS.exe --selftest-worker` ; le résultat figure dans le journal de débogage |

## Langue de l’interface

L’interface existe en **allemand** (par défaut après l’installation), **anglais**, **mandarin (chinois)**,
**hindi**, **espagnol**, **français**, **arabe (arabe standard moderne)**, **bengali**, **portugais**,
**russe** et **ourdou**.

Pour la changer : *Outils → Paramètres → Général → Langue de l’interface*. La liste est repliée par
défaut et s’ouvre d’un clic sur son titre. La nouvelle langue s’applique après un redémarrage, que
l’application propose aussitôt. L’arabe et l’ourdou s’affichent de droite à gauche ; pour le chinois,
l’hindi et le bengali, l’application choisit des polices Windows adaptées.

La **voix de synthèse** elle-même reste conçue pour l’allemand et l’anglais – la langue de l’interface ne
modifie que les menus, les boutons et les messages. Comment traduire de nouveaux textes :
[`docs/UEBERSETZUNG.md`](docs/UEBERSETZUNG.md) (en allemand).

## Confidentialité et journal de débogage

- Les documents et les textes sont traités exclusivement en local ; pas de TTS dans le cloud, pas de
  télémétrie. L’accès à Internet n’a lieu que lorsque vous téléchargez activement des composants dans le
  gestionnaire de modèles.
- À chaque lancement, un fichier `ADV-TTS_AAAA-MM-JJ_HH-MM-SS.txt` est créé dans
  `%LOCALAPPDATA%\ADV TTS (W01)\logs` : version de l’application et de Windows, CPU, GPU, CUDA, VRAM,
  modèle, noms de fichiers, étapes d’extraction, nombre de caractères et de segments, durées,
  avertissements et traces d’erreur complètes.
- **Aucun contenu de document.** Le dossier utilisateur, le nom d’utilisateur et le nom de l’ordinateur sont
  remplacés par `%USERPROFILE%`, `%USERNAME%` et `%COMPUTERNAME%`, de sorte qu’un journal peut être partagé.
- Menu *Aide → Journaux de débogage* : afficher, ouvrir, ouvrir le dossier, exporter, supprimer les anciens.

## Technique

```
ADV-TTS.exe (PySide6, PyInstaller)                Processus TTS (environnement Python 3.12 dédié)
├─ Interface, file d’attente, dialogues           ├─ Qwen3-TTS 1.7B, bf16, SDPA, graphes CUDA
├─ Import : TXT · DOCX · DOC · PDF · SDOCX + OCR  │  (faster-qwen3-tts), clonage de voix
├─ Nettoyage → langue → normalisation             └─ Piper (ONNX, CPU)
├─ Découpage → synthèse ── lignes JSON via stdin/stdout ──┘
└─ Assemblage (WAV RF64) → MP3 (FFmpeg/LAME)
```

- **Deux processus :** l’interface reste utilisable pendant la synthèse ; une erreur CUDA ou un manque de
  mémoire dans le processus TTS n’entraîne pas l’interface avec lui, le segment est simplement répété.
  PyTorch et CUDA (plusieurs Go) ne sont pas dans l’EXE, mais dans un environnement d’exécution géré à part.
- **Qwen3-TTS 1.7B** (Apache-2.0) avec les graphes CUDA de `faster-qwen3-tts` ; le modèle est chargé une
  fois par session. Contrôle de plausibilité de la durée audio avec nouvel essai ; lots plus petits en cas
  de manque de mémoire.
- **Détection de la langue** avec py3langid (limité à l’allemand/anglais) et comparaison de mots courants
  au niveau du document, du paragraphe et de la phrase ; **normalisation** avec num2words et des règles
  propres à chaque langue.
- **Audio :** suppression des silences, égalisation des niveaux (±9 dB, crête −1 dBFS), fondus, pauses
  définies, fichier intermédiaire WAV RF64 sans perte, MP3 avec libmp3lame (44,1 kHz, CBR).
- **Traductions :** `tr()` avec des textes sources allemands et un fichier JSON par langue ; des scripts
  vérifient l’exhaustivité, les paramètres substituables et les textes oubliés.

En détail (en allemand) : [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) · choix des modèles :
[`docs/MODELLE.md`](docs/MODELLE.md) · tests : [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Compiler à partir du code source

Prérequis : Windows 11, Python 3.12, [uv](https://docs.astral.sh/uv/), Inno Setup 6 en option.

```powershell
# 1. Environnement de compilation
uv venv build_env --python 3.12
uv pip install --python build_env\Scripts\python.exe -r requirements-build.txt uv

# 2. Placer les outils de la release (FFmpeg, Tesseract avec deu/eng, uv) dans un cache
#    (installer Tesseract auparavant, par ex. winget install UB-Mannheim.TesseractOCR)
build_env\Scripts\python.exe build\ci\prepare_tools.py ..\toolcache ffmpeg uv tesseract

# 3. Compiler la release (contrôle des traductions, PyInstaller, worker, voix, outils, ZIP)
powershell -ExecutionPolicy Bypass -File build\build_release.ps1 -BuildEnv build_env -ToolCache ..\toolcache -Out ..\release

# 4. Programme d’installation (facultatif)
ISCC.exe "/DSourceDir=..\release\dist\ADV TTS (W01 V2)" /DOutDir=..\release build\installer.iss
```

Résultat : `release\dist\ADV TTS (W01 V2)\ADV-TTS.exe`, `release\ADV-TTS-W01-V2-win64-portable.zip`
et `release\ADV-TTS-W01-V2-Setup.exe`.

Autres scripts : `scripts/i18n_extract.py`, `scripts/i18n_check.py`, `scripts/i18n_lint.py`,
`scripts/i18n_ui_scan.py` (traductions), `scripts/screenshots.py` (captures d’écran),
`build/ci/bench.py` (mesure du GPU et contrôle avec Whisper), `tests/` (documents et séries de tests ;
`tests/fetch_sdocx_samples.py` télécharge les exemples Samsung Notes).

## Structure du projet

```
src/main.py                    point d’entrée (ADV-TTS.exe)
src/advtts/
  i18n/                        traductions de l’interface (de comme source, 10 fichiers JSON)
  text/                        importateurs, OCR, nettoyage, détection de la langue, normalisation, découpage, dictionnaire
  tts/                         catalogue de modèles, téléchargements, gestion de l’environnement d’exécution, client du worker
  audio/                       assemblage, encodage MP3
  jobs/                        file d’attente et traitement par lots
  ui/                          interface PySide6 et dialogues
worker/ttsworker/              processus TTS (s’exécute dans l’environnement TTS), moteurs : qwen3, piper
assets/                        icône de l’application, voix fournies (enregistrements de référence)
build/                         spécification PyInstaller, script de release, installateur, aides CI
scripts/                       outils de traduction, captures d’écran
docs/                          architecture, modèles, rapport de test, traduction, images
tests/                         documents et scripts de test
third_party_bin/               sdocx-cli.exe (GPL-3.0) pour le rendu des notes Samsung manuscrites
```

## Licence et composants tiers

Le code source est publié sous [licence MIT](LICENSE). Les modèles, les voix et les programmes fournis
conservent leurs propres licences – voir [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md). PyMuPDF (dans
le paquet du programme) est sous AGPL-3.0, FFmpeg et sdocx-cli sous GPL-3.0, et la voix Piper « Lessac »
n’est utilisable qu’à des fins non commerciales ; le paquet du programme est donc destiné à un usage privé
et non commercial. Les voix fournies Lena, Jonas, Emma et Daniel ont été générées localement avec
Qwen3-TTS-VoiceDesign à partir de descriptions textuelles et ne représentent pas de personnes réelles.

## Limites connues

- La voix de synthèse est conçue pour l’allemand et l’anglais (l’interface existe en 11 langues).
- L’OCR de l’écriture manuscrite (Samsung Notes) est par nature sujet aux erreurs – vérifiez le texte dans
  l’aperçu avant la conversion.
- L’ordre de lecture de mises en page PDF très complexes peut différer de l’ordre visuel – correction
  possible dans l’aperçu.
- Les notes Samsung verrouillées et les PDF protégés par mot de passe ne peuvent pas être lus.
- Un changement de langue de l’interface ne prend effet qu’après un redémarrage.

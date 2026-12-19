# Timbales Router (v2.1 — UI 1.0)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus** à deux instances de **Sforzando** via **loopMIDI** sous Windows, en combinant les fonctions avancées de la **v2.1** (presets par morceau/phase, sauvegarde d'état, reconnexion à chaud, gammes, sécurité pitch bend, enregistrement/replay) avec l'interface visuelle sombre et épurée de la **v1.0** (deux fûts circulaires animés et jauge de pédale).

---

## Sommaire

1. [Description courte & architecture](#1-description-courte--architecture)
2. [Installation & lancement (Windows)](#2-installation--lancement-windows)
3. [Référence de l'interface (zones de l'écran)](#3-référence-de-linterface-zones-de-lécran)
4. [Guide d'utilisation détaillé](#4-guide-dutilisation-détaillé)
5. [Options en ligne de commande (CLI)](#5-options-en-ligne-de-commande-cli)
6. [Mapping matériel (Chocolate Plus & MPS-10)](#6-mapping-matériel-chocolate-plus--mps-10)
7. [Mécanismes de sécurité (Pédale & Pitch Bend)](#7-mécanismes-de-sécurité-pédale--pitch-bend)
8. [Raccourcis clavier](#8-raccourcis-clavier)
9. [Fichiers générés & persistance](#9-fichiers-générés--persistance)
10. [Reconnexion à chaud (*Hot-Plug*)](#10-reconnexion-à-chaud-hot-plug)
11. [Dépannage rapide](#11-dépannage-rapide)

---

## 1. Description courte & architecture

`timbales_router.py` agit comme un pont intelligent entre vos contrôleurs physiques et vos banques de sons Sforzando. Il gère séparément les hauteurs de la **timbale gauche** et de la **timbale droite**, applique les changements d'accordage au vol (au pied ou depuis l'écran), protège contre les sauts de *pitch bend* liés à une pédale sans ressort, et mémorise votre setlist de concert.

```text
[ Korg MPS-10 ]         (Notes 60 / 62 + Pédale CC 11) ──┐
                                                         ├──> [ timbales_router.py ] ──> [ loopMIDI: "Timbales" ]
[ M-VAVE Chocolate + ]  (Program Change PC 0 à 15)     ──┘                                 ├── Canal 1 (CH 1) -> Sforzando Gauche
                                                                                           └── Canal 2 (CH 2) -> Sforzando Droite
```

* **Timbale Gauche** : déclenchée par la note `60` du MPS-10, routée vers le **Canal MIDI 1** (`LEFT_CH = 0`).
* **Timbale Droite** : déclenchée par la note `62` du MPS-10, routée vers le **Canal MIDI 2** (`RIGHT_CH = 1`).
* **Pédale d'expression** : `CC 11` (par défaut), utilisable en mode **Demi-tons (`STEP`)** ou **Pitch fin (`BEND`)**.
* **Tessiture naturelle surveillée** : notes MIDI `38` à `57` (affichage en rouge au-delà).

---

## 2. Installation & lancement (Windows)

### Pourquoi Python 3.12 (64 bits) ?
Sur Windows, l'installation de `python-rtmidi` (1.5.8) peut tenter une compilation C++ (`meson` / Visual Studio Build Tools) sous Python 3.13+. L'utilisation de **Python 3.12 (64 bits)** permet d'installer directement les binaires précompilés (wheels).

### Étapes d'installation
1. Installer **Python 3.12 (64 bits)** depuis [python.org](https://www.python.org/downloads/windows/).
2. Installer les dépendances MIDI :
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Installer et ouvrir **loopMIDI**, puis créer un port virtuel nommé **`Timbales`**.
4. Configurer deux instances de **Sforzando** :
   * **Instance Gauche** : entrée MIDI `Timbales`, **Canal 1**.
   * **Instance Droite** : entrée MIDI `Timbales`, **Canal 2**.

### Vérifier les ports MIDI détectés
```powershell
py -3.12 timbales_router.py --list
```

### Lancement rapide (`run_timbales.bat`)
Placez ce fichier batch dans le même dossier que `timbales_router.py` pour démarrer en un double-clic :
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_router.py
if errorlevel 1 (
    echo.
    echo Le routeur s'est arrete avec une erreur.
    pause
)
```

---

## 3. Référence de l'interface (zones de l'écran)

L'interface s'organise autour de **8 zones** reliées entre elles en temps réel :

| Zone | Nom | Rôle principal | Relations MIDI / État |
| :--- | :--- | :--- | :--- |
| **`[1]`** | **Barre de Presets & Setlist** | Choix du morceau et de la phase, édition et import/export JSON. | Lit/écrit `presets.json`. Chaque changement déclenche un reset bend + verrouillage pédale. |
| **`[2]`** | **Timbales Gauche & Droite** | Deux fûts circulaires animés (nom de note, note MIDI, bend actif, badge pédale). | Reçoit les notes `60/62` du **MPS-10** et flash selon la vélocité. Envoie vers **Sforzando 1 (CH 1)** et **2 (CH 2)**. |
| **`[3]`** | **Intervalle harmonique** | Affiche l'écart exact entre la gauche et la droite (ex. `+7 demi-tons · 5te`). | Calculé dynamiquement à chaque changement de note ou de pédale `STEP`. |
| **`[4]`** | **Jauge de pédale (`CC 11`)** | Barre de progression de la position physique de la pédale, cible et état de verrouillage. | Reçoit `CC 11` du **MPS-10** ; passe par la *deadzone* et le verrou *pickup*. |
| **`[5]`** | **Accordage pas à pas & Test** | Boutons `G −/+`, `D −/+`, `Test G`, `Test D` et `Reset`. | Envoie des frappes de test (vélocité `100`) directement sur `Timbales`. |
| **`[6]`** | **Gamme & Enregistreur** | Choix de la gamme/tonique, boutons `Rec`, `Replay`, `Stop` et `F11`. | Contraint les pas `G ±`/`D ±` ; enregistre/rejoue dans `recordings/`. |
| **`[7]`** | **Contrôle pédale & Sécurité** | Cible (`Coupée`, `→ Gauche`, `→ Droite`), mode (`Demi-tons`, `Pitch fin`), `Déverr.` et `PANIC`. | Pilote les messages `pitchwheel` et `CC 123` (*All Notes Off*). |
| **`[8]`** | **Barre de statut & Hot-Plug** | En haut à droite : état `OUT / MPS / CHOC`. En bas : dernier événement système. | Mis à jour par le thread *hot-plug* toutes les `1,5 s`. |

---

## 4. Guide d'utilisation détaillé

### A. Préparer et enchaîner un morceau (`[1]`)
* **Sélectionner un morceau / une phase** : utilisez les deux listes déroulantes en haut à gauche.
* **Enchaîner en concert** : cliquez sur **`◀`** / **`▶`** (ou utilisez les flèches **`←`** / **`→`** du clavier).
* **Créer un morceau** : cliquez sur **`+Titre`**, saisissez le nom. Une `Phase 1` est créée automatiquement avec l'accordage courant.
* **Ajouter une phase** : réglez vos notes puis cliquez sur **`+Phase`** (crée `Phase 2`, `Phase 3`, etc. à la fin du morceau).
* **Mettre à jour une phase existante** : modifiez vos notes ou la cible pédale puis cliquez sur **`Sauver`**.
* **Renommer une phase** : cliquez sur **`Renom`** (ex. *Intro*, *Solo*, *Coda*).
* **Sauvegarder / partager une setlist** : **`Exp`** exporte l'ensemble des morceaux vers un fichier JSON ; **`Imp`** importe et fusionne un fichier JSON externe.

### B. Lire l'état des timbales en un coup d'œil (`[2]`, `[3]`)
* **Contour bleu cyan** : indique quelle timbale est actuellement pilotée par la pédale d'expression (`◄ PÉDALE ►` en mode demi-tons, `◄ PITCH FIN ►` en mode bend).
* **Flash lumineux** : plus la frappe sur le MPS-10 est forte, plus le cercle s'illumine vers l'ambre (`#f0b429`).
* **Alerte de tessiture** : si une note descend sous `38` (`Ré2`) ou monte au-dessus de `57` (`La3`), son texte passe en **rouge** avec la mention `(hors tessiture)`.

### C. Accorder finement et tester sans frapper (`[5]`, `[6]`)
* Utilisez **`G −` / `G +`** et **`D −` / `D +`** pour déplacer les notes.
* Cliquez sur **`Gamme`** pour cycler entre : `Chromatique`, `Majeure`, `Mineure naturelle`, `Mineure harmonique`, `Pentatonique`. Cliquez sur **`Ton`** pour choisir la fondamentale (`Do` à `Si`). Les déplacements `G ±` / `D ±` suivent alors automatiquement les degrés de la gamme choisie.
* Cliquez sur **`Test G`** ou **`Test D`** pour envoyer une note test (vélocité `100`) et vérifier immédiatement le son dans Sforzando.
* Cliquez sur **`Reset`** pour revenir à l'accordage de base (`Sib2` / `Fa3`), couper le bend et verrouiller la pédale.

### D. Utiliser la pédale en mode `STEP` ou `BEND` (`[4]`, `[7]`)
1. Choisissez la cible : **`Coupée`**, **`→ Gauche`** ou **`→ Droite`**.
2. Choisissez le comportement :
   * **`Demi-tons`** (`STEP`) : la pédale règle l'intervalle par paliers de demi-tons.
   * **`Pitch fin`** (`BEND`) : la pédale envoie du `Pitch Bend` continu pour un glissando ou une correction fine.
3. Si la jauge affiche **`VERROUILLÉE (→0)`**, ramenez la pédale complètement en butée basse (`0`) pour l'accrocher sans saut de hauteur (ou cliquez sur **`Déverr.`** pour forcer la reprise immédiate).

### E. Enregistrer et rejouer une session (`[6]`)
1. Cliquez sur **`Rec`** pour démarrer la capture (le statut affiche `[REC]`). Le routeur enregistre les frappes, mouvements de bend et changements de phase.
2. Cliquez à nouveau sur **`Rec`** pour arrêter et sauvegarder automatiquement le fichier dans `recordings/session_<timestamp>.json`.
3. Cliquez sur **`Replay`** pour sélectionner une capture et la rejouer vers Sforzando (idéal pour ajuster vos presets de volume/égalisation sans avoir à frapper les pads).
4. Cliquez sur **`Stop`** pour interrompre la lecture et remettre immédiatement les pitch bends à `0`.

---

## 5. Options en ligne de commande (CLI)

| Option | Défaut | Description |
| :--- | :--- | :--- |
| `--list` | — | Affiche les entrées et sorties MIDI détectées puis quitte. |
| `--out` | `Timbales` | Sous-chaîne du port de sortie virtuel (`loopMIDI`). |
| `--mps` | `MPS` | Sous-chaîne du port d'entrée du Korg MPS-10. |
| `--choc` | `SINCO` | Sous-chaîne du port d'entrée du Chocolate Plus (`none` pour ignorer). |
| `--no-gui` | `False` | Lance le routeur en mode console, sans interface `tkinter`. |

Exemple :
```powershell
py -3.12 timbales_router.py --out "Timbales" --mps "MPS-10" --choc "SINCO"
```

---

## 6. Mapping matériel (Chocolate Plus & MPS-10)

| Message MIDI | Source / Bouton | Action |
| :--- | :--- | :--- |
| `Note 60` | MPS-10 Pad Gauche | Frappe timbale **Gauche** (Canal 1, vélocité transmise) |
| `Note 62` | MPS-10 Pad Droite | Frappe timbale **Droite** (Canal 2, vélocité transmise) |
| `CC 11` | MPS-10 Pédale d'expr. | Réglage `STEP` (demi-tons) ou `BEND` (pitch fin) |
| `PC 0` – `PC 3` | Chocolate appui court A–D | Accordages rapides (`Fa/Do`, `Sol/Ré`, `La/Mi`, `Ré/La`) avec reset bend |
| `PC 4` | Chocolate appui long A | Bascule mode `STEP` / `TONIC` |
| `PC 5` | Chocolate appui long B | **PANIC** (coupe les notes + Pitch Bend à `0` + verrouille la pédale) |
| `PC 6` | Chocolate appui long C | Cible pédale → **Gauche** |
| `PC 7` | Chocolate appui long D | Cible pédale → **Droite** |
| `PC 8` / `PC 9` | Chocolate Banque 2 | Timbale **Droite** `−1` / `+1` (selon la gamme active) |
| `PC 10` / `PC 11` | Chocolate Banque 2 | Timbale **Gauche** `−1` / `+1` (selon la gamme active) |
| `PC 12` | Combo E (`A+B`) | Active **Pitch fin (`BEND`)** sur **Gauche** (anti-rebond `90 ms`) |
| `PC 13` | Combo F (`C+D`) | Active **Pitch fin (`BEND`)** sur **Droite** (anti-rebond `90 ms`) |
| `PC 14` | — | Bascule pédale `STEP` ↔ `BEND` |
| `PC 15` | — | Repasse immédiatement en mode `STEP` |

---

## 7. Mécanismes de sécurité (Pédale & Pitch Bend)

Une pédale d'expression physique n'ayant pas de ressort de rappel au centre, trois protections logicielles sont intégrées :

1. **Zone morte (*Deadzone*)** : toute valeur `CC 11 <= 5` est traitée comme un **`0` strict** afin d'éviter les micro-dérives de justesse au repos.
2. **Remise à zéro forcée** : au démarrage, à la reconnexion de `Timbales`, à chaque changement de phase/preset ou après un `PANIC`, le routeur envoie immédiatement `Pitch Bend = 0` sur les canaux 1 et 2 et repasse en mode `STEP`.
3. **Verrouillage *Pickup / Soft Takeover*** : après un changement de phase ou un passage en mode `BEND`, la pédale est marquée **`VERROUILLÉE (→0)`**. Ses messages sont ignorés tant qu'elle n'est pas revenue physiquement en bas de course (`0`), empêchant tout saut brutal de hauteur. Un bouton **`Déverr.`** permet de forcer le déverrouillage manuellement.

---

## 8. Raccourcis clavier

| Touche | Action |
| :--- | :--- |
| `Espace` | **PANIC** (*All Notes Off* + `Pitch Bend 0` + verrouillage pédale) |
| `←` / `→` | Phase précédente / Phase suivante |
| `F11` | Basculer en mode **plein écran** (pupitre) |

---

## 9. Fichiers générés & persistance

* **`presets.json`** : stocke l'ensemble des morceaux et leurs phases (notes gauche/droite, cible pédale). Le mode `BEND` n'est jamais figé dans un preset.
* **`state.json`** : sauvegardé automatiquement à la fermeture (`WM_DELETE_WINDOW` + `atexit`). Mémorise les dernières notes, la gamme, la cible pédale et le dernier morceau/phase.
* **`recordings/session_<timestamp>.json`** : captures horodatées des frappes, changements de phase et mouvements de pitch bend, rejouables depuis **`Replay`**.

---

## 10. Reconnexion à chaud (*Hot-Plug*)

Un thread de surveillance vérifie les ports MIDI toutes les **1,5 seconde**. Si le **MPS-10**, le **Chocolate Plus (`SINCO`)** ou le port virtuel **`Timbales` (`loopMIDI`)** est débranché puis reconnecté, le routeur rouvre automatiquement le port sans nécessiter de redémarrage. À la reconnexion de `Timbales`, un reset de sécurité (`Pitch Bend = 0`) est envoyé automatiquement.

---

## 11. Dépannage rapide

* **`pip install python-rtmidi` échoue avec `vswhere.exe` / `meson`** : vérifiez que vous utilisez bien **`py -3.12`** (64 bits) et non Python 3.13+.
* **Plusieurs versions de Python installées** : lancez `py -0p` pour les lister et `py -3.12 -m pip show mido python-rtmidi` pour vérifier que les paquets sont bien dans `Python312`.
* **Aucun son dans Sforzando** : vérifiez que `loopMIDI` est lancé, que le port s'appelle exactement `Timbales` et que les deux instances écoutent bien les canaux 1 et 2.
* **La pédale ne semble plus réagir** : vérifiez si la jauge affiche **`VERROUILLÉE (→0)`**. Ramenez la pédale complètement en arrière ou cliquez sur **`Déverr.`**.

# Timbales Router (v2.1 — UI 1.0)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus** à deux instances de **Sforzando** via **loopMIDI** sous Windows, en combinant les fonctions avancées de la **v2.1** (presets par morceau/phase, sauvegarde d'état, reconnexion à chaud, gammes, sécurité pitch bend, enregistrement/replay) avec l'interface visuelle sombre et épurée de la **v1.0** (deux fûts circulaires animés et jauge de pédale).

> Autres langues : [English](README.en.md) · [Español](README.es.md)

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

## 2. Installation & lancement (Windows)

### Pourquoi Python 3.12 (64 bits) ?
Sur Windows, l'installation de `python-rtmidi` peut tenter une compilation C++ (`meson` / Visual Studio Build Tools) sous Python 3.13+. L'utilisation de **Python 3.12 (64 bits)** permet d'installer directement les binaires précompilés (wheels).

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

## 3. Référence de l'interface (zones de l'écran)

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

## 4. Guide d'utilisation détaillé

### A. Préparer et enchaîner un morceau (`[1]`)
* **Sélectionner / enchaîner** : listes déroulantes ou boutons **`◀`** / **`▶`** (flèches **`←`** / **`→`**).
* **Éditer** : **`+Titre`**, **`+Phase`**, **`Sauver`**, **`Renom`**, **`Exp`** et **`Imp`**.

### B. Lire l'état des timbales (`[2]`, `[3]`)
* **Contour cyan** : timbale ciblée par la pédale.
* **Flash ambre** : intensité proportionnelle à la vélocité.
* **Rouge** : note hors tessiture (`< 38` ou `> 57`).

### C. Accorder, tester et utiliser les gammes (`[5]`, `[6]`)
* **`G −/+` / `D −/+`** : ajustement par pas (chromatique ou contraint par la gamme/tonique).
* **`Test G` / `Test D`** : déclenchement de test (vélocité `100`).
* **`Reset`** : retour à l'accordage par défaut (`Sib2` / `Fa3`).

### D. Pédale & sécurité bend (`[4]`, `[7]`)
* Cibles : **`Coupée`**, **`→ Gauche`**, **`→ Droite`**.
* Modes : **`Demi-tons`** (`STEP`) ou **`Pitch fin`** (`BEND`).
* Si **`VERROUILLÉE (→0)`** : ramener la pédale à `0` ou cliquer sur **`Déverr.`**.

### E. Enregistrement & replay (`[6]`)
* **`Rec`** : démarre/arrête l'enregistrement (`recordings/session_<timestamp>.json`).
* **`Replay` / `Stop`** : rejoue ou interrompt une session.

## 5. Options en ligne de commande (CLI)
* `--list` : liste les ports MIDI et quitte.
* `--out` (défaut `Timbales`), `--mps` (défaut `MPS`), `--choc` (défaut `SINCO` ou `none`).
* `--no-gui` : mode console.

## 6. Mapping matériel (Chocolate Plus & MPS-10)
* `Note 60 / 62` : frappes Gauche / Droite.
* `CC 11` : pédale d'expression.
* `PC 0–3` : presets rapides A–D ; `PC 4–7` : appuis longs ; `PC 8–11` : pas G/D ; `PC 12–13` : combos E/F (`BEND` G/D) ; `PC 14–15` : bascule / retour `STEP`.

## 7. Mécanismes de sécurité (Pédale & Pitch Bend)
1. **Deadzone** : `CC 11 <= 5` → `0`.
2. **Reset forcé** : `Pitch Bend = 0` et retour `STEP` au démarrage, à la reconnexion, au changement de phase et au `PANIC`.
3. **Pickup / Soft Takeover** : verrouillage tant que la pédale n'est pas revenue à `0`.

## 8. Raccourcis clavier
* `Espace` : **PANIC**
* `←` / `→` : Phase précédente / suivante
* `F11` : Plein écran

## 9. Fichiers générés & persistance
* `presets.json`, `state.json`, `recordings/session_<timestamp>.json`.

## 10. Reconnexion à chaud (*Hot-Plug*)
Surveillance automatique toutes les `1,5 s` pour `Timbales`, `MPS-10` et `SINCO`.

## 11. Dépannage rapide
* Vérifier `py -3.12` (64 bits), `loopMIDI` ouvert sur `Timbales`, canaux 1/2 dans Sforzando, et l'état `VERROUILLÉE (→0)`.
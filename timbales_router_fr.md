# Timbales Router (v2.4 — UI 2.0)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus** à deux instances de **Sforzando** via **loopMIDI** sous Windows ou **FluidSynth / ALSA MIDI** sous Linux. Il conserve l'interface responsive de la v2.3 (UI 2.0) tout en ajoutant les crans pédale `STEP` en temps réel, le mode `TONIQUE`, l'étouffement des peaux, la sélection/sauvegarde des ports MIDI et l'amplitude de pitch bend réglable.

> Autres langues : [English (UK)](README.en.md)

## Nouveautés de la v2.4 (UI 2.0)
* **Mode `STEP` de la pédale (crans en temps réel)** : en mode `Demi-tons`, la course de la pédale (`CC 11`, `0` à `127`) ajoute jusqu'à `+7` crans (demi-tons ou degrés de la gamme active) sur le tambour ciblé, avec affichage en direct sur le fût et dans la jauge (ex. `+3 crans`).
* **Mode `TONIQUE` (transposition d'intervalle)** : le bouton **⇄ PAS / TONIQUE** dans la carte `NOTES` (et le footswitch `PC 4` du Chocolate) bascule entre le réglage indépendant (`PAS`) et le déplacement simultané des deux fûts en conservant l'intervalle (`TONIQUE`).
* **Étouffement des peaux (muting)** : deux notes MPS-10 (`61` pour la gauche, `63` pour la droite) ainsi que les boutons **✋ Ét. G** et **✋ Ét. D** coupent immédiatement la résonance (`note_off` + `CC 123`), avec retour visuel **✋ ÉTOUFFÉ**.
* **Finitions ergonomiques & Linux** :
  * **Sélection et sauvegarde des ports** : clic gauche ou droit sur les pastilles `OUT`, `MPS` ou `CHOC` en haut pour choisir le port MIDI (ex. `FLUID Synth` sous Linux ou `Timbales` sous Windows). Les filtres sont enregistrés automatiquement dans `state.json`.
  * **Amplitude de pitch bend réglable** : le bouton **±2.0 st** dans la carte `PÉDALE` bascule entre `±2.0`, `±5.0`, `±7.0` et `±12.0` demi-tons.

## Rappels v2.3 (UI 2.0)
* Disposition responsive (`4`, `2` ou `1` colonnes), plein écran `F11` / `Échap`, aide au survol, pastilles d'état, et absence de focus clavier sur les boutons (`Espace` = **PANIC** uniquement).

## Sommaire
1. [Description courte & architecture](#1-description-courte--architecture)
2. [Installation & lancement (Windows & Linux)](#2-installation--lancement-windows--linux)
3. [Référence de l'interface (zones de l'écran)](#3-référence-de-linterface-zones-de-lécran)
4. [Affichage adaptatif & plein écran](#4-affichage-adaptatif--plein-écran)
5. [Guide d'utilisation détaillé](#5-guide-dutilisation-détaillé)
6. [Options en ligne de commande (CLI)](#6-options-en-ligne-de-commande-cli)
7. [Mapping matériel (Chocolate Plus & MPS-10)](#7-mapping-matériel-chocolate-plus--mps-10)
8. [Mécanismes de sécurité (Pédale & Pitch Bend)](#8-mécanismes-de-sécurité-pédale--pitch-bend)
9. [Raccourcis clavier](#9-raccourcis-clavier)
10. [Fichiers générés & persistance](#10-fichiers-générés--persistance)
11. [Reconnexion à chaud (*Hot-Plug*)](#11-reconnexion-à-chaud-hot-plug)
12. [Dépannage rapide](#12-dépannage-rapide)

## 1. Description courte & architecture

`timbales_routeur_2_4.py` agit comme un pont intelligent entre vos contrôleurs physiques et vos banques de sons Sforzando ou FluidSynth. Il gère séparément les hauteurs des timbales gauche et droite, applique les changements d'accordage au vol, protège contre les sauts de *pitch bend*, gère l'étouffement et mémorise la setlist ainsi que les filtres de ports MIDI.

```text
[ Korg MPS-10 ]         (Notes 60/62 frappes, 61/63 étouffement + CC 11) ──┐
                                                                          ├──> [ timbales_routeur_2_4.py ] ──> [ loopMIDI / FluidSynth ]
[ M-VAVE Chocolate + ]  (Program Change PC 0 à 15)                      ──┘                                     ├── Canal 1 (CH 1) -> Gauche
                                                                                                                └── Canal 2 (CH 2) -> Droite
```

* **Timbale Gauche** : frappe note `60` (étouffement : `61`), **Canal MIDI 1** (`LEFT_CH = 0`).
* **Timbale Droite** : frappe note `62` (étouffement : `63`), **Canal MIDI 2** (`RIGHT_CH = 1`).
* **Pédale d'expression** : `CC 11` (mode `STEP` crans 0..+7 ou `BEND` pitch fin).
* **Tessiture naturelle surveillée** : notes MIDI `38` à `57` (affichage en rouge au-delà).

## 2. Installation & lancement (Windows & Linux)

### Windows (Python 3.12 64 bits)
1. Installer **Python 3.12 (64 bits)** (`tkinter` inclus).
2. Installer les dépendances MIDI :
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Ouvrir **loopMIDI** et créer le port **`Timbales`**, puis configurer deux instances de **Sforzando** (canaux `1` et `2`).

### Linux (ALSA / FluidSynth)
1. Installer `python3-tk`, `python3-mido` et `python3-rtmidi` (ou via un `venv`).
2. Lancer **FluidSynth** (ou votre synthétiseur).
3. Cliquer (gauche ou droit) sur la pastille **`OUT`** pour sélectionner la sortie MIDI ; le choix est enregistré dans `state.json`.

### Vérifier les ports MIDI détectés
```powershell
py -3.12 timbales_routeur_2_4.py --list
```

### Lancement rapide (`run_timbales.bat`)
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_routeur_2_4.py
if errorlevel 1 (
    echo.
    echo Le routeur s'est arrete avec une erreur.
    pause
)
```

## 3. Référence de l'interface (zones de l'écran)

De haut en bas :

| Zone | Nom | Rôle principal | Relations MIDI / État |
| :--- | :--- | :--- | :--- |
| **`[1]`** | **En-tête** | Titre, pastilles cliquables (`OUT`, `MPS`, `CHOC`), état `REC / REPLAY / PRÊT`, **? Aide**, **⛶ Plein écran**. | Clic gauche/droit sur `OUT`/`MPS`/`CHOC` : menu de sélection + sauvegarde dans `state.json`. |
| **`[2]`** | **♪ Morceau & phases** | Choix du morceau et de la phase, `◀ ▶`, `Sauver`, `+ Phase`, `+ Titre`, `Renom.`, `Export`, `Import`. | Lit/écrit `presets.json` ; reset bend + verrouillage pédale au changement. |
| **`[3]`** | **Timbales Gauche & Droite** | Fûts animés (note effective, rappel `+N crans` si actif, bend, flash `✋ ÉTOUFFÉ`, badge pédale). | Reçoit `60/62` (frappes) et `61/63` (étouffement) du **MPS-10**. |
| **`[4]`** | **Intervalle harmonique** | Écart en direct entre gauche et droite (décalage `STEP` inclus). | Recalculé à chaque changement. |
| **`[5]`** | **Jauge de pédale (`CC 11`)** | Course `0` → `127`, décalage actif (`+N crans`) ou bend, verrouillage. | Ambre = verrouillée, bleu = active. |
| **`[6]`** | **♪ Notes** | `⇄ PAS / TONIQUE`, `▼/▲ G`, `▼/▲ D`, `♪ Test G/D`, `✋ Ét. G/D`, `⟲ Reset`. | `✋ Ét. G/D` envoie `note_off` + `CC 123` sur le canal concerné. |
| **`[7]`** | **♯ Gamme** | Gamme (`♯`) et tonique (`♩ Ton`). | Contraint les pas `G`/`D` et les crans `STEP`. |
| **`[8]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `■ Stop`. | Enregistre/rejoue frappes, étouffements, bends, crans `STEP` et phases. |
| **`[9]`** | **⇅ Pédale** | Cible (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `±2.0 st`, `⚿ Déverr.`, `⚠ PANIC`. | Pilote `pitchwheel`, crans `STEP` et `CC 123`. |
| **`[10]`** | **Pied de page** | Dernier événement, aide au survol (ⓘ), rappel des raccourcis. | Mis à jour en continu. |

## 4. Affichage adaptatif & plein écran

* **Taille de base** : `1100 × 760` ; minimale `640 × 720`.
* **Colonnes** : `≥ 1400 px` → 4 colonnes ; `≥ 560 px` → 2 colonnes ; `< 560 px` → 1 colonne.
* **Plein écran** : `F11` ou **⛶ Plein écran** ; `Échap` pour quitter.

## 5. Guide d'utilisation détaillé

### A. Préparer et enchaîner un morceau (`[2]`)
* **`◀`** / **`▶`** ou **`←`** / **`→`** ; **`▣ Sauver`** ou **`＋ Phase`**.

### B. Lire l'état des timbales (`[1]`, `[3]`, `[4]`)
* **Flash rouge + `✋ ÉTOUFFÉ`** : étouffement actif sur le fût.
* **Contour cyan** : fût ciblé par la pédale.
* **Flash ambre** : intensité liée à la vélocité.

### C. Accorder, étouffer et mode `TONIQUE` (`[6]`, `[7]`)
* **`⇄ PAS / TONIQUE`** : bascule réglage indépendant / intervalle conservé.
* **`✋ Ét. G` / `✋ Ét. D`** : coupe immédiatement la résonance du fût.

### D. Pédale, crans `STEP` et amplitude bend (`[5]`, `[9]`)
* En **`♯ Demi-tons`**, la pédale (déverrouillée) ajoute `0` à `+7` crans au fût ciblé avant la frappe.
* **`±2.0 st`** : cycle entre `±2.0`, `±5.0`, `±7.0` et `±12.0` demi-tons.
* **`⚠ PANIC`** : coupe tout, remet les bends à `0` et verrouille la pédale.

### E. Enregistrement & replay (`[8]`)
* Inclut `note_on`, `mute`, `bend`, `pedal_step` et `phase`.

### F. Aide intégrée
* Survol d'un bouton (ⓘ) ou bouton **`? Aide`**.

## 6. Options en ligne de commande (CLI)
* `--list` : liste les ports MIDI et quitte.
* `--out`, `--mps`, `--choc` : surcharges optionnelles (sinon issues de `state.json`).
* `--no-gui` : mode console.

## 7. Mapping matériel (Chocolate Plus & MPS-10)
* `Note 60 / 62` : frappes Gauche / Droite.
* `Note 61 / 63` : étouffer Gauche / Droite.
* `CC 11` : pédale d'expression.
* `PC 0–3` : presets A–D ; `PC 4` : bascule `PAS` / `TONIQUE` ; `PC 5` : `PANIC` ; `PC 6–7` : cible pédale G/D ; `PC 8–11` : pas ; `PC 12–13` : pitch fin G/D ; `PC 14–15` : bascule / retour `STEP`.

## 8. Mécanismes de sécurité (Pédale & Pitch Bend)
1. **Deadzone** : `CC 11 <= 5` → `0`.
2. **Reset forcé** : `Pitch Bend = 0`, `pedal_steps = 0` et retour `STEP` au démarrage, à la reconnexion, au changement de phase et au `PANIC`.
3. **Pickup / Soft Takeover** : verrouillage tant que la pédale n'est pas revenue à `0` (ou déverrouillée manuellement).

## 9. Raccourcis clavier
| Touche | Action |
| :--- | :--- |
| `Espace` | **PANIC** |
| `←` / `→` | Phase précédente / suivante |
| `F11` | Entrer / sortir du plein écran |
| `Échap` | Quitter le plein écran |

## 10. Fichiers générés & persistance
* `presets.json`, `state.json` (inclut désormais `bend_range`, `out_filter`, `mps_filter`, `choc_filter`), `recordings/session_<timestamp>.json`.

## 11. Reconnexion à chaud (*Hot-Plug*)
Surveillance toutes les `1,5 s` sur les filtres enregistrés (`out_filter`, `mps_filter`, `choc_filter`).

## 12. Dépannage rapide
* **Linux / FluidSynth** : cliquer sur `OUT` pour choisir le port ; la sélection est conservée dans `state.json`.
* **Étouffement MPS-10** : vérifier que les pads/rims secondaires envoient `61` et `63` (ou ajuster `MUTE_LEFT_NOTE` / `MUTE_RIGHT_NOTE`).
* **Amplitude bend inadaptée** : cliquer sur **`±2.0 st`** pour aligner l'amplitude sur votre synthétiseur.

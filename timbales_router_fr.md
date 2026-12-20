# Timbales Router (v2.16 — UI 2.0, Dual Output)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus (SINCO)** à **deux instances indépendantes de Sforzando** via deux câbles **loopMIDI** (`TimbalesLo` et `TimbalesHi`) sous Windows (ou deux sorties MIDI sous Linux).

> Autres langues : [English (UK)](timbales_router_en.md)

## Nouveautés (v2.14–v2.15 / UI 2.0)
* **Diapason & accord RPN (`ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`)** : choix du diapason (`440`, `442`, `443`, `415 Hz`), option d'envoi MIDI ou repère visuel seul, et accord via **RPN 1/2** (fin/grossier) pour garder toute la course du *pitch bend* (avec bascule possible vers le *pitch bend* et sauvegarde `ref_tuning_hz` par phase).
* **Gains G/D & compensation de résonance (`gain_left`, `gain_right`, `vel_resonance_comp`)** : ajustement du gain de vélocité par fût (`0.5×` à `1.5×`, pas de `0.1×`) et modulation automatique de la durée selon la vélocité (`0.65×` pp → `1.35×` ff, suspendue sur les roulements rapides `< 0.18s`).
* **Extinction fiable des notes (`note_off` explicites)** : suivi des notes réellement actives (`sounding`) pour couper proprement chaque fût (notamment en mode `∞`), complété par `CC 120` / `CC 123` en `PANIC`.
* **Métadonnées d'enregistrement & `.MID` autoporteur** : les sessions JSON embarquent `meta` (`bend_range`, `tuning_semi`, `tuning_rpn`, `ref_tuning_hz`) ; l'export `.MID` écrit la configuration RPN (plage de bend + diapason) sur chaque piste.
* **Cartes UI réorganisées** : ajout des volets **⚖ Équilibre & Diapason** et **⚡ Actions** (essais, étouffés, `Reset`, `PANIC`), plus un chip diapason dans l'en-tête.
* **Rappel v2.10+** : double sortie `TimbalesLo` / `TimbalesHi`, harmonisation & `🔒 Écart LOCK`, `∿ Gliss PAS`, `⏱ Durée` (`0.5s`..`8.0s` ou `∞ Ét.`), export `.MID` auto (`AUTO .MID`) et manuel (`⇩ .MID`).

## Sommaire
1. [Architecture & connectique](#1-architecture--connectique)
2. [Installation & lancement (Windows)](#2-installation--lancement-windows)
3. [Référence de l'interface](#3-référence-de-linterface)
4. [Options en ligne de commande (CLI)](#4-options-en-ligne-de-commande-cli)
5. [Mapping matériel (MPS-10 & Chocolate Plus)](#5-mapping-matériel-mps-10--chocolate-plus)
6. [Sécurités, raccourcis & persistance](#6-sécurités-raccourcis--persistance)

## 1. Architecture & connectique

```text
[ Korg MPS-10 ]         (Notes 60/62 frappes, 61/63 étouffement) ──┐
                                                                   ├──> [ timbales_routeur_2_16.py ]
[ M-VAVE Chocolate + ]  (PC 0 à 15 + CC 11 pédale)               ──┘       ├── TimbalesLo (CH 1) -> Sforzando #1 (Gauche)
                                                                           └── TimbalesHi (CH 2) -> Sforzando #2 (Droite)
```

* **Timbale gauche** : frappe note `60` (étouffement : `61`), **canal MIDI 1** (`LEFT_CH = 0`), sortie `TimbalesLo`.
* **Timbale droite** : frappe note `62` (étouffement : `63`), **canal MIDI 2** (`RIGHT_CH = 1`), sortie `TimbalesHi`.
* **Pédale d'expression** : `CC 11` (crans `STEP` `0..+7` dans la gamme ou `BEND` pitch fin `±2.0 / 5.0 / 7.0 / 12.0 st`).
* **Tessiture surveillée** : notes MIDI `38` à `57` (affichage en rouge hors plage).

## 2. Installation & lancement (Windows)

1. Installer **Python 3.12 (64 bits)** (`tkinter` inclus).
2. Installer les dépendances :
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Ouvrir **loopMIDI** et créer deux ports virtuels : **`TimbalesLo`** et **`TimbalesHi`**.
4. Ouvrir deux instances de **Sforzando** : affecter **`TimbalesLo`** à la première (gauche) et **`TimbalesHi`** à la seconde (droite).
5. Vérifier les ports détectés :
   ```powershell
   py -3.12 timbales_routeur_2_16.py --list
   ```

## 3. Référence de l'interface

| Zone | Nom | Rôle principal |
| :--- | :--- | :--- |
| **`[1]`** | **En-tête** | Chips cliquables **`G·LO`**, **`D·HI`**, **`MPS`**, **`CHOC`**, badge diapason `A=... Hz`, état `REC / REPLAY / PRÊT`, `? Aide`, `⛶ Plein écran`. |
| **`[2]`** | **♪ Morceau & phases** | Sélecteurs morceau/phase, `◀ ▶`, `▣ Sauver`, `＋ Phase`, `♪ Titre`, `✎ Renom.`, `⇧ Export`, `⇩ Import`. |
| **`[3]`** | **Fûts gauche & droit** | Visualisation animée (note effective, `+N crans`, `bend`, flash `✋ ÉTOUFFÉ`, badge pédale). |
| **`[4]`** | **Jauge pédale (`CC 11`)** | Position `0..127`, décalage `STEP` ou valeur `BEND`, état de verrouillage. |
| **`[5]`** | **♪ Notes** | `⇄ PAS / TONIQUE`, `▼/▲ G/D`, `∿ Gliss PAS`, `⏱ Durée`. |
| **`[6]`** | **♯ Gamme** | Gamme (`♯`), tonique (`♩ Ton`), règle d'harmonisation (`⌘`), `🔒 Écart LOCK / 🔓 Écart libre`. |
| **`[7]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `⇩ .MID`, `AUTO .MID`, `■ Stop`. |
| **`[8]`** | **⇅ Pédale** | Cible (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `±2.0 st`, `⚿ Déverr.`. |
| **`[9]`** | **⚖ Équilibre & Diapason** | `A=... Hz`, `Offset MIDI`, `Accord : RPN / Bend`, `≈ Rés. vél.`, gains `G` et `D` (`−` / `＋`). |
| **`[10]`** | **⚡ Actions** | `♪ Test G/D`, `✋ Ét. G/D`, `⟲ Reset`, `⚠ PANIC`. |

## 4. Options en ligne de commande (CLI)
* `--list` : affiche les entrées/sorties MIDI et quitte.
* `--lo` / `--hi` : filtres de sortie gauche/droite (défaut : `TimbalesLo` / `TimbalesHi`).
* `--mps` / `--choc` : filtres d'entrée matérielle.
* `--no-gui` : mode console (logs verbeux, arrêt par `Ctrl+C`).

## 5. Mapping matériel (MPS-10 & Chocolate Plus)
* `Note 60 / 62` : frappes gauche / droite.
* `Note 61 / 63` : étouffement gauche / droite (`note_off` explicites + `CC 123`).
* `CC 11` : pédale d'expression.
* `PC 0–3` : présélections ou pas selon le mode ; `PC 4–7` : appuis longs (`PAS/TONIQUE`, `Reset`, cible pédale G/D) ; `PC 8–11` : pas D/G ; `PC 12–13` : pitch fin G/D ; `PC 14` : bascule `STEP`/`BEND` ; `PC 15` : retour `STEP`.

## 6. Sécurités, raccourcis & persistance
* **Sécurités** : zone morte `CC 11 <= 5` → `0`, détection de doublon `Lo`/`Hi` sur le même port, remise à zéro des bends au démarrage/changement de phase/`PANIC` (`CC 120` + `CC 123`), verrouillage *pickup* optionnel jusqu'au retour à `0`.
* **Raccourcis** : `Espace` (**PANIC**), `←` / `→` (phases), `F11` / `Échap` (plein écran).
* **Persistance** : `presets.json`, `state.json` (inclut `ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`, `vel_resonance_comp`, `gain_left`, `gain_right`, `out_lo_filter`, `out_hi_filter`, `auto_export_mid`, `mid_bpm`, etc.), `recordings/session_<timestamp>.json` (avec `meta`) et `.mid`.

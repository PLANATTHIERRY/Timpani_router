# Timbales Router (v2.13 — UI 2.0, Dual Output)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus (SINCO)** à **deux instances indépendantes de Sforzando** via deux câbles **loopMIDI** (`TimbalesLo` et `TimbalesHi`) sous Windows (ou deux sorties MIDI sous Linux).

> Autres langues : [English (UK)](timbales_router_en.md)

## Nouveautés de la v2.10 (Dual Output)
* **Double sortie MIDI dédiée (`TimbalesLo` / `TimbalesHi`)** : une sortie virtuelle par fût (`G·LO` canal `1`, `D·HI` canal `2`) pour isoler totalement le *pitch bend* entre les deux instances standalone de Sforzando.
* **Harmonisation & maintien d'écart (`harmony_rule` / `lock_interval`)** : règles d'intervalle (`Libre`, `Unisson`, `3ce min/maj`, `4te`, `5te`, `6te`, `Octave`, `3ce/5te gamme`) et bouton **🔒 Écart LOCK / 🔓 Écart libre** pour conserver ou désarmer l'écart lors des déplacements `A/B/C/D` et des crans pédale `STEP`.
* **Glissando optionnel en mode `PAS` (`∿ Gliss PAS`)** : si une note est en train de sonner lorsqu'on change de hauteur en mode `PAS`, un *pitchwheel* progressif glisse vers la nouvelle note (dans la limite de `±bend_range`).
* **Durée de note configurable & sustain `∞` (`⏱ Durée`)** : cycle `0.5s`, `1.0s`, `2.0s`, `4.0s`, `8.0s` ou `∞ Ét.` (maintien jusqu'à l'étouffement `61`/`63`, un retrigger ou `PANIC`).
* **Export MIDI standard (`.MID`)** : export automatique asynchrone à l'arrêt de `● Rec` (`AUTO .MID`) et export manuel (`⇩ .MID`) depuis un enregistrement JSON.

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
                                                                   ├──> [ timbales_routeur_2_10_dual.py ]
[ M-VAVE Chocolate + ]  (PC 0 à 15 + CC 11 pédale)               ──┘       ├── TimbalesLo (CH 1) -> Sforzando #1 (Gauche)
                                                                           └── TimbalesHi (CH 2) -> Sforzando #2 (Droite)

# Timbales Router (v2.3 — UI 2.0)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus** à deux instances de **Sforzando** via **loopMIDI** sous Windows. Il combine les fonctions avancées de la v2.1 (presets par morceau/phase, sauvegarde d'état, reconnexion à chaud, gammes, sécurité pitch bend, enregistrement/replay) avec l'interface sombre de la v1.0, désormais **responsive** (UI 2.0) : mise à l'échelle automatique, plein écran confortable, icônes et aide contextuelle.

> Autres langues : [English (UK)](README.en.md)

## Nouveautés de la v2.3 (UI 2.0)
* **Interface responsive** : polices, boutons et tambours s'adaptent à la taille de la fenêtre ; les boutons passent à la ligne au lieu de déborder ; les blocs de commandes se réorganisent sur 4, 2 ou 1 colonnes.
* **Plein écran** : `F11` (ou bouton **⛶ Plein écran**) pour entrer, `Échap` pour sortir. Tout grossit proportionnellement, idéal sur scène.
* **Icônes** sur tous les boutons et titres de blocs.
* **Aide contextuelle** : survoler un bouton affiche son rôle en bas de la fenêtre ; bouton **? Aide** pour le récapitulatif.
* **Pastilles d'état** en haut : ports `OUT` / `MPS` / `CHOC` (vert = connecté, rouge = absent) et état `REC` / `REPLAY` / `PRÊT`.
* **Jauge de pédale plus lisible** : repères `0`, milieu et `127`, couleur ambre quand la pédale est verrouillée, bleue sinon.
* **Bouton `Rec` rouge** pendant l'enregistrement.
* **Correctif** : les boutons ne prennent plus le focus clavier, la barre `Espace` ne déclenche donc que le **PANIC**.
* Le moteur MIDI (routage, presets, sécurité pédale) est inchangé par rapport à la v2.1.

## Sommaire
1. [Description courte & architecture](#1-description-courte--architecture)
2. [Installation & lancement (Windows)](#2-installation--lancement-windows)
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

`timbales_routeur_2_3.py` agit comme un pont intelligent entre vos contrôleurs physiques et vos banques de sons Sforzando. Il gère séparément les hauteurs de la **timbale gauche** et de la **timbale droite**, applique les changements d'accordage au vol (au pied ou depuis l'écran), protège contre les sauts de *pitch bend* liés à une pédale sans ressort, et mémorise votre setlist de concert.

```text
[ Korg MPS-10 ]         (Notes 60 / 62 + Pédale CC 11) ──┐
                                                         ├──> [ timbales_routeur_2_3.py ] ──> [ loopMIDI: "Timbales" ]
[ M-VAVE Chocolate + ]  (Program Change PC 0 à 15)     ──┘                                     ├── Canal 1 (CH 1) -> Sforzando Gauche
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
1. Installer **Python 3.12 (64 bits)** depuis [python.org](https://www.python.org/downloads/windows/) (`tkinter` est inclus par défaut).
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
py -3.12 timbales_routeur_2_3.py --list
```

### Lancement rapide (`run_timbales.bat`)
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_routeur_2_3.py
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
| **`[1]`** | **En-tête** | Titre, pastilles d'état (`OUT`, `MPS`, `CHOC`, `REC / REPLAY / PRÊT`), boutons **? Aide** et **⛶ Plein écran**. | Pastilles mises à jour par le thread *hot-plug* (toutes les `1,5 s`) et par l'état d'enregistrement. |
| **`[2]`** | **♪ Morceau & phases** | Choix du morceau et de la phase, `◀ ▶`, `Sauver`, `+ Phase`, `+ Titre`, `Renom.`, `Export`, `Import`. | Lit/écrit `presets.json`. Chaque changement déclenche un reset bend + verrouillage pédale. |
| **`[3]`** | **Timbales Gauche & Droite** | Deux fûts circulaires animés (nom de note, note MIDI, bend actif, badge pédale). | Reçoit les notes `60/62` du **MPS-10** et flashe selon la vélocité. Envoie vers **Sforzando 1 (CH 1)** et **2 (CH 2)**. |
| **`[4]`** | **Intervalle harmonique** | Écart exact entre la gauche et la droite, au centre (ex. `+7 demi-tons · 5te`). | Calculé à chaque changement de note ou de pédale `STEP`. |
| **`[5]`** | **Jauge de pédale (`CC 11`)** | Position physique de la pédale (`0` → `127`, repère au milieu), cible et état de verrouillage. | Reçoit `CC 11` ; passe par la *deadzone* et le verrou *pickup*. Ambre = verrouillée, bleu = active. |
| **`[6]`** | **♪ Notes** | `▼ G`, `▲ G`, `▼ D`, `▲ D`, `♪ Test G`, `♪ Test D`, `⟲ Reset`. | Envoie des frappes de test (vélocité `100`) sur `Timbales`. |
| **`[7]`** | **♯ Gamme** | Gamme (`♯`) et tonique (`♩ Ton`), à faire défiler d'un clic. | Contraint les pas `G` / `D`. |
| **`[8]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `■ Stop`. | Enregistre / rejoue dans `recordings/`. |
| **`[9]`** | **⇅ Pédale** | Cible (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `⚿ Déverr.`, `⚠ PANIC`. | Pilote les messages `pitchwheel` et `CC 123` (*All Notes Off*). |
| **`[10]`** | **Pied de page** | Dernier événement système, aide au survol (ⓘ), rappel des raccourcis. | Mis à jour en continu. |

## 4. Affichage adaptatif & plein écran

* **Taille de base** : `1100 × 760` ; taille minimale `640 × 720`.
* **Mise à l'échelle** : les polices et le rembourrage des boutons suivent le plus petit des rapports largeur/hauteur par rapport à la taille de base (facteur de `0,85` à `1,8`). Les fûts sont redessinés à chaque redimensionnement.
* **Colonnes des blocs de commandes** (`Notes`, `Gamme`, `Enregistrement`, `Pédale`) :

| Largeur de la fenêtre | Disposition |
| :--- | :--- |
| `≥ 1400 px` | 4 colonnes |
| `≥ 560 px` | 2 colonnes |
| `< 560 px` | 1 colonne |

* **Retour à la ligne** : dans chaque bloc, les boutons passent à la ligne suivante quand la largeur manque. Les libellés (`Cible`, `Mode`, `Morceau`, `Phase`) restent collés au contrôle qui les suit.
* **Plein écran** : `F11` ou **⛶ Plein écran** pour entrer ; `F11` ou `Échap` pour sortir.
* **Police** : `Segoe UI` ; les icônes sont des symboles Unicode du plan de base (pas d'emoji couleur), compatibles avec les versions de Tcl/Tk livrées avec Python 3.12.

## 5. Guide d'utilisation détaillé

### A. Préparer et enchaîner un morceau (`[2]`)
* **Sélectionner / enchaîner** : listes déroulantes ou boutons **`◀`** / **`▶`** (flèches **`←`** / **`→`**).
* **Éditer** : **`＋ Phase`**, **`♪ Titre`**, **`▣ Sauver`**, **`✎ Renom.`**, **`⇧ Export`**, **`⇩ Import`**.
  * `Sauver` écrit les notes actuelles dans la phase en cours ; `+ Phase` crée une nouvelle phase.
  * `Import` fusionne les morceaux du fichier JSON avec la setlist existante.

### B. Lire l'état des timbales (`[1]`, `[3]`, `[4]`)
* **Pastille verte / rouge** : port MIDI connecté / absent.
* **Contour cyan** : timbale ciblée par la pédale.
* **Flash ambre** : intensité proportionnelle à la vélocité.
* **Note en rouge** : hors tessiture (`< 38` ou `> 57`).

### C. Accorder, tester et utiliser les gammes (`[6]`, `[7]`)
* **`▼ G` / `▲ G` / `▼ D` / `▲ D`** : ajustement par pas (chromatique ou contraint par la gamme/tonique).
* **`♪ Test G` / `♪ Test D`** : déclenchement de test (vélocité `100`).
* **`⟲ Reset`** : retour à l'accordage par défaut (`Sib2` / `Fa3`).
* **Gamme / Ton** : chaque clic passe à la valeur suivante.

### D. Pédale & sécurité bend (`[5]`, `[9]`)
* Cibles : **`⊘ Coupée`**, **`◀ Gauche`**, **`Droite ▶`**.
* Modes : **`♯ Demi-tons`** (`STEP`) ou **`∿ Pitch fin`** (`BEND`).
* Si la jauge est ambre et indique **`VERROUILLÉE`** : ramener la pédale à `0` ou cliquer sur **`⚿ Déverr.`**.
* **`⚠ PANIC`** : coupe toutes les notes et remet les bends à `0`.

### E. Enregistrement & replay (`[8]`)
* **`● Rec`** : démarre/arrête l'enregistrement (`recordings/session_<timestamp>.json`) ; le bouton est rouge et la pastille `● REC` clignote.
* **`▶ Replay`** : choix d'une session puis lecture ; **`■ Stop`** l'interrompt.

### F. Obtenir de l'aide dans l'application
* Survoler un bouton : son rôle s'affiche en bas (ⓘ).
* **`? Aide`** : raccourcis et rôle de chaque zone.

## 6. Options en ligne de commande (CLI)
* `--list` : liste les ports MIDI et quitte.
* `--out` (défaut `Timbales`), `--mps` (défaut `MPS`), `--choc` (défaut `SINCO` ou `none`).
* `--no-gui` : mode console.

## 7. Mapping matériel (Chocolate Plus & MPS-10)
* `Note 60 / 62` : frappes Gauche / Droite.
* `CC 11` : pédale d'expression.
* `PC 0–3` : presets rapides A–D ; `PC 4–7` : appuis longs ; `PC 8–11` : pas G/D ; `PC 12–13` : combos E/F (`BEND` G/D) ; `PC 14–15` : bascule / retour `STEP`.

## 8. Mécanismes de sécurité (Pédale & Pitch Bend)
1. **Deadzone** : `CC 11 <= 5` → `0`.
2. **Reset forcé** : `Pitch Bend = 0` et retour `STEP` au démarrage, à la reconnexion, au changement de phase et au `PANIC`.
3. **Pickup / Soft Takeover** : verrouillage tant que la pédale n'est pas revenue à `0`.

## 9. Raccourcis clavier
| Touche | Action |
| :--- | :--- |
| `Espace` | **PANIC** |
| `←` / `→` | Phase précédente / suivante |
| `F11` | Entrer / sortir du plein écran |
| `Échap` | Quitter le plein écran |

## 10. Fichiers générés & persistance
* `presets.json`, `state.json`, `recordings/session_<timestamp>.json`.

## 11. Reconnexion à chaud (*Hot-Plug*)
Surveillance automatique toutes les `1,5 s` pour `Timbales`, `MPS-10` et `SINCO`. Les pastilles `OUT` / `MPS` / `CHOC` passent au vert dès la reconnexion.

## 12. Dépannage rapide
* Vérifier `py -3.12` (64 bits), `loopMIDI` ouvert sur `Timbales`, canaux 1/2 dans Sforzando, et l'état `VERROUILLÉE`.
* Pastille rouge : le port correspondant n'est pas détecté ; lancer `--list` pour comparer les noms.
* Une icône s'affiche comme un carré : la police système n'a pas ce symbole ; le fonctionnement n'est pas affecté.
* Interface trop grande ou trop petite : redimensionner la fenêtre (ou `F11`) ; l'échelle se recalcule automatiquement.

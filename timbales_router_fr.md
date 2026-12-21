# Timbales Router (v2.23 — UI 2.0, Dual Output)

**Routeur MIDI temps réel en Python pour le jeu d'orchestre sur timbales numériques.** Il relie un **Korg MPS-10** et un pédalier **M-VAVE Chocolate Plus (SINCO)** à **deux instances indépendantes de Sforzando** via deux câbles **loopMIDI** (`TimbalesLo` et `TimbalesHi`) sous Windows (ou deux sorties MIDI vers **Qsynth / FluidSynth** sous Linux). L'interface est **bilingue (FR/EN)**, avec une **portée musicale**, un **mode scène tactile** pilotable **mains libres** au pédalier, et s'adapte aux **petits écrans (XGA 1024×768)**.

> Autres langues : [English (UK)](timbales_router_en.md)

## Nouveautés (v2.17–v2.23 / UI 2.0)
* **Portée musicale** : un bandeau sous les timbales affiche les notes jouées (gauche en ambre, droite en bleu) en clé de fa ou de sol, avec altérations et lignes supplémentaires. Une note creuse en pointillés indique la note définie par la phase courante dès que tu t'en écartes (crans de pédale, ± demi-ton) : la justesse de la phase se contrôle d'un coup d'œil. Bouton `𝄞 Portée`.
* **Mode scène (`F9`, `🎭 Scène`)** : vue plein fenêtre avec le nom de la phase en très gros, les deux notes en grand, la phase suivante en aperçu, la portée et de grands boutons tactiles (`◀ Précédente`, `Suivante ▶`, `✋ Étouffer G / D`, `⚠ PANIC`). **Glisser à gauche / à droite** pour changer de phase.
* **Mode mains libres (`🦶 Mains libres`)** : le pédalier Chocolate est dédié à la setlist et aux étouffés (phase précédente/suivante, étouffer G/D ; appuis longs : retour au début de la phase, `PANIC`, étouffer les deux, quitter). Les pads et la pédale d'expression continuent de fonctionner.
* **Mode tactile (`👆 Tactile`)** : boutons agrandis dans la fenêtre principale.
* **Interface bilingue (FR/EN)** : `🌐 English` / `🌐 Français` traduit boutons, infobulles, aide, messages d'état, noms de notes (`Do Ré Mi…` ↔ `C D E…`), intervalles et gammes. Le choix est mémorisé. Les noms de morceaux et de phases restent tels que tu les as saisis.
* **Mise en page compacte pour petits écrans (XGA)** : automatique sous 1000 px de hauteur d'écran — volets sur 3 colonnes, portée masquée par défaut, textes raccourcis sous les timbales, fenêtre adaptée à l'écran. `--compact` / `--normal` forcent la mise en page.
* **Correction grand écran** : la fenêtre par défaut ne coupe plus la barre d'état (volets sur 3 colonnes, hauteur par défaut de 960 px, hauteur minimale calculée selon le contenu et la portée).
* **Volet Notes réorganisé (v2.19)** : première rangée `∿ Gliss PAS`, `⏱ Durée`, `⇄ PAS / TONIQUE` ; seconde rangée `▼ G`, `▲ G`, `▼ D`, `▲ D`. Le saut de ligne est forcé, quelle que soit la largeur de la fenêtre.
* **Choix du son sous Windows (v2.23)** : le *Program Change* est maintenant envoyé par défaut sous Windows aussi, pour **juicysfplugin** (lecteur `.sf2` basé sur FluidSynth) dans **VSTHost** en ASIO — même comportement que Qsynth sous Linux. Avec Sforzando, lancer une fois avec `--no-send-pc` (mémorisé). Voir l'[installation](#2-installation--lancement-windows).
* **Tourne-page Bluetooth (v2.22)** : une pédale LEKATO (ou tout tourne-page qui envoie des flèches) pilote le routeur — `←` / `→` : phases, `↑` / `↓` : sons. Sous Linux, la pédale est captée même quand la fenêtre n'a pas le focus. Voir [Tourne-page Bluetooth](#tourne-page-bluetooth-v222).
* **Choix du son (v2.21)** : bouton `🎵 Son` (volet Équilibre & Diapason) — clic : son suivant, clic droit : son précédent. Le routeur envoie un *Program Change* sur les canaux G et D (programmes `0`, `1` et `47` par défaut), le renvoie à chaque ouverture de port, et le mémorise dans chaque phase. Voir [Changer de son](#changer-de-son-v221).
* **Corrections (v2.20)** :
  * **`∿ Gliss PAS` corrigé** : quand une note sonne encore et que tu changes de note avec `▼/▲`, le son glisse maintenant dans le bon sens jusqu'à la nouvelle note et y reste jusqu'au coup suivant (avant, il partait à l'opposé puis revenait à l'ancienne note). Le coup suivant, la fin de la note, un étouffé ou `PANIC` remettent le *pitch bend* à zéro. Pas de glissando si l'écart dépasse la plage de *pitch bend* (`±2.0 st` par défaut) : la nouvelle note sonne au coup suivant.
  * En mode `⇄ PAS` avec `🔒 Écart LOCK`, les deux timbales glissent ensemble.
  * Cible de pédale vérifiée avant d'être appliquée (une valeur invalide donne `⊘ Coupée`).
* **Volets Enregistrement et Équilibre (disposition)** : `■ Stop` est maintenant juste après `▶ Replay` ; dans Équilibre & Diapason, `≈ Rés. vél.` passe sur la rangée du gain `G` et le gain `D` a sa propre rangée.
* **Repris des v2.14–v2.16**
  * Diapason & accord RPN (`ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`) : `440 / 442 / 443 / 415 Hz`, envoi MIDI ou repère visuel seul, accord via **RPN 1/2** pour garder toute la course du *pitch bend* (bascule possible vers le *pitch bend* ; `ref_tuning_hz` sauvegardé par phase). La plage de *pitch bend* est aussi envoyée au synthé par **RPN 0** à chaque ouverture de port et à chaque changement de plage.
  * Gains G/D & compensation de résonance (`gain_left`, `gain_right`, `vel_resonance_comp`) : `0.5×` à `1.5×` par pas de `0.1×` ; durée des notes modulée selon la vélocité (`0.65×` pp → `1.35×` ff, suspendue sur les roulements rapides `< 0.18s`).
  * `note_off` explicites (`sounding`) pour couper proprement chaque fût, notamment en mode `∞` ; `PANIC` envoie `CC 120` + `CC 123`.
  * Pédale `STEP` qui monte **dans la gamme**, fût par fût (y compris avec `🔒 Écart LOCK`).
  * Replay qui rejoue les **notes, vélocités et durées enregistrées** (plus de double gain).
  * Métadonnées d'enregistrement & `.MID` autoporteur : les sessions JSON embarquent `meta` (`bend_range`, `tuning_semi`, `tuning_rpn`, `ref_tuning_hz`) ; l'export `.MID` écrit la plage de bend et le diapason (RPN) sur chaque piste.
  * Double sortie `TimbalesLo` / `TimbalesHi`, harmonisation & `🔒 Écart LOCK`, `∿ Gliss PAS`, `⏱ Durée` (`0.5s`..`8.0s` ou `∞ Ét.`), export `.MID` auto (`AUTO .MID`) et manuel (`⇩ .MID`).

## Sommaire
1. [Architecture & connectique](#1-architecture--connectique)
2. [Installation & lancement (Windows)](#2-installation--lancement-windows)
3. [Référence de l'interface](#3-référence-de-linterface)
4. [Mode scène, tactile & mains libres](#4-mode-scène-tactile--mains-libres)
5. [Tailles d'écran (XGA) & langue](#5-tailles-décran-xga--langue)
6. [Options en ligne de commande (CLI)](#6-options-en-ligne-de-commande-cli)
7. [Mapping matériel (MPS-10 & Chocolate Plus)](#7-mapping-matériel-mps-10--chocolate-plus)
8. [Sécurités, raccourcis & persistance](#8-sécurités-raccourcis--persistance)

## 1. Architecture & connectique

```text
[ Korg MPS-10 ]         (Notes 60/62 frappes, 61/63 étouffement) ──┐
                                                                   ├──> [ timbales_routeur_2_23.py ]
[ M-VAVE Chocolate + ]  (PC 0 à 15 + CC 11 pédale)               ──┘       ├── TimbalesLo (CH 1) -> Sforzando #1 (Gauche)
                                                                           └── TimbalesHi (CH 2) -> Sforzando #2 (Droite)
```

* **Timbale gauche** : frappe note `60` (étouffement : `61`), **canal MIDI 1** (`LEFT_CH = 0`), sortie `TimbalesLo`.
* **Timbale droite** : frappe note `62` (étouffement : `63`), **canal MIDI 2** (`RIGHT_CH = 1`), sortie `TimbalesHi`.
* **Pédale d'expression** : `CC 11` (crans `STEP` `0..+7` dans la gamme ou `BEND` pitch fin `±2.0 / 5.0 / 7.0 / 12.0 st`).
* **Tessiture surveillée** : notes MIDI `38` à `57` (affichage en rouge hors plage, sur les timbales, la portée et la vue scène).

## 2. Installation & lancement (Windows)

1. Installer **Python 3.12 (64 bits)** (`tkinter` inclus ; sous Linux : `sudo apt install python3-tk`).
2. Installer les dépendances :
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Ouvrir **loopMIDI** et créer deux ports virtuels : **`TimbalesLo`** et **`TimbalesHi`**.
4. Synthé, au choix :
   * **VSTHost + juicysfplugin (`.sf2`, ASIO, recommandé)** — un seul programme ouvre la carte son en ASIO (un pilote ASIO n'accepte en général qu'un programme à la fois) :
     1. Dans VSTHost, choisir le pilote **ASIO** de la carte (48 kHz, tampon 128–256 échantillons).
     2. Entrées MIDI : sélectionner **uniquement** `TimbalesLo` et `TimbalesHi` (Ctrl+clic). Ne **pas** ouvrir la MPS-10 ni le Chocolate : sous Windows, une entrée USB n'est lisible que par un programme à la fois, et le routeur en a besoin. Aucune sortie MIDI vers `TimbalesLo` / `TimbalesHi` (loopMIDI couperait le port pour boucle).
     3. Charger **deux fois** juicysfplugin (VST2, `.dll`) et glisser la soundfont dans chacune.
     4. Filtres MIDI de VSTHost : **une case cochée = message bloqué**. Instance G : cocher les canaux **2 à 16** ; instance D : cocher les canaux **1 et 3 à 16**. Laisser décochés Notes, Control Change, Program Change et Pitch Bend (bloquer SysEx, Aftertouch, Clock, Active Sensing). Filtre du périphérique MIDI : tout décoché.
     5. Sauvegarder la configuration de VSTHost pour la recharger au démarrage.
   * **2× Sforzando (`.sfz`)** : affecter **`TimbalesLo`** à la première (gauche) et **`TimbalesHi`** à la seconde (droite), puis lancer le routeur une fois avec `--no-send-pc`.
5. Vérifier les ports détectés :
   ```powershell
   py -3.12 timbales_routeur_2_23.py --list
   ```
6. Lancer (ajouter `--compact` si la fenêtre ne tient pas sur ton écran, voir la [section 5](#5-tailles-décran-xga--langue)) :
   ```powershell
   py -3.12 timbales_routeur_2_23.py
   ```

## 3. Référence de l'interface

Les libellés ci-dessous sont les libellés français ; ils passent en anglais quand tu changes de langue (`🌐`).

| Zone | Nom | Rôle principal |
| :--- | :--- | :--- |
| **`[1]`** | **En-tête** | Chips cliquables **`G·LO`**, **`D·HI`**, **`MPS`**, **`CHOC`**, badge diapason `A=... Hz`, état `REC / REPLAY / PRÊT / MAINS LIBRES`, `🎭 Scène`, `🌐 English`, `? Aide`, `⛶ Plein écran`. |
| **`[2]`** | **♪ Morceau & phases** | Sélecteurs morceau/phase, `◀ ▶`, `▣ Sauver`, `＋ Phase`, `♪ Titre`, `✎ Renom.`, `⇧ Export`, `⇩ Import`. |
| **`[3]`** | **Fûts gauche & droit** | Visualisation animée (note effective, `+N crans`, `bend`, flash `✋ ÉTOUFFÉ`, badge pédale). Sur petit écran, la ligne sous la note est raccourcie (`57 (+4)`). |
| **`[4]`** | **Jauge pédale (`CC 11`)** | Position `0..127`, décalage `STEP` ou valeur `BEND`, état de verrouillage. |
| **`[5]`** | **𝄞 Portée** | Notes jouées (ambre = gauche, bleu = droite, rouge = hors tessiture), note creuse en pointillés = note de la phase, nom de l'intervalle (en haut à gauche), écart de diapason (en haut à droite). Voir la [section 4](#4-mode-scène-tactile--mains-libres). |
| **`[6]`** | **♪ Notes** | Rangée 1 : `∿ Gliss PAS`, `⏱ Durée`, `⇄ PAS / TONIQUE`. Rangée 2 : `▼/▲ G/D`. |
| **`[7]`** | **♯ Gamme** | Gamme (`♯`), tonique (`♩ Ton`), règle d'harmonisation (`⌘`), `🔒 Écart LOCK / 🔓 Écart libre`. |
| **`[8]`** | **● Enregistrement** | `● Rec`, `▶ Replay`, `■ Stop`, `⇩ .MID`, `AUTO .MID`. |
| **`[9]`** | **⇅ Pédale** | Cible (`⊘ Coupée`, `◀ Gauche`, `Droite ▶`), mode (`♯ Demi-tons`, `∿ Pitch fin`), `±2.0 st`, `⚿ Déverr.`. |
| **`[10]`** | **⚖ Équilibre & Diapason** | Rangée 1 : `A=... Hz`, `Offset MIDI`, `Accord : RPN / Bend`. Rangée 2 : gain `G` (`−` / `＋`) et `≈ Rés. vél.`. Rangée 3 : gain `D` (`−` / `＋`) et `🎵 Son`. |
| **`[11]`** | **⚡ Actions** | `♪ Test G/D`, `✋ Ét. G/D`, `⟲ Reset`, `⚠ PANIC`, `🦶 Mains libres`, `𝄞 Portée`, `👆 Tactile`. |

### Changer de son (v2.21)
* **`🎵 Son 1 · P0`** affiche le numéro du son et son programme MIDI. Clic : son suivant ; clic droit : son précédent. Une note qui sonne finit sa résonance dans l'ancien son, le coup suivant prend le nouveau.
* **Envoi** : *Program Change* sur les canaux 1 et 2, précédé si besoin d'une sélection de banque (`CC 0`, `CC 32`). Il est renvoyé à chaque ouverture de port, en même temps que la plage de *pitch bend* et l'accord.
* **Phases** : `▣ Sauver` et `＋ Phase` enregistrent le son (`"sound"` dans `presets.json`). Une phase sans son (créée avant la v2.21) garde le son courant. En mode mains libres, le son change donc avec la phase.
* **Enregistrements** : les changements de son sont enregistrés et rejoués.
* **Liste des sons** : clé `sounds` dans `state.json`, à éditer routeur fermé. Chaque son accepte `program` (`0`–`127`), et en option `bank` (`CC 0`), `bank_lsb` (`CC 32`) et `name` (libellé affiché à la place de `Son N · Pxx`) :
  ```json
  "sounds": [
    {"program": 0, "name": "Timbales A"},
    {"program": 1, "name": "Timbales B"},
    {"program": 47, "name": "GM Timpani"}
  ]
  ```
* **Qsynth (Linux)** : envoi actif par défaut. Si plusieurs `.sf2` sont chargés, donne à chacun un *bank offset* dans `Setup → Soundfonts` et indique `bank` dans la liste ; vérifie que le mode *MIDI Bank Select* de Qsynth correspond (`gs` : `CC 0` seul). La fenêtre `Channels` de Qsynth montre le programme reçu par chaque canal.
* **juicysfplugin (Windows)** : comme Qsynth, il change de preset de la soundfont sur *Program Change* ; envoi actif par défaut depuis la v2.23. La sélection de banque n'est pas documentée : garder les sons dans la même banque.
* **Sforzando (Windows)** : lancer une fois avec `--no-send-pc` (mémorisé), car Sforzando ne charge pas d'autre `.sfz` par *Program Change* : il s'en sert pour changer d'articulation dans l'instrument chargé. Le bouton change alors seulement l'affichage.

### Tourne-page Bluetooth (v2.22)
Un tourne-page comme la **LEKATO** se connecte en Bluetooth comme un clavier et envoie des flèches. Pédale gauche = précédent, pédale droite = suivant, quel que soit son mode :

| Mode de la pédale | Touches | Action |
| :--- | :--- | :--- |
| Paysage | `←` / `→` | phase précédente / suivante |
| Portrait | `↑` / `↓` | son précédent / suivant |
| (autres tourne-pages) | `Page préc.` / `Page suiv.` | phase précédente / suivante |

On change le mode de la LEKATO en maintenant une pédale enfoncée quelques secondes (voir sa notice). Les mêmes touches marchent au clavier, en fenêtre principale comme en mode scène, qui affiche aussi le son courant (`3 / 4 · 🎵 Son 2 · P1`).

* **Windows** : la fenêtre du routeur doit être au premier plan. Évite de cliquer dans Sforzando pendant le jeu. Après un choix dans le sélecteur de morceau ou de phase, le routeur reprend le focus tout seul.
* **Linux** : avec `python-evdev` (`pip install evdev`), le routeur lit la pédale directement et la **réserve** : elle marche même si Qsynth est au premier plan, et ses flèches ne partent pas dans les autres fenêtres. Ton utilisateur doit être dans le groupe `input` (`sudo usermod -aG input $USER`, puis te reconnecter). La pédale est reconnue par son nom (contient `lekato` ou `turner`) ; `--list` affiche les noms et `--turner NOM` en choisit un autre. Sans `evdev`, ou sans droits, ça marche comme sous Windows.
* La barre d'état affiche `Tourne-page : <nom>` quand la pédale est captée, et `Tourne-page déconnecté` quand elle se met en veille.
* La latence Bluetooth (quelques dizaines de ms) convient pour changer de phase ou de son, pas pour jouer des notes en rythme.

## 4. Mode scène, tactile & mains libres

### Mode scène
Ouverture par `🎭 Scène` ou **`F9`** ; fermeture par `✕ Quitter la scène` ou **`Échap`**.

* **Barre du haut** : bouton `🦶 Mains libres`, nom du morceau (avec `● REC` pendant l'enregistrement), `✕ Quitter la scène`.
* **Centre** : nom de la phase (très grand), position `n / total`, notes gauche et droite en grand, nom de l'intervalle, phase suivante (`Suivante : …` ou `Fin du morceau`).
* **Portée** sous les notes, puis trois rangées de grands boutons : `◀ Précédente` / `Suivante ▶`, puis `✋ Étouffer G` / `⚠ PANIC` / `✋ Étouffer D`.
* **Glisser** : un geste surtout horizontal d'au moins 60 px et d'au moins 12 % de la largeur change de phase — **vers la gauche = suivante, vers la droite = précédente**. Il fonctionne aussi sur la zone des timbales de la fenêtre principale. Les gestes verticaux sont ignorés.
* La première et la dernière phase d'un morceau ne bouclent pas : au-delà, seul un message `Dernière phase du morceau` / `Première phase du morceau` s'affiche.

### Mode mains libres
`🦶 Mains libres` (dans **⚡ Actions** ou dans la barre du haut de la scène) dédie le pédalier Chocolate à la setlist et ouvre la vue scène. Le badge `MAINS LIBRES` s'affiche dans l'en-tête. Le mode **n'est pas mémorisé** d'un lancement à l'autre.

| Message du Chocolate | Appui | Action |
| :--- | :--- | :--- |
| `PC 0` (bouton A) | court | phase précédente |
| `PC 1` (bouton B) | court | phase suivante |
| `PC 2` (bouton C) | court | étouffer la timbale gauche |
| `PC 3` (bouton D) | court | étouffer la timbale droite |
| `PC 4` (bouton A) | long | retour au début de la phase courante |
| `PC 5` (bouton B) | long | `PANIC` |
| `PC 6` (bouton C) | long | étouffer les deux timbales |
| `PC 7` (bouton D) | long | quitter les mains libres |

`PC 8–15` sont ignorés tant que le mode est actif. Les pads (`MPS`) et la pédale d'expression (`CC 11`) fonctionnent normalement. En dehors des mains libres, le pédalier retrouve son mapping habituel ([section 7](#7-mapping-matériel-mps-10--chocolate-plus)).

### Portée
* **Clé** : clé de sol quand la plus haute des deux notes est à partir de MIDI `62` (ré 4), clé de fa sinon.
* **Notes pleines** : notes effectives (décalage de pédale inclus), étiquetées `G Sib2` / `D Fa3` (`L` / `R` en anglais). Rouge = hors `38`–`57`.
* **Note creuse en pointillés, étiquetée `phase`** : la note enregistrée dans la phase courante, affichée seulement quand la note jouée en diffère.
* **En haut à gauche** : nom de l'intervalle. **En haut à droite** : écart de diapason, par exemple `A=442 Hz · +8 ct` (ou `(repère)` quand l'écart est purement visuel) ; masqué à `440 Hz`.
* **Signe de clé** : il utilise la police *Segoe UI Symbol* ; à défaut, une étiquette texte (`Fa` / `Sol`, ou `F` / `G`) le remplace. Si le signe est mal placé sur ton poste, ajuste `CLEF_DY` près de `StaffView` dans le script.

### Mode tactile
`👆 Tactile` agrandit l'espacement de tous les boutons de la fenêtre principale (×1,5 ; ×1,25 en mise en page compacte). Sur petit écran, préfère le **mode scène**, conçu pour le tactile.

## 5. Tailles d'écran (XGA) & langue

### Mises en page
| | **Compacte** | **Normale** |
| :--- | :--- | :--- |
| **Choisie quand** | hauteur d'écran `< 1000 px` (XGA 1024×768, portables), ou `--compact` | écrans plus hauts, ou `--normal` |
| **Fenêtre par défaut** | taille de l'écran moins les marges (ex. 1016×700 en XGA), en haut à gauche | 1120×960 |
| **Hauteur minimale** | environ 625 px (environ 700 px avec la portée) | environ 780 px (environ 900 px avec la portée) |
| **Portée** | masquée par défaut (affichée par `𝄞 Portée`), bandeau plus bas | affichée par défaut |
| **Volets** | 3 colonnes dès 940 px de large, puis 2, puis 1 | idem |
| **Pied de page** | sans ligne de raccourcis | ligne de raccourcis affichée |

Le choix de la portée (`𝄞 Portée`) est mémorisé et prime sur la valeur par défaut. Si la fenêtre ne tient pas (par exemple avec une mise à l'échelle Windows de 125–150 %), lance avec `--compact`.

### Langue
`🌐 English` / `🌐 Français` reconstruit toute l'interface dans l'autre langue et mémorise le choix (`lang` dans `state.json`). Les noms de notes suivent la langue (`Sib2` ↔ `Bb2`, `Do` ↔ `C`). Les noms de morceaux, de phases et de fichiers ne sont jamais traduits.

## 6. Options en ligne de commande (CLI)
* `--list` : affiche les entrées/sorties MIDI et quitte.
* `--lo` / `--hi` : filtres de sortie gauche/droite (défaut : `TimbalesLo` / `TimbalesHi`).
* `--mps` / `--choc` : filtres d'entrée matérielle.
* `--no-gui` : mode console (logs verbeux, arrêt par `Ctrl+C`).
* `--compact` : force la mise en page compacte (petits écrans, XGA).
* `--normal` : force la mise en page normale.
* `--turner NOM` (Linux) : nom, ou partie du nom, du tourne-page Bluetooth (défaut : `lekato`, `turner`) ; `--turner none` désactive la capture directe. `--list` affiche aussi les périphériques d'entrée.
* `--send-pc` / `--no-send-pc` : force ou coupe l'envoi du *Program Change* du son choisi (par défaut : envoyé ; `--no-send-pc` pour Sforzando ; le choix est mémorisé).

## 7. Mapping matériel (MPS-10 & Chocolate Plus)
* `Note 60 / 62` : frappes gauche / droite.
* `Note 61 / 63` : étouffement gauche / droite (`note_off` explicites + `CC 123`).
* `CC 11` : pédale d'expression.
* `PC 0–3` : présélections ou pas selon le mode ; `PC 4–7` : appuis longs (`PAS/TONIQUE`, `Reset`, cible pédale G/D) ; `PC 8–11` : pas D/G ; `PC 12–13` : pitch fin G/D ; `PC 14` : bascule `STEP`/`BEND` ; `PC 15` : retour `STEP`.
* **En mode mains libres**, `PC 0–7` changent de rôle et `PC 8–15` sont ignorés : voir le tableau de la [section 4](#4-mode-scène-tactile--mains-libres).

## 8. Sécurités, raccourcis & persistance
* **Sécurités** : zone morte `CC 11 <= 5` → `0`, détection de doublon `Lo`/`Hi` sur le même port, remise à zéro des bends au démarrage/changement de phase/`PANIC` (`CC 120` + `CC 123`), verrouillage *pickup* optionnel jusqu'au retour à `0`, notes relâchées et ports fermés à la fermeture de la fenêtre.
* **Raccourcis** : `Espace` (**PANIC**), `←` / `→` et `Page préc.` / `Page suiv.` (phases), `↑` / `↓` (sons), `F9` (mode scène), `F11` (plein écran), `Échap` (quitte la scène, sinon le plein écran).
* **Persistance** : `presets.json`, `state.json` (inclut `ref_tuning_hz`, `tuning_apply_midi`, `tuning_rpn`, `vel_resonance_comp`, `gain_left`, `gain_right`, `out_lo_filter`, `out_hi_filter`, `auto_export_mid`, `mid_bpm`, et depuis la v2.17 `lang`, `touch`, `show_staff`, et depuis la v2.21 `sounds`, `sound_index`, et depuis la v2.22 `turner_filters`, et depuis la v2.23 `send_pc` — qui remplace `send_program`), `recordings/session_<timestamp>.json` (avec `meta`) et `.mid`.

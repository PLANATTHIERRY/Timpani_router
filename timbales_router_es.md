# Timbales Router (v2.1 — UI 1.0)

**Enrutador MIDI en tiempo real en Python para interpretación orquestal de timbales digitales.** Conecta un **Korg MPS-10** y una pedalera **M-VAVE Chocolate Plus** a dos instancias de **Sforzando** mediante **loopMIDI** en Windows, combinando las funciones de **v2.1** (presets por canción/fase, persistencia de estado, reconexión en caliente, escalas, seguridad de *pitch bend*, grabación/reproducción) con la interfaz oscura de **v1.0** (dos parches circulares animados y medidor de pedal).

> Otros idiomas: [Français](README.md) · [English](README.en.md)

## Índice
1. [Descripción y arquitectura](#1-descripción-y-arquitectura)
2. [Instalación y arranque (Windows)](#2-instalación-y-arranque-windows)
3. [Referencia de la interfaz (zonas de pantalla)](#3-referencia-de-la-interfaz-zonas-de-pantalla)
4. [Guía de uso detallada](#4-guía-de-uso-detallada)
5. [Opciones de línea de comandos (CLI)](#5-opciones-de-línea-de-comandos-cli)
6. [Mapeo de hardware (Chocolate Plus & MPS-10)](#6-mapeo-de-hardware-chocolate-plus--mps-10)
7. [Mecanismos de seguridad (Pedal y Pitch Bend)](#7-mecanismos-de-seguridad-pedal-y-pitch-bend)
8. [Atajos de teclado](#8-atajos-de-teclado)
9. [Archivos generados y persistencia](#9-archivos-generados-y-persistencia)
10. [Reconexión en caliente (*Hot-Plug*)](#10-reconexión-en-caliente-hot-plug)
11. [Solución de problemas](#11-solución-de-problemas)

## 1. Descripción y arquitectura

`timbales_router.py` actúa como puente entre tus controladores y Sforzando. Gestiona por separado la afinación del **timbal izquierdo** y del **timbal derecho**, evita saltos bruscos de *pitch bend* en pedales sin resorte y guarda tu *setlist*.

```text
[ Korg MPS-10 ]         (Notas 60 / 62 + Pedal CC 11) ──┐
                                                         ├──> [ timbales_router.py ] ──> [ loopMIDI: "Timbales" ]
[ M-VAVE Chocolate + ]  (Program Change PC 0–15)       ──┘                                 ├── Canal 1 (CH 1) -> Sforzando Izquierdo
                                                                                           └── Canal 2 (CH 2) -> Sforzando Derecho
```

* **Timbal Izquierdo**: nota `60` del MPS-10 → **Canal MIDI 1** (`LEFT_CH = 0`).
* **Timbal Derecho**: nota `62` del MPS-10 → **Canal MIDI 2** (`RIGHT_CH = 1`).
* **Pedal de expresión**: `CC 11` en modo **Semitonos (`STEP`)** o **Pitch fino (`BEND`)**.
* **Tesitura vigilada**: notas MIDI `38` a `57` (en rojo fuera de rango).

## 2. Instalación y arranque (Windows)

1. Instalar **Python 3.12 (64 bits)** desde [python.org](https://www.python.org/downloads/windows/).
2. Instalar dependencias:
   ```powershell
   py -3.12 -m pip install --upgrade pip
   py -3.12 -m pip install mido python-rtmidi
   ```
3. Abrir **loopMIDI** y crear el puerto **`Timbales`**.
4. Configurar dos instancias de **Sforzando** en `Timbales` (**Canal 1** y **Canal 2**).

### Lanzador (`run_timbales.bat`)
```bat
@echo off
cd /d "%~dp0"
py -3.12 timbales_router.py
if errorlevel 1 (
    echo.
    echo El enrutador se detuvo con un error.
    pause
)
```

## 3. Referencia de la interfaz (zonas de pantalla)

| Zona | Nombre | Función | Relaciones MIDI / Estado |
| :--- | :--- | :--- | :--- |
| **`[1]`** | **Presets y Setlist** | Canción/fase, edición, importar/exportar JSON. | Lee/escribe `presets.json`; reinicia bend y bloquea pedal. |
| **`[2]`** | **Timbales Izq. y Der.** | Círculos animados con nota, MIDI, bend y destino. | Recibe `60/62` del **MPS-10**; envía a **Sforzando 1/2**. |
| **`[3]`** | **Intervalo armónico** | Distancia entre ambos timbales (ej. `+7 semitonos · 5.ª`). | Calculado en tiempo real. |
| **`[4]`** | **Medidor de pedal (`CC 11`)** | Posición física, destino y bloqueo. | Aplica *deadzone* y *pickup*. |
| **`[5]`** | **Afinación por pasos y Test** | `G −/+`, `D −/+`, `Test G`, `Test D`, `Reset`. | Envía golpes de prueba (velocidad `100`). |
| **`[6]`** | **Escala y Grabadora** | Escala/tónica, `Rec`, `Replay`, `Stop`, `F11`. | Limita pasos `G/D`; guarda/reproduce en `recordings/`. |
| **`[7]`** | **Control de pedal y Seguridad** | Destino, modo (`Semitonos`/`Pitch fino`), `Déverr.`, `PANIC`. | Envía `pitchwheel` y `CC 123`. |
| **`[8]`** | **Estado y Hot-Plug** | Arriba derecha: `OUT / MPS / CHOC`. Abajo: evento. | Revisa cada `1,5 s`. |

## 4. Guía de uso detallada
* **Setlist (`[1]`)**: listas o `◀` / `▶` (`←` / `→`), más `+Titre`, `+Phase`, `Sauver`, `Renom`, `Exp`, `Imp`.
* **Timbales (`[2]`, `[3]`)**: aro cian = pedal; destello ámbar = velocidad; rojo = fuera de tesitura.
* **Escalas (`[5]`, `[6]`)**: pasos según escala/tónica, pruebas con `Test G/D`, reinicio con `Reset`.
* **Seguridad (`[4]`, `[7]`)**: si está `VERROUILLÉE (→0)`, vuelve a `0` o pulsa `Déverr.`.
* **Grabación (`[6]`)**: `Rec` guarda en `recordings/session_<timestamp>.json`; `Replay` / `Stop` reproduce.

## 5. Opciones de línea de comandos (CLI)
* `--list`, `--out` (`Timbales`), `--mps` (`MPS`), `--choc` (`SINCO` o `none`), `--no-gui`.

## 6. Mapeo de hardware (Chocolate Plus & MPS-10)
* `Nota 60 / 62`, `CC 11`, `PC 0–3` (presets), `PC 4–7` (pulsación larga), `PC 8–11` (pasos), `PC 12–13` (combos E/F), `PC 14–15` (modo `STEP`/`BEND`).

## 7. Mecanismos de seguridad (Pedal y Pitch Bend)
1. **Zona muerta**: `CC 11 <= 5` → `0`.
2. **Reinicio forzado**: `Pitch Bend = 0` y `STEP` en inicio, reconexión, cambio de fase y `PANIC`.
3. **Pickup / Soft Takeover**: bloqueado hasta volver a `0`.

## 8. Atajos de teclado
* `Espacio`: **PANIC** · `←` / `→`: Fase ant./sig. · `F11`: Pantalla completa.

## 9. Archivos generados y persistencia
* `presets.json`, `state.json`, `recordings/session_<timestamp>.json`.

## 10. Reconexión en caliente (*Hot-Plug*)
Comprobación cada `1,5 s` para `Timbales`, `MPS-10` y `SINCO`.

## 11. Solución de problemas
* Verifica `py -3.12` (64 bits), `loopMIDI` (`Timbales`), canales 1/2 en Sforzando y bloqueo del pedal.
"""
Script de calibrare interactiv pentru ChessRobot.
Navighezi pe tabla cu sagetile, ajustezi unghiurile cu tastatura,
si la final exporta CALIBRATION_TABLE gata de copiat in chess_robot.py.

Controale:
  Navigare tabla:   Sageti  (sus/jos/stanga/dreapta)
  Baza:             A / D   (+/- 1 grad)
  Umar:             W / S   (+/- 1 grad)
  Cot:              Q / E   (+/- 1 grad)
  Pas mare (x5):    tine SHIFT + tasta de mai sus
  Trimite la robot: ENTER sau SPACE
  Salveaza patrat:  M  (marcheaza ca masurate)
  Sari patrat:      N  (treci la urmatorul fara a salva)
  Reseteaza IK:     R  (revine la unghiurile calculate de IK)
  Export final:     X  (scrie calibration_table.py)
  Iesire:           ESC sau CTRL+C
"""

import json
import math
import os
import sys
import time
import termios
import tty
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, Optional, Tuple

import serial

# ---------------------------------------------------------------------------
# Import robot (ajusteaza path-ul daca e nevoie)
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent))
try:
    from chess_robot import ChessRobot, RobotConfig, ServoName
except ImportError:
    print("EROARE: nu gasesc chess_robot.py in acelasi folder.")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Config calibrare
# ---------------------------------------------------------------------------
PORT      = "COM3"       # schimba daca e altul
BAUDRATE  = 115200
STEP_FINE = 1            # grade per apasare normala
STEP_COARSE = 5          # grade per apasare cu SHIFT

OUTPUT_FILE = "calibration_table.py"

# Ordinea in care parcurgem patratele (rand cu rand, de la 8 la 1)
ALL_SQUARES = [
    f"{col}{row}"
    for row in range(8, 0, -1)
    for col in "abcdefgh"
]

# ---------------------------------------------------------------------------
# Citire tasta fara Enter (Linux/Mac)
# ---------------------------------------------------------------------------
def read_key() -> str:
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":          # secventa escape (sageti etc.)
            ch2 = sys.stdin.read(1)
            if ch2 == "[":
                ch3 = sys.stdin.read(1)
                return f"ESC[{ch3}"
        return ch
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------
COLS = "abcdefgh"

def clear():
    os.system("clear")

def render(robot: ChessRobot,
           current_sq: str,
           angles: Dict[ServoName, int],
           calibrated: Dict[str, Tuple[int, int, int]],
           ik_angles: Optional[Dict[ServoName, int]],
           status: str) -> None:
    clear()
    print("=" * 60)
    print("  CALIBRARE CHESS ROBOT  —  WASD / sageti / ENTER")
    print("=" * 60)

    # Tabla mica cu marcaje
    print()
    print("    a   b   c   d   e   f   g   h")
    for row in range(8, 0, -1):
        line = f"  {row} "
        for col in COLS:
            sq = f"{col}{row}"
            if sq == current_sq:
                line += "[X] "
            elif sq in calibrated:
                line += " *  "
            else:
                line += " .  "
        print(line)
    print()

    # Patrat curent
    b = angles[ServoName.BASE]
    s = angles[ServoName.SHOULDER]
    e = angles[ServoName.ELBOW]
    print(f"  Patrat curent : {current_sq.upper()}")
    print(f"  Baza   (A/D)  : {b:>4} grad")
    print(f"  Umar   (W/S)  : {s:>4} grad")
    print(f"  Cot    (Q/E)  : {e:>4} grad")

    if ik_angles:
        db = b - ik_angles[ServoName.BASE]
        ds = s - ik_angles[ServoName.SHOULDER]
        de = e - ik_angles[ServoName.ELBOW]
        print(f"  Delta vs IK   : B={db:+d}  S={ds:+d}  E={de:+d}")
    else:
        print("  Delta vs IK   : IK inaccesibil pentru acest patrat")

    print()
    print(f"  Calibrate: {len(calibrated)}/64")
    print(f"  Status: {status}")
    print()
    print("  ENTER/SPACE=trimite  M=salveaza  N=sari  R=reset IK")
    print("  X=export  ESC=iesire  SHIFT+tasta=pas x5")
    print("=" * 60)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def export_table(calibrated: Dict[str, Tuple[int, int, int]]) -> None:
    lines = [
        "# Generat automat de calibrate.py",
        "# Copiaza acest dictionar in chess_robot.py -> CALIBRATION_TABLE",
        "",
        "from typing import Dict, Tuple",
        "",
        "CALIBRATION_TABLE: Dict[str, Tuple[int, int, int]] = {",
    ]
    for sq in ALL_SQUARES:
        if sq in calibrated:
            b, s, e = calibrated[sq]
            lines.append(f'    "{sq}": ({b:>3}, {s:>3}, {e:>3}),')
    lines.append("}")
    lines.append("")

    with open(OUTPUT_FILE, "w") as f:
        f.write("\n".join(lines))

    print(f"\n  Salvat in {OUTPUT_FILE}  ({len(calibrated)} patrate)")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    # Conectare robot
    print(f"Conectare la {PORT}...")
    robot = ChessRobot(port=PORT, baudrate=BAUDRATE)
    if robot.serial is None:
        print("Nu s-a putut conecta. Verifica portul.")
        sys.exit(1)

    calibrated: Dict[str, Tuple[int, int, int]] = {}

    # Incarca calibrare anterioara daca exista
    if Path(OUTPUT_FILE).exists():
        try:
            ns: dict = {}
            exec(Path(OUTPUT_FILE).read_text(), ns)
            calibrated = ns.get("CALIBRATION_TABLE", {})
            print(f"Incarcat {len(calibrated)} patrate din {OUTPUT_FILE}")
            time.sleep(1)
        except Exception as ex:
            print(f"Nu am putut incarca {OUTPUT_FILE}: {ex}")

    sq_index = 0
    current_sq = ALL_SQUARES[sq_index]

    def get_ik(sq: str) -> Optional[Dict[ServoName, int]]:
        return robot.calculate_servo_angles(sq)

    def initial_angles(sq: str) -> Dict[ServoName, int]:
        if sq in calibrated:
            b, s, e = calibrated[sq]
            return {ServoName.BASE: b, ServoName.SHOULDER: s, ServoName.ELBOW: e}
        ik = get_ik(sq)
        if ik:
            return dict(ik)
        # Fallback: unghiuri sigure
        return {ServoName.BASE: 90, ServoName.SHOULDER: 30, ServoName.ELBOW: 60}

    angles = initial_angles(current_sq)
    ik_ref  = get_ik(current_sq)
    status  = "Gata"

    # Trimite pozitia initiala
    robot.send_angles_to_esp32(angles)

    while True:
        render(robot, current_sq, angles, calibrated, ik_ref, status)

        key = read_key()
        step = STEP_FINE

        # ---- Navigare tabla ----
        if key == "ESC[A":          # sageata sus  -> rand +1
            new_row = int(current_sq[1]) + 1
            new_col = current_sq[0]
            if new_row <= 8:
                sq_index = ALL_SQUARES.index(f"{new_col}{new_row}")
        elif key == "ESC[B":        # sageata jos  -> rand -1
            new_row = int(current_sq[1]) - 1
            new_col = current_sq[0]
            if new_row >= 1:
                sq_index = ALL_SQUARES.index(f"{new_col}{new_row}")
        elif key == "ESC[C":        # sageata dreapta -> coloana +1
            new_col_idx = COLS.index(current_sq[0]) + 1
            if new_col_idx < 8:
                sq_index = ALL_SQUARES.index(f"{COLS[new_col_idx]}{current_sq[1]}")
        elif key == "ESC[D":        # sageata stanga  -> coloana -1
            new_col_idx = COLS.index(current_sq[0]) - 1
            if new_col_idx >= 0:
                sq_index = ALL_SQUARES.index(f"{COLS[new_col_idx]}{current_sq[1]}")

        # Daca s-a schimbat patratul prin navigare
        new_sq = ALL_SQUARES[sq_index]
        if new_sq != current_sq:
            current_sq = new_sq
            angles  = initial_angles(current_sq)
            ik_ref  = get_ik(current_sq)
            robot.send_angles_to_esp32(angles)
            status = f"Mutat la {current_sq.upper()}"
            continue

        # ---- Ajustare unghiuri ----
        # SHIFT detectat ca litera mare
        if key in ("A", "D", "W", "S", "Q", "E"):
            step = STEP_COARSE

        k = key.lower()

        if k == "a":
            angles[ServoName.BASE] -= step
        elif k == "d":
            angles[ServoName.BASE] += step
        elif k == "w":
            angles[ServoName.SHOULDER] += step
        elif k == "s":
            angles[ServoName.SHOULDER] -= step
        elif k == "q":
            angles[ServoName.ELBOW] += step
        elif k == "e":
            angles[ServoName.ELBOW] -= step

        # ---- Actiuni ----
        elif key in ("\r", "\n", " "):      # ENTER sau SPACE -> trimite
            robot.send_angles_to_esp32(angles)
            status = f"Trimis: B={angles[ServoName.BASE]} S={angles[ServoName.SHOULDER]} E={angles[ServoName.ELBOW]}"
            continue

        elif k == "m":                       # Salveaza patrat
            b = angles[ServoName.BASE]
            s = angles[ServoName.SHOULDER]
            e = angles[ServoName.ELBOW]
            calibrated[current_sq] = (b, s, e)
            # Avanseaza automat la urmatorul necalibrat
            next_uncal = next(
                (sq for sq in ALL_SQUARES[sq_index + 1:] if sq not in calibrated),
                None,
            )
            status = f"Salvat {current_sq.upper()}: B={b} S={s} E={e}"
            if next_uncal:
                sq_index   = ALL_SQUARES.index(next_uncal)
                current_sq = next_uncal
                angles     = initial_angles(current_sq)
                ik_ref     = get_ik(current_sq)
                robot.send_angles_to_esp32(angles)
            continue

        elif k == "n":                       # Sari fara a salva
            next_sq = ALL_SQUARES[sq_index + 1] if sq_index + 1 < 64 else ALL_SQUARES[sq_index]
            sq_index   = ALL_SQUARES.index(next_sq)
            current_sq = next_sq
            angles     = initial_angles(current_sq)
            ik_ref     = get_ik(current_sq)
            robot.send_angles_to_esp32(angles)
            status = f"Sarit la {current_sq.upper()}"
            continue

        elif k == "r":                       # Reset la IK
            ik = get_ik(current_sq)
            if ik:
                angles = dict(ik)
                robot.send_angles_to_esp32(angles)
                status = "Reset la IK"
            else:
                status = "IK inaccesibil, nu s-a resetat"
            continue

        elif k == "x":                       # Export
            export_table(calibrated)
            status = f"Exportat {len(calibrated)} patrate in {OUTPUT_FILE}"
            time.sleep(1.5)
            continue

        elif key in ("\x1b", "\x03"):        # ESC sau CTRL+C
            export_table(calibrated)
            print("\nIesire. La revedere!")
            robot.close()
            sys.exit(0)

        else:
            continue  # tasta necunoscuta, nu trimite nimic

        # Trimite automat la orice ajustare de unghi
        robot.send_angles_to_esp32(angles)
        status = f"B={angles[ServoName.BASE]}  S={angles[ServoName.SHOULDER]}  E={angles[ServoName.ELBOW]}"


if __name__ == "__main__":
    main()
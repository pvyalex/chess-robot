"""
calibrate_robot.py - Calibrare interactiva + auto-fit scale/offset.

Trece prin 24 (sau 32) patrate cheie, te lasa sa ajustezi manual
fiecare servo, apoi calculeaza automat scale + offset optim
pentru base, shoulder, elbow prin least-squares.

Comenzi la fiecare patrat:
  b +3 / b -2    ajusteaza baza
  s +5 / s -3    ajusteaza umarul
  e +2 / e -1    ajusteaza cotul
  ok              confirma si treci mai departe
  skip            sari patratul
  quit            termina si calculeaza cu ce ai pana acum
"""

import math
import time
import json
import numpy as np
from chess_robot_ik_only import ChessRobot, ServoName, RobotConfig

# ── Patrate de calibrare (ordine serpentina pt miscare minima) ──

SQUARES_24 = [
    # Row 8 (aproape)
    "a8", "d8", "h8",
    # Row 7
    "h7", "f7", "c7", "a7",
    # Row 6
    "b6", "e6", "g6",
    # Row 5
    "h5", "d5", "a5",
    # Row 4
    "a4", "c4", "f4", "h4",
    # Row 3
    "h3", "d3", "a3",
    # Row 2
    "b2", "e2", "g2",
    # Row 1 (departe)
    "h1", "e1", "a1",
]

SQUARES_32 = [
    # Row 8
     "e7", "c7", "a7",
    # Row 6
    "a6", "d6", "f6", "h6",
    # Row 5
    "h5", "e5", "b5", "a5",
    # Row 4
    "a4", "c4", "f4", "h4",
    # Row 3
    "h3", "e3", "c3", "a3",
    # Row 2
    "a2", "d2", "f2", "h2",
    # Row 1
    "h1", "e1", "c1", "a1",
]


def compute_geometric_angles(cfg, eff_h, eff_v, x, y):
    """Unghiuri geometrice pure (inainte de scale/offset)."""
    base_geom = 90.0 + math.degrees(math.atan2(x, y))

    r_xy = math.sqrt(x**2 + y**2)
    r_target = r_xy - eff_h
    z_rel = (cfg.H_piece + eff_v) - cfg.H_shoulder
    distance = math.sqrt(r_target**2 + z_rel**2)

    if distance > cfg.L1 + cfg.L2 or distance < abs(cfg.L1 - cfg.L2):
        return None

    cos_elbow = (cfg.L1**2 + cfg.L2**2 - distance**2) / (2 * cfg.L1 * cfg.L2)
    cos_elbow = max(-1.0, min(1.0, cos_elbow))
    elbow_geom = math.degrees(math.acos(cos_elbow))

    alpha = math.degrees(math.atan2(z_rel, r_target))
    cos_beta = (cfg.L1**2 + distance**2 - cfg.L2**2) / (2 * cfg.L1 * distance)
    cos_beta = max(-1.0, min(1.0, cos_beta))
    beta = math.degrees(math.acos(cos_beta))
    shoulder_geom = alpha + beta

    return base_geom, shoulder_geom, elbow_geom


def main():
    # Alege numarul de puncte
    choice = input("Cate puncte? (24 / 32, default 24): ").strip()
    squares = SQUARES_32 if choice == "32" else SQUARES_24

    port = input("Port serial (default COM3): ").strip() or "COM3"
    robot = ChessRobot(port=port)
    cfg = robot.cfg
    eff_h = robot.eff_h
    eff_v = robot.eff_v

    # Date colectate: (base_geom, shoulder_geom, elbow_geom, base_servo, shoulder_servo, elbow_servo)
    data = []
    square_names = []

    print(f"\n{'='*50}")
    print(f" CALIBRARE INTERACTIVA  -  {len(squares)} puncte")
    print(f"{'='*50}")
    print(" Comenzi:  b +/-N   s +/-N   e +/-N")
    print("           ok  /  skip  /  quit")
    print(f"{'='*50}\n")

    for i, square in enumerate(squares):
        x, y = robot.chess_to_xy(square)
        geom = compute_geometric_angles(cfg, eff_h, eff_v, x, y)

        if geom is None:
            print(f"  {square.upper()}: Inaccesibil, sar.")
            continue

        base_geom, shoulder_geom, elbow_geom = geom

        # Unghiuri servo curente (cu calibrarea veche)
        angles = robot.calculate_servo_angles(square)
        if angles is None:
            continue

        base = angles[ServoName.BASE]
        shoulder = angles[ServoName.SHOULDER]
        elbow = angles[ServoName.ELBOW]

        print(f"\n[{i+1}/{len(squares)}] --- {square.upper()} ---")
        print(f"  Geom:  B={base_geom:.1f}   S={shoulder_geom:.1f}   E={elbow_geom:.1f}")
        print(f"  Servo: B={base}   S={shoulder}   E={elbow}")

        # Ridica bratul, apoi mergi la patrat
        robot.send_command("SAFE")
        time.sleep(0.5)
        robot.send_command(f"B{base},S{shoulder},E{elbow}")
        time.sleep(1.0)

        quit_flag = False
        while True:
            user_in = input(f"  [{square.upper()}] B={base} S={shoulder} E={elbow} > ").strip().lower()

            if user_in == "ok":
                data.append((base_geom, shoulder_geom, elbow_geom,
                             float(base), float(shoulder), float(elbow)))
                square_names.append(square)
                print(f"  Salvat! ({len(data)} puncte)")
                break

            elif user_in == "skip":
                print("  Sarit.")
                break

            elif user_in in ("quit", "exit"):
                quit_flag = True
                break

            else:
                parts = user_in.split()
                if len(parts) == 2 and parts[0] in ("b", "s", "e"):
                    try:
                        delta = int(parts[1])
                    except ValueError:
                        print("  Valoare gresita. Ex: b +3  sau  s -2")
                        continue
                    if parts[0] == "b":
                        base = max(0, min(180, base + delta))
                    elif parts[0] == "s":
                        shoulder = max(0, min(180, shoulder + delta))
                    elif parts[0] == "e":
                        elbow = max(0, min(180, elbow + delta))

                    robot.send_command(f"B{base},S{shoulder},E{elbow}")
                    time.sleep(0.3)
                else:
                    print("  Comenzi: b +/-N  s +/-N  e +/-N  ok  skip  quit")

        if quit_flag:
            break

    # Pozitie safe la final
    robot.send_command("SAFE")

    # ── Auto-calibrare ──
    if len(data) < 3:
        print(f"\nPrea putine puncte ({len(data)}). Minim 3 necesare.")
        robot.close()
        return

    arr = np.array(data)
    bg = arr[:, 0]   # base geometric
    sg = arr[:, 1]   # shoulder geometric
    eg = arr[:, 2]   # elbow geometric
    ba = arr[:, 3]   # base actual servo
    sa = arr[:, 4]   # shoulder actual servo
    ea = arr[:, 5]   # elbow actual servo

    # Fit liniar:  servo_angle = scale * geom_angle + offset
    b_scale, b_offset = np.polyfit(bg, ba, 1)
    s_scale, s_offset = np.polyfit(sg, sa, 1)
    e_scale, e_offset = np.polyfit(eg, ea, 1)

    # Erori
    b_pred = b_scale * bg + b_offset
    s_pred = s_scale * sg + s_offset
    e_pred = e_scale * eg + e_offset

    b_err = np.abs(b_pred - ba)
    s_err = np.abs(s_pred - sa)
    e_err = np.abs(e_pred - ea)

    print(f"\n{'='*50}")
    print(f" REZULTATE CALIBRARE  ({len(data)} puncte)")
    print(f"{'='*50}")

    print(f"\n  base_scale      = {b_scale:.4f}")
    print(f"  base_offset     = {b_offset:.4f}")
    print(f"  shoulder_scale  = {s_scale:.4f}")
    print(f"  shoulder_offset = {s_offset:.4f}")
    print(f"  elbow_scale     = {e_scale:.4f}")
    print(f"  elbow_offset    = {e_offset:.4f}")

    print(f"\n  Erori medii (grade):")
    print(f"    Base:     medie={np.mean(b_err):.1f}   max={np.max(b_err):.1f}")
    print(f"    Shoulder: medie={np.mean(s_err):.1f}   max={np.max(s_err):.1f}")
    print(f"    Elbow:    medie={np.mean(e_err):.1f}   max={np.max(e_err):.1f}")

    # Erori per patrat
    print(f"\n  Per patrat:")
    for j, sq in enumerate(square_names):
        tot = b_err[j] + s_err[j] + e_err[j]
        flag = "  <<<" if tot > 6 else ""
        print(f"    {sq.upper()}:  B={b_err[j]:.1f}  S={s_err[j]:.1f}  E={e_err[j]:.1f}  "
              f"(total={tot:.1f}){flag}")

    # Gata de copiat
    print(f"\n{'='*50}")
    print(" COPIAZA IN RobotConfig (chess_robot.py):")
    print(f"{'='*50}")
    print(f"    base_scale: float = {b_scale:.4f}")
    print(f"    base_offset: float = {b_offset:.4f}")
    print(f"    shoulder_scale: float = {s_scale:.4f}")
    print(f"    shoulder_offset: float = {s_offset:.4f}")
    print(f"    elbow_scale: float = {e_scale:.4f}")
    print(f"    elbow_offset: float = {e_offset:.4f}")
    print()
    print(" NOTA: In solve_ik(), base trebuie sa foloseasca:")
    print("    base_angle = cfg.base_scale * base_geom + cfg.base_offset")
    print(" (nu doar base_geom + base_offset ca acum)")

    # Salveaza datele brute
    raw = {
        "squares": square_names,
        "geometric_angles": [[float(v) for v in row[:3]] for row in data],
        "servo_angles": [[float(v) for v in row[3:]] for row in data],
        "fit": {
            "base_scale": float(b_scale),
            "base_offset": float(b_offset),
            "shoulder_scale": float(s_scale),
            "shoulder_offset": float(s_offset),
            "elbow_scale": float(e_scale),
            "elbow_offset": float(e_offset),
        },
        "errors": {
            "base_mean": float(np.mean(b_err)),
            "shoulder_mean": float(np.mean(s_err)),
            "elbow_mean": float(np.mean(e_err)),
        },
    }
    with open("calibration_data.json", "w") as f:
        json.dump(raw, f, indent=2)
    print("\nDate brute salvate in calibration_data.json")

    robot.close()


if __name__ == "__main__":
    main()

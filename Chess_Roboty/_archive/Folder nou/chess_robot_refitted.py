"""
chess_robot_refitted.py — copy of chess_robot.py with recalculated calibration.

Changes from the working version:
  - base_offset: 14.1 -> 15.34  (least-squares fit, base_right_offset absorbed)
  - base_right_offset: removed (was 0, dead code)
  - _CALIB: all entries recomputed against the new base_offset
  - solve_ik: removed the col >= 3 branch (no base_right_offset)
"""
import math
import time
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, Tuple

import serial


class ServoName(Enum):
    BASE = "base"
    SHOULDER = "shoulder"
    ELBOW = "elbow"


@dataclass
class RobotConfig:
    L1: float = 240.0
    L2: float = 126.78   # optimized from 24-point physical calibration
    L3: float = 130.0
    L3_angle: float = 68.51  # effective wrist angle (deg) fitted from reference data
    H_shoulder: float = 90.0
    H_piece: float = 50.0
    square_size: float = 35.0
    distance_to_row8: float = 140.0

    base_offset: float = 15.34     # fitted from 24-point physical calibration
    shoulder_scale: float = 0.7183
    shoulder_offset: float = 3.9286
    elbow_scale: float = -0.8150
    elbow_offset: float = 146.9311

class ChessRobot:
    # Calibration corrections: {(col, row): (delta_base, delta_shoulder, delta_elbow)}
    # col 0=a..7=h, row 1..8
    # delta = physically_measured_correct_angle - ik_computed_angle at each verified square
    _CALIB: Dict[Tuple[int, int], Tuple[int, int, int]] = {
        # (col, row): (delta_base, delta_shoulder, delta_elbow)
        # delta = ref_angle - ik_predicted with refitted params
        # base_offset=15.34, shoulder(0.7183, 3.9286), elbow(-0.8150, 146.9311)
        (0, 8): (-4, -2, -1),  # A8
        (3, 8): (-3, -5, -4),  # D8
        (4, 8): (+1, -5, -4),  # E8
        (7, 8): (+5, +3, +4),  # H8
        (3, 7): ( 0,  0,  0),  # D7
        (4, 7): (+1,  0,  0),  # E7
        (6, 7): (+3, +1, +2),  # G7
        (0, 6): (-1, +2, +3),  # A6
        (3, 6): (-1, +5, +2),  # D6
        (0, 5): (-4, -3, -1),  # A5
        (2, 5): (-3, -2, +1),  # C5
        (5, 5): (+1, -2, +1),  # F5
        (0, 4): (-2, +3, -1),  # A4
        (3, 4): (-2, -1, -4),  # D4
        (6, 4): (+2,  0, +2),  # G4
        (2, 3): (-1, +5, +2),  # C3
        (4, 3): (+1, +3,  0),  # E3
        (7, 3): (+3,  0,  0),  # H3
        (1, 2): (-1, +1, -4),  # B2
        (3, 2): ( 0, +3, -1),  # D2
        (5, 2): (+1, +2, -2),  # F2
        (0, 1): ( 0, -1, +1),  # A1
        (1, 1): ( 0, -3, +1),  # B1
        (4, 1): (+2, -3,  0),  # E1
        (6, 1): (+2, -1,  0),  # G1
        (7, 1): (+3, -1,  0),  # H1
        (6, 2): (+2, -1,  0),  # G2
        (7, 2): (+2,  0,  0),  # H2
    }

    def __init__(self, port: str = "COM3", baudrate: int = 115200):
        self.cfg = RobotConfig()

        angle_rad = math.radians(self.cfg.L3_angle)
        self.eff_h = self.cfg.L3 * math.cos(angle_rad)
        self.eff_v = self.cfg.L3 * math.sin(angle_rad)

        try:
            self.serial = serial.Serial(port, baudrate, timeout=5)
            print(f"Astept ESP32 boot pe {port}...")
            time.sleep(3)
            self.serial.reset_input_buffer()
            print("Robot conectat!")
        except Exception as e:
            print(f"Eroare conexiune: {e}")
            self.serial = None

    @staticmethod
    def _normalize_square(pos: str) -> str:
        pos = pos.strip().lower()
        if len(pos) != 2 or pos[0] not in "abcdefgh" or pos[1] not in "12345678":
            raise ValueError(f"Invalid square: {pos!r} (expected like 'e2')")
        return pos

    def chess_to_xy(self, pos: str) -> Tuple[float, float]:
        pos = self._normalize_square(pos)
        col = ord(pos[0]) - ord("a")
        row = int(pos[1])
        x = (col - 3.5) * self.cfg.square_size
        y = self.cfg.distance_to_row8 + (8 - row) * self.cfg.square_size
        return x, y

    def get_column(self, pos: str) -> int:
        pos = self._normalize_square(pos)
        return ord(pos[0]) - ord("a")

    def solve_ik(self, x: float, y: float, pos: str = "") -> Optional[Dict[ServoName, int]]:
        cfg = self.cfg

        base_geom = 90.0 + math.degrees(math.atan2(x, y))
        base_angle = base_geom + cfg.base_offset

        r_xy = math.sqrt(x**2 + y**2)
        r_target = r_xy - self.eff_h
        z_rel = (cfg.H_piece + self.eff_v) - cfg.H_shoulder
        distance = math.sqrt(r_target**2 + z_rel**2)

        if distance > cfg.L1 + cfg.L2 or distance < abs(cfg.L1 - cfg.L2):
            return None

        cos_elbow = (cfg.L1**2 + cfg.L2**2 - distance**2) / (2 * cfg.L1 * cfg.L2)
        cos_elbow = max(-1.0, min(1.0, cos_elbow))
        elbow_geom = math.degrees(math.acos(cos_elbow))
        elbow_angle = cfg.elbow_scale * elbow_geom + cfg.elbow_offset

        alpha = math.degrees(math.atan2(z_rel, r_target))
        cos_beta = (cfg.L1**2 + distance**2 - cfg.L2**2) / (2 * cfg.L1 * distance)
        cos_beta = max(-1.0, min(1.0, cos_beta))
        beta = math.degrees(math.acos(cos_beta))
        shoulder_geom = alpha + beta
        shoulder_angle = cfg.shoulder_scale * shoulder_geom + cfg.shoulder_offset

        return {
            ServoName.BASE: int(round(base_angle)),
            ServoName.SHOULDER: int(round(shoulder_angle)),
            ServoName.ELBOW: int(round(elbow_angle)),
        }

    def send_command(self, cmd: str) -> str:
        if self.serial is None:
            return "Nu sunt conectat!"

        self.serial.reset_input_buffer()
        self.serial.write(f"{cmd}\n".encode())

        time.sleep(0.1)
        response = ""
        timeout = time.time() + 10
        while time.time() < timeout:
            if self.serial.in_waiting:
                response = self.serial.readline().decode(errors="ignore").strip()
                break
            time.sleep(0.1)
        return response

    def _get_correction(self, col: int, row: int) -> Tuple[int, int, int]:
        """Inverse-distance-weighted interpolation of calibration corrections.

        Returns (delta_base, delta_shoulder, delta_elbow) to add to raw IK angles.
        Uses power-2 IDW so closer reference points dominate.
        """
        if (col, row) in self._CALIB:
            return self._CALIB[(col, row)]
        total_w, db, ds, de = 0.0, 0.0, 0.0, 0.0
        for (rc, rr), (d_b, d_s, d_e) in self._CALIB.items():
            dist2 = (col - rc) ** 2 + (row - rr) ** 2
            w = 1.0 / dist2
            total_w += w
            db += w * d_b
            ds += w * d_s
            de += w * d_e
        return int(round(db / total_w)), int(round(ds / total_w)), int(round(de / total_w))

    def calculate_servo_angles(self, pos: str) -> Optional[Dict[ServoName, int]]:
        pos = self._normalize_square(pos)
        x, y = self.chess_to_xy(pos)
        angles = self.solve_ik(x, y, pos)

        if angles is None:
            print(f"{pos.upper()} - Inaccesibil!")
            return None

        col = self.get_column(pos)
        row = int(pos[1])
        db, ds, de = self._get_correction(col, row)
        angles[ServoName.BASE]     += db
        angles[ServoName.SHOULDER] += ds
        angles[ServoName.ELBOW]    += de

        return angles

    def send_angles_to_esp32(self, angles: Dict[ServoName, int]) -> bool:
        if self.serial is None:
            print("Nu sunt conectat!")
            return False

        base = angles[ServoName.BASE]
        shoulder = angles[ServoName.SHOULDER]
        elbow = angles[ServoName.ELBOW]

        cmd = f"B{base},S{shoulder},E{elbow}"
        response = self.send_command(cmd)
        print(f"   Robot: {response}")
        return True

    def _move_to_square(self, pos: str) -> bool:
        pos = self._normalize_square(pos)
        angles = self.calculate_servo_angles(pos)
        if angles is None:
            return False

        col = self.get_column(pos)
        side = "(stanga)" if col < 3 else "(dreapta)" if col > 3 else "(centru)"
        print(
            f"{pos.upper()} {side}:  Baza={angles[ServoName.BASE]} "
            f"Umar={angles[ServoName.SHOULDER]} Cot={angles[ServoName.ELBOW]}"
        )
        return self.send_angles_to_esp32(angles)

    def move_piece_between_squares(self, from_pos: str, to_pos: str) -> bool:
        from_pos = self._normalize_square(from_pos)
        to_pos = self._normalize_square(to_pos)

        print(f"\n{'='*40}")
        print(f"MUTARE:  {from_pos.upper()} -> {to_pos.upper()}")
        print(f"{'='*40}")

        print("\n[1] Merg la piesa...")
        if not self._move_to_square(from_pos):
            return False
        time.sleep(0.2)

        print("\n[2] Prind piesa...")
        response = self.send_command("GRIP")
        print(f"   Robot: {response}")
        time.sleep(0.2)

        print("\n[3] Ridic...")
        response = self.send_command("MIDDLE")
        print(f"   Robot:  {response}")
        time.sleep(0.1)

        print("\n[4] Merg la destinatie...")
        if not self._move_to_square(to_pos):
            return False
        time.sleep(0.2)

        print("\n[5] Las piesa...")
        response = self.send_command("LASA")
        print(f"   Robot:  {response}")
        time.sleep(0.2)

        print("\n[6] Revenire base...")
        response = self.send_command("BASE")
        print(f"   Robot:  {response}")

        print(f"\nMUTARE COMPLETA: {from_pos.upper()} -> {to_pos.upper()}")
        return True

    def take_piece_and_move(self, from_pos: str, capture_pos: str) -> bool:
        """
        Captura o piesa de pe capture_pos (o duce in afara tablei),
        apoi muta piesa de pe from_pos pe capture_pos.
        """
        from_pos = self._normalize_square(from_pos)
        capture_pos = self._normalize_square(capture_pos)

        print(f"\n{'='*40}")
        print(f"CAPTURA: {from_pos.upper()} x {capture_pos.upper()}")
        print(f"{'='*40}")

        # 1. Merg la piesa capturata
        print("\n[1] Merg la piesa capturata...")
        if not self._move_to_square(capture_pos):
            return False
        time.sleep(0.2)

        # 2. Prind piesa capturata
        print("\n[2] Prind piesa capturata...")
        response = self.send_command("GRIP")
        print(f"   Robot: {response}")
        time.sleep(0.2)

        # 3. Ridic piesa
        print("\n[3] Ridic...")
        response = self.send_command("MIDDLE")
        print(f"   Robot: {response}")
        time.sleep(0.1)

        # 4. Duc piesa in afara tablei (baza = 0 grade, grip = 180)
        print("\n[4] Duc piesa capturata in afara tablei...")
        cmd = "B150,S45,E90"  # Pozitie in afara tablei
        response = self.send_command(cmd)
        print(f"   Robot: {response}")
        time.sleep(0.2)

        # 5. Las piesa capturata
        print("\n[5] Las piesa capturata...")
        response = self.send_command("LASA")  # Grip deschis complet
        print(f"   Robot: {response}")
        time.sleep(0.2)

        # 6. Revenire safe
        print("\n[6] Revenire safe...")
        response = self.send_command("MIDDLE")
        print(f"   Robot: {response}")
        time.sleep(0.1)

        # 7. Acum mutam piesa atacatoare
        print("\n[7] Mutam piesa atacatoare...")
        return self.move_piece_between_squares(from_pos, capture_pos)

    def close(self) -> None:
        if self.serial:
            self.serial.close()
            print("Deconectat")


__all__ = ["ChessRobot", "RobotConfig", "ServoName"]

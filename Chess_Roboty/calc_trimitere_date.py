from chess_robot import ChessRobot


def main():
    PORT = "COM3"
    robot = ChessRobot(port=PORT)

    print("\n" + "=" * 50)
    print("ROBOT SAH - CONTROL")
    print("=" * 50)
    print("Comenzi:")
    print("  e2 e4       = Muta piesa de pe e2 pe e4")
    print("  q           = Iesire")
    print("-" * 50)

    while True:
        cmd = input("\n> ").strip().lower()

        if cmd in ["q", "quit", "exit"]:
            robot.close()
            break

        if len(cmd) == 5 and cmd[2] == " ":
            from_pos = cmd[:2]
            to_pos = cmd[3:]
            try:
                robot.move_piece_between_squares(from_pos, to_pos)
            except ValueError:
                print("Format invalid!  (ex: e2 e4)")
        else:
            print("Comanda invalida!")


if __name__ == "__main__":
    main()
import math
import serial
import time
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

class ServoName(Enum):
    BASE = 'base'
    SHOULDER = 'shoulder'
    ELBOW = 'elbow'

@dataclass
class RobotConfig:
    L1: float = 130.0
    L2: float = 120.0
    L3: float = 120.0
    L3_angle: float = 60.0
    H_shoulder: float = 90.0
    H_piece: float = 50.0
    square_size: float = 38.0
    distance_to_row8: float = 120.0
    base_offset: float = 14.0
    shoulder_offset: float = -8.0
    shoulder_scale: float = 0.62
    elbow_offset: float = 159.0
    elbow_scale: float = -1.0
    
    # Corecție pentru coloanele D-H
    base_right_offset: float = 2  # MĂRIT!

class ChessRobot:
    def __init__(self, port: str = 'COM3', baudrate: int = 115200):
        self.cfg = RobotConfig()
        angle_rad = math.radians(self. cfg.L3_angle)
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
    
    def chess_to_xy(self, pos: str) -> Tuple[float, float]:
        col = ord(pos[0]. lower()) - ord('a')
        row = int(pos[1])
        x = (col - 3.5) * self.cfg.square_size
        y = self. cfg.distance_to_row8 + (8 - row) * self.cfg.square_size
        return x, y
    
    def get_column(self, pos: str) -> int:
        return ord(pos[0].lower()) - ord('a')
    
    def solve_ik(self, x: float, y: float, pos: str = "") -> Optional[Dict[ServoName, int]]:
        cfg = self.cfg
        base_geom = 90.0 + math.degrees(math.atan2(x, y))
        base_angle = base_geom + cfg.base_offset
        
        # Corecție pentru coloanele D-H (index 3-7)
        if pos:
            col = self.get_column(pos)
            if col >= 3:  # D, E, F, G, H
                base_angle += cfg.base_right_offset
        
        r_xy = math.sqrt(x**2 + y**2)
        r_target = r_xy - self. eff_h
        z_rel = (cfg.H_piece + self.eff_v) - cfg.H_shoulder
        distance = math.sqrt(r_target**2 + z_rel**2)
        
        if distance > cfg.L1 + cfg.L2 or distance < abs(cfg.L1 - cfg.L2):
            return None
        
        cos_elbow = (cfg.L1**2 + cfg.L2**2 - distance**2) / (2 * cfg.L1 * cfg.L2)
        cos_elbow = max(-1.0, min(1.0, cos_elbow))
        elbow_geom = math.degrees(math.acos(cos_elbow))
        elbow_angle = cfg.elbow_scale * elbow_geom + cfg.elbow_offset
        
        alpha = math.degrees(math.atan2(z_rel, r_target))
        cos_beta = (cfg. L1**2 + distance**2 - cfg.L2**2) / (2 * cfg.L1 * distance)
        cos_beta = max(-1.0, min(1.0, cos_beta))
        beta = math.degrees(math.acos(cos_beta))
        shoulder_geom = alpha + beta
        shoulder_angle = cfg. shoulder_scale * shoulder_geom + cfg.shoulder_offset
        
        return {
            ServoName.BASE: int(round(base_angle)),
            ServoName.SHOULDER: int(round(shoulder_angle)),
            ServoName.ELBOW:  int(round(elbow_angle))
        }
    
    def send_command(self, cmd: str) -> str:
        if self.serial is None:
            return "Nu sunt conectat!"
        
        self.serial. reset_input_buffer()
        self.serial.write(f"{cmd}\n".encode())
        
        time.sleep(0.1)
        response = ""
        timeout = time.time() + 10
        while time.time() < timeout:
            if self.serial.in_waiting:
                response = self.serial.readline().decode(errors='ignore').strip()
                break
            time. sleep(0.1)
        return response
    
    def calculate_servo_angles(self, pos: str) -> Optional[Dict[ServoName, int]]:
        """
        Calculate servo angles for a target square.
        
        Args:
            pos: Chess square position (e.g., 'e4')
            
        Returns:
            Dictionary with servo angles or None if position is unreachable
        """
        x, y = self.chess_to_xy(pos)
        angles = self.solve_ik(x, y, pos)
        
        if angles is None:
            print(f"{pos.upper()} - Inaccesibil!")
            return None
        
        return angles
    
    def send_angles_to_esp32(self, angles: Dict[ServoName, int]) -> bool:
        """
        Send calculated servo angles to ESP32.
        
        Args:
            angles: Dictionary with BASE, SHOULDER, and ELBOW angles
            
        Returns:
            True if sent successfully, False otherwise
        """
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
    
    def move_to_square(self, pos: str) -> bool:
        """
        Move robot arm to a specific chess square.
        
        Args:
            pos: Chess square position (e.g., 'e4')
            
        Returns:
            True if move successful, False otherwise
        """
        angles = self.calculate_servo_angles(pos)
        
        if angles is None:
            return False
        
        col = self.get_column(pos)
        side = "(stanga)" if col < 3 else "(dreapta)" if col > 3 else "(centru)"
        print(f"{pos.upper()} {side}:  Baza={angles[ServoName.BASE]} Umar={angles[ServoName.SHOULDER]} Cot={angles[ServoName.ELBOW]}")
        return self.send_angles_to_esp32(angles)
    
    def move_piece_between_squares(self, from_pos: str, to_pos: str) -> bool:
        """
        Complete sequence: Move to square, pick up pawn, move to another square, release pawn.
        
        Args:
            from_pos: Source square (e.g., 'e2')
            to_pos: Destination square (e.g., 'e4')
            
        Returns:
            True if move successful, False otherwise
        """
        print(f"\n{'='*40}")
        print(f"MUTARE:  {from_pos.upper()} -> {to_pos.upper()}")
        print(f"{'='*40}")
        
        print("\n[1] Merg la piesa...")
        if not self.move_to_square(from_pos):
            return False
        time.sleep(0.5)
        
        print("\n[2] Prind piesa...")
        response = self.send_command("GRIP")
        print(f"   Robot: {response}")
        time.sleep(0.5)
        
        print("\n[3] Ridic...")
        response = self.send_command("SAFE")
        print(f"   Robot:  {response}")
        time.sleep(0.3)
        
        print("\n[4] Merg la destinatie...")
        if not self.move_to_square(to_pos):
            return False
        time.sleep(0.5)
        
        print("\n[5] Las piesa...")
        response = self.send_command("LASA")
        print(f"   Robot:  {response}")
        time.sleep(0.5)
        
        print("\n[6] Revenire safe...")
        response = self.send_command("SAFE")
        print(f"   Robot:  {response}")
        
        print(f"\nMUTARE COMPLETA: {from_pos.upper()} -> {to_pos.upper()}")
        return True
    
    def move_piece(self, from_pos: str, to_pos: str) -> bool:
        """Deprecated: Use move_piece_between_squares instead."""
        return self.move_piece_between_squares(from_pos, to_pos)
    
    def close(self):
        if self.serial:
            self.serial.close()
            print("Deconectat")

def main():
    PORT = 'COM3'
    robot = ChessRobot(port=PORT)
    
    print("\n" + "="*50)
    print("ROBOT SAH - CONTROL")
    print("="*50)
    print("Comenzi:")
    print("  e2 e4       = Muta piesa de pe e2 pe e4")
    print("  q           = Iesire")
    print("-"*50)
    
    while True:
        cmd = input("\n> ").strip().lower()
        
        if cmd in ['q', 'quit', 'exit']:
            robot.close()
            break
        elif len(cmd) == 5 and cmd[2] == ' ':
            from_pos = cmd[: 2]
            to_pos = cmd[3:]
            if (from_pos[0] in 'abcdefgh' and from_pos[1] in '12345678' and
                to_pos[0] in 'abcdefgh' and to_pos[1] in '12345678'):
                robot.move_piece_between_squares(from_pos, to_pos)
            else:
                print("Format invalid!  (ex: e2 e4)")
        else:
            print("Comanda invalida!")

if __name__ == "__main__": 
    main()
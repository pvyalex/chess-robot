"""
Interactive calibration for incorrect squares.

For each square:
  - Robot moves to IK-predicted position
  - You nudge base/shoulder/elbow with commands until it's correct
  - Script prints the _CALIB delta to paste into chess_robot.py

Commands while at a square:
  b +3   -> add 3 to base (or b -2 to subtract)
  s +2   -> adjust shoulder
  e -1   -> adjust elbow
  ok     -> confirm and move to next square
  skip   -> skip this square
  quit   -> exit
"""

import time
from chess_robot import ChessRobot, ServoName

INCORRECT_SQUARES = [
    "g1", "h1",
    "g2", "h2",
    "h8",
]

def main():
    robot = ChessRobot(port="COM3")
    results = {}

    print("\nCalibration helper for incorrect squares.")
    print("Commands: b +N / s +N / e +N  (nudge servo), ok (confirm), skip, quit\n")

    for square in INCORRECT_SQUARES:
        angles = robot.calculate_servo_angles(square)
        if angles is None:
            print(f"{square.upper()}: IK failed, skipping.")
            continue

        base     = angles[ServoName.BASE]
        shoulder = angles[ServoName.SHOULDER]
        elbow    = angles[ServoName.ELBOW]

        print(f"\n--- {square.upper()} ---")
        print(f"IK+calib angles: B={base}  S={shoulder}  E={elbow}")

        # Store starting angles so we can compute the delta at the end
        start_base     = base
        start_shoulder = shoulder
        start_elbow    = elbow

        # Send initial position
        cmd = f"B{base},S{shoulder},E{elbow}"
        robot.send_command(cmd)
        time.sleep(0.8)

        while True:
            user_in = input(f"  B={base} S={shoulder} E={elbow} > ").strip().lower()

            if user_in == "ok":
                db = base     - start_base
                ds = shoulder - start_shoulder
                de = elbow    - start_elbow
                col = ord(square[0]) - ord("a")
                row = int(square[1])
                results[square] = (col, row, db, ds, de)
                print(f"  Saved delta: B{db:+d} S{ds:+d} E{de:+d}")
                break

            elif user_in == "skip":
                print("  Skipped.")
                break

            elif user_in in ("quit", "exit"):
                print("\n--- Results so far ---")
                _print_results(results)
                robot.close()
                return

            else:
                parts = user_in.split()
                if len(parts) == 2 and parts[0] in ("b", "s", "e"):
                    try:
                        delta = int(parts[1])
                    except ValueError:
                        print("  Bad value. Example: b +3")
                        continue
                    if parts[0] == "b":
                        base = max(0, min(180, base + delta))
                    elif parts[0] == "s":
                        shoulder = max(0, min(180, shoulder + delta))
                    elif parts[0] == "e":
                        elbow = max(0, min(180, elbow + delta))

                    cmd = f"B{base},S{shoulder},E{elbow}"
                    robot.send_command(cmd)
                    time.sleep(0.3)
                else:
                    print("  Unknown command. Use: b +N, s +N, e +N, ok, skip, quit")

    print("\n--- All done ---")
    _print_results(results)
    robot.close()


def _print_results(results):
    if not results:
        print("  (nothing recorded)")
        return
    print("\nPaste these into _CALIB in chess_robot.py:\n")
    for sq, (col, row, db, ds, de) in results.items():
        print(f"        ({col}, {row}): ({db:+d}, {ds:+d}, {de:+d}),  # {sq.upper()}")


if __name__ == "__main__":
    main()

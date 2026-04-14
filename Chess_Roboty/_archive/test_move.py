"""
test_move.py — Manual move testing for constrained 4-DOF chess robot.

Allows you to test moving pieces from any square to any other square.
Robot uses 3 task DOF (Base rotation + X,Y position) with wrist always perpendicular.

Usage:
    python test_move.py

Commands:
    move <from> <to>    → Move piece (e.g., move e2 e4)
    capture <from> <to> → Capture move (e.g., capture e2 d3)
    angles <square>     → Show servo angles for square (e.g., angles e4)
    grip                → Close gripper
    release             → Open gripper
    safe                → Move arm to MIDDLE (safe height above board)
    base                → Move arm to BASE (fully folded rest position)
    help                → Show menu
    quit                → Exit
"""

import sys
from chess_robot_3dof_ik import ChessRobot, ServoName

def print_menu():
    print("\n" + "="*50)
    print("CHESS ROBOT MOVE TESTER")
    print("="*50)
    print("Commands:")
    print("  move <from> <to>      - Move piece (e.g., move e2 e4)")
    print("  capture <from> <to>   - Capture move (e.g., capture e2 d3)")
    print("  angles <square>       - Show servo angles for square (e.g., angles e4)")
    print("  grip                  - Test grip (close gripper)")
    print("  release               - Release (open gripper)")
    print("  safe                  - Move to MIDDLE (safe height)")
    print("  base                  - Move to BASE (folded rest)")
    print("  help                  - Show this menu")
    print("  quit                  - Exit")
    print("="*50 + "\n")

def main():
    print("Initializing robot...")
    robot = ChessRobot(port="COM3")

    if robot.serial is None:
        print("Failed to connect to robot. Check COM3 and power.")
        return

    print_menu()

    while True:
        try:
            cmd = input(">> ").strip().lower()

            if not cmd:
                continue

            tokens = cmd.split()
            action = tokens[0]

            # --- MOVE ---
            if action == "move":
                if len(tokens) != 3:
                    print("Usage: move <from> <to>")
                    continue
                from_sq, to_sq = tokens[1], tokens[2]
                print(f"\nMoving {from_sq.upper()} → {to_sq.upper()}...")
                robot.move_piece_between_squares(from_sq, to_sq)

            # --- CAPTURE ---
            elif action == "capture":
                if len(tokens) != 3:
                    print("Usage: capture <from> <to>")
                    continue
                from_sq, to_sq = tokens[1], tokens[2]
                print(f"\nCapturing: {from_sq.upper()} x {to_sq.upper()}...")
                robot.take_piece_and_move(from_sq, to_sq)

            # --- ANGLES ---
            elif action == "angles":
                if len(tokens) != 2:
                    print("Usage: angles <square>")
                    continue
                square = tokens[1]
                angles = robot.calculate_servo_angles(square)
                if angles:
                    print(f"\nAngles for {square.upper()}:")
                    print(f"  Base:     {angles[ServoName.BASE]:3d}°")
                    print(f"  Shoulder: {angles[ServoName.SHOULDER]:3d}°")
                    print(f"  Elbow:    {angles[ServoName.ELBOW]:3d}°")
                    print(f"  Wrist:    {angles[ServoName.WRIST]:3d}°")
                else:
                    print(f"Square {square.upper()} is unreachable!")

            # --- GRIP ---
            elif action == "grip":
                print("\nClosing gripper...")
                response = robot.send_command("GRIP")
                print(f"Response: {response}")

            # --- RELEASE ---
            elif action == "release":
                print("\nOpening gripper...")
                response = robot.send_command("LASA")
                print(f"Response: {response}")

            # --- SAFE ---
            elif action == "safe":
                print("\nMoving to MIDDLE (safe height)...")
                response = robot.send_command("MIDDLE")
                print(f"Response: {response}")

            # --- BASE ---
            elif action == "base":
                print("\nMoving to BASE (folded rest)...")
                response = robot.send_command("BASE")
                print(f"Response: {response}")

            # --- HELP ---
            elif action == "help":
                print_menu()

            # --- QUIT ---
            elif action == "quit":
                print("\nClosing connection...")
                robot.close()
                print("Goodbye!")
                break

            else:
                print(f"Unknown command: {action}")
                print("Type 'help' for menu")

        except KeyboardInterrupt:
            print("\n\nInterrupted. Closing...")
            robot.close()
            break
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    main()

from chess_robot import ChessRobot

def main():
    #port = input("Enter serial port for the robotic arm (e.g., COM3 or /dev/ttyUSB0): ").strip()
    robot = ChessRobot(port='COM3')
    print("Enter two squares to move (e.g., e2 e4), 'cap e4 d4' for a capture, or 'quit' to exit.")
    try:
        while True:
            user_in = input("Command: ").strip()
            if user_in.lower() in ('quit', 'exit'):
                break
            parts = user_in.lower().split()
            if len(parts) == 2:
                # Move piece
                from_sq, to_sq = parts
                robot.move_piece_between_squares(from_sq, to_sq)
            elif len(parts) == 3 and parts[0] == "cap":
                # Capture sequence: from_sq takes capture_sq
                _, from_sq, capture_sq = parts
                robot.take_piece_and_move(from_sq, capture_sq)
            else:
                print("Usage: e2 e4 (move), cap e4 d4 (capture), or quit")
    finally:
        robot.close()

if __name__ == "__main__":
    main()
import time
from chess_robot_ik_only import ChessRobot

def main():
    robot = ChessRobot()
    results = {}
    columns = 'abcdefgh'
    rows = '12345678'

    for row in rows:
        for col in columns:
            square = f"{col}{row}"
            print(f"\nMoving to square: {square.upper()}")
            success = robot._move_to_square(square)
            if not success:
                print(f"Failed to move to {square.upper()}.")
                results[square] = 'fail'
                continue
            # Wait for the robot to reach the square
            time.sleep(1)
            while True:
                user_input = input(f"Is the robot at {square.upper()}? (c=correct, i=incorrect): ").strip().lower()
                if user_input in ('c', 'i'):
                    results[square] = 'correct' if user_input == 'c' else 'incorrect'
                    break
                else:
                    print("Please enter 'c' for correct or 'i' for incorrect.")

    print("\nSummary of results:")
    for square, result in results.items():
        print(f"{square.upper()}: {result}")

if __name__ == "__main__":
    main()

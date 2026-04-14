from chess_robot import ChessRobot, ServoName


def main() -> None:
    robot = ChessRobot(port="COM3")
    try:
        # Option A: move to a square (compute + SEND angles)
        target_square = "e6"
        angles = robot.calculate_servo_angles(target_square)
        if angles is None:
            return 

        print("Base:", angles[ServoName.BASE])
        print("Shoulder:", angles[ServoName.SHOULDER])
        print("Elbow:", angles[ServoName.ELBOW])

        #robot.send_angles_to_esp32(angles)

        # Option B: full pawn move (pick + place)
        robot.move_piece_between_squares("e8", "h6")
    finally:
        robot.close()


if __name__ == "__main__":
    main()


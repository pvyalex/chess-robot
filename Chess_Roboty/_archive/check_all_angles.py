from chess_robot_ik_only import ChessRobot, ServoName

def all_board_squares():
    files = 'abcdefgh'
    ranks = '12345678'
    for r in reversed(ranks):   # h8 at the top, a1 at the bottom if you want
        for f in files:
            yield f"{f}{r}"

def main():
    # Choose your port or pass dummy string if not connected; only calculation is needed!
    robot = ChessRobot(port=None)
    print(f"{'Square':5} | {'Base':>6} | {'Shoulder':>8} | {'Elbow':>6}")
    print("-" * 40)
    for sq in all_board_squares():
        angles = robot.calculate_servo_angles(sq)
        if angles:
            base = angles[ServoName.BASE]
            sh = angles[ServoName.SHOULDER]
            el = angles[ServoName.ELBOW]
            print(f"{sq:5} | {base:6} | {sh:8} | {el:6}")
        else:
            print(f"{sq:5} |  unreachable")
    robot.close()
    
if __name__ == "__main__":
    main()
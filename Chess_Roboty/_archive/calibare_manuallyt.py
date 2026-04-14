import serial
import time

def get_port():
    import serial.tools.list_ports
    ports = [p.device for p in serial.tools.list_ports.comports()]
    print("Available serial ports:")
    for p in ports:
        print(" -", p)
    return input("Enter serial port (e.g., COM3 or /dev/ttyUSB0): ").strip()

def send_angles(ser, base, shoulder, elbow):
    cmd = f"B{base},S{shoulder},E{elbow}\n"
    print(f"Sending: {cmd.strip()}")
    ser.write(cmd.encode())
    time.sleep(0.5)
    # Print any response (optional)
    if ser.in_waiting:
        print("Robot:", ser.readline().decode().strip())

def main():
    port = get_port()
    ser = serial.Serial(port, baudrate=115200, timeout=1)

    # Default (neutral) positions
    base = 90
    shoulder = 90
    elbow = 90

    print("Joint Offset Interactive Tester")
    print("Type: b+ / b- / s+ / s- / e+ / e- to increment/decrement each joint by 1 degree.")
    print("Type 'set b 120', 'set s 45', or 'set e 110' to set an exact angle.")
    print("Type 'show' to display current angles, 'safe' to move SAFE position, or 'quit' to exit.")

    send_angles(ser, base, shoulder, elbow)

    try:
        while True:
            cmd = input("Command: ").strip().lower()
            if cmd == "quit":
                break
            elif cmd == "safe":
                ser.write(b"SAFE\n")
                print("Sent SAFE command.")
            elif cmd == "show":
                print(f"Current angles: base={base}, shoulder={shoulder}, elbow={elbow}")
            elif cmd in ("b+", "b-","s+","s-","e+","e-"):
                if cmd[0] == "b":
                    base += 1 if cmd[1] == "+" else -1
                elif cmd[0] == "s":
                    shoulder += 1 if cmd[1] == "+" else -1
                elif cmd[0] == "e":
                    elbow += 1 if cmd[1] == "+" else -1
                # Constrain to 0-180
                base = max(0, min(180, base))
                shoulder = max(0, min(180, shoulder))
                elbow = max(0, min(180, elbow))
                send_angles(ser, base, shoulder, elbow)
            elif cmd.startswith("set"):
                parts = cmd.split()
                if len(parts) == 3 and parts[1] in ("b","s","e"):
                    try:
                        val = int(parts[2])
                        val = max(0, min(180, val))
                        if parts[1]=="b":
                            base = val
                        elif parts[1]=="s":
                            shoulder = val
                        elif parts[1]=="e":
                            elbow = val
                        send_angles(ser, base, shoulder, elbow)
                    except ValueError:
                        print("Invalid angle.")
                else:
                    print("Usage: set b 120")
            else:
                print("Unknown command.")
    finally:
        ser.close()
        print("Serial port closed.")

if __name__ == "__main__":
    main()
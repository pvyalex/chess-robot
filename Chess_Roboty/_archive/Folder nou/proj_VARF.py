from TranslatareMiscari import white_Square
from Poza import GenerarePoze, GenerarePozaAutomata
from board_rectify import calibrate_board_from_image, warp_board
from detect_move_robust_no_chess import StableMoveDetector

import cv2
import chess
import chess.engine
import os

print("Incepem detectia mutarilor (cu GenerarePoze, fara robot, calibrare dinamica) + Stockfish.")

MODEL_PATH = r"C:\Users\alext\Desktop\varf_proj\chess_model_export\best-seg.pt"
STOCKFISH_PATH = r"C:\Users\alext\Desktop\varf_proj\stockfish\stockfish-windows-x86-64-avx2\stockfish\stockfish-windows-x86-64-avx2.exe"

board = chess.Board()
engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

detector = StableMoveDetector(
    inner_ratio=0.6,
    ema_alpha=0.65,
    z_min=2.0,
    top_k=6,
    conf_ratio_min=1.12
)

# Prima imagine de referinta
GenerarePoze("Prima_Mutare.jpg")

try:
    while True:
        GenerarePoze("A_Doua_Mutare.jpg")

        try:
            img1 = cv2.imread("Prima_Mutare.jpg")
            img2 = cv2.imread("A_Doua_Mutare.jpg")
            if img1 is None or img2 is None:
                print("Eroare la citirea imaginilor.")
                continue

            # Rectificare dinamica per imagine
            M1, w1, h1 = calibrate_board_from_image(img1, MODEL_PATH, out_size=1024)
            M2, w2, h2 = calibrate_board_from_image(img2, MODEL_PATH, out_size=1024)

            proc1 = warp_board(img1, M1, w1, h1)
            proc2 = warp_board(img2, M2, w2, h2)

            cv2.imwrite("Prelucrare Mutare 1.jpg", proc1)
            cv2.imwrite("Prelucrare Mutare 2.jpg", proc2)

            # Detector robust: setam referinta pe frame-ul 1, detectam pe frame-ul 2
            detector.set_reference(proc1)
            pair, dbg = detector.detect(proc2)

            if pair is None or not dbg.get("reliable", False):
                print("Detectie nesigura, reincercam...")
                print("Debug:", dbg)
                continue

            move1, move2 = pair
            print("Candidati detectati:", dbg.get("ranked", []))
            print("Pereche detectata:", move1, move2)

            # Verificarea ta existenta
            mutare_exacta = list(white_Square(move1, move2, board))
            uci_move = "".join(mutare_exacta)

            move_obj = chess.Move.from_uci(uci_move)
            if move_obj not in board.legal_moves:
                print(f"Mutare detectata, dar ilegala: {uci_move}")
                print("Reincercam...")
                continue

            # Mutarea jucatorului
            board.push(move_obj)
            print(f"Mutarea jucatorului: {uci_move}")

            if board.is_game_over():
                print(f"Joc terminat: {board.result()}")
                break

            # Mutarea Stockfish (afisare)
            result = engine.play(board, chess.engine.Limit(time=0.2))
            ai_move = result.move
            board.push(ai_move)
            print(f"Mutarea Stockfish: {ai_move.uci()}")

            if board.is_game_over():
                print(f"Joc terminat: {board.result()}")
                break

            # Actualizam referinta folosind functia ta
            GenerarePozaAutomata("Prima_Mutare.jpg", delay=10)
            if os.path.exists("A_Doua_Mutare.jpg"):
                os.remove("A_Doua_Mutare.jpg")

        except Exception as e:
            print(f"Eroare la procesare: {e}")
            print("Reincercam...")
            continue

finally:
    engine.quit()
from comparare_luminozitate import process_board, gasire_miscari
from Poza import GenerarePoze,GenerarePozaAutomata
from TranslatareMiscari import push_move, get_board, is_game_over, quit_engine,white_Square
from prelucrareImagini import gasire_colturi
import os 
import cv2
import chess 
import time
from chess_robot import ChessRobot, ServoName

#Start Game
print("Incepem jocul de Sah!")
robot = ChessRobot(port="COM3")
print("Calibrare")
#GenerarePoze('Calibrare.jpg') 

calib = cv2.imread('Calibrare.jpg')

if calib is None:
    print("Eroare la citirea imaginii de calibrare.")

M,w,h = gasire_colturi(calib)

print("Tabla este calibrata. Incepe jocul!")

GenerarePoze('Prima_Mutare.jpg')

board = chess.Board()
STOCKFISH_PATH = "C:\stick\IncercareLicenta\stockfish\stockfish-windows-x86-64-avx2.exe"  # update your path
engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

while True:

    GenerarePoze('A_Doua_Mutare.jpg')
    #wait pana se face mutarea eventual asteptarea unui semnal extern (momentan folosim tasta space)
    
    while True: # Loop pentru retry in caz de eroare
            
            mutare1 = cv2.imread('Prima_Mutare.jpg')
            mutare2 = cv2.imread('A_Doua_Mutare.jpg')

            if mutare1 is None or mutare2 is None:
                print("Eroare la citirea imaginilor de mutare.")
                continue
                
            try:
                prelucrare_mutare1 = cv2.warpPerspective(mutare1, M, (w, h))
                prelucrare_mutare2 = cv2.warpPerspective(mutare2, M, (w, h))

                cv2.imwrite('Prelucrare Mutare 1.jpg', prelucrare_mutare1)
                cv2.imwrite('Prelucrare Mutare 2.jpg', prelucrare_mutare2)

                lum_matrix_original = process_board('Prelucrare Mutare 1.jpg')
                lum_matrix_mutata   = process_board('Prelucrare Mutare 2.jpg')
                print(lum_matrix_original)
                print("-------------------")
                print(lum_matrix_mutata)

                mutare = gasire_miscari(lum_matrix_original,lum_matrix_mutata)
                # In varianta initiala a codului , Robotul va face doar mutarea cu culoarea neagra deci vom verifica care dintre urmatoarele mutarii este posoibila pentru mutarea user ului.
                #practic facem if move[0] e facut de alb sau move[1] e facut de alb
                print(mutare)
                move1 = mutare[0]
                move2 = mutare[1]
                
                #check which of square between move1 and move2 has a white piece on it
                mutare_exacta = list(white_Square(move1, move2, board))
                print(mutare_exacta)
                print(board)
                result , board ,destination_square = push_move(mutare_exacta,board,engine)
                
                print(result)
                #print(type(result))
                #Transmitem mutarea la Robot
                
                # Verificam daca exista o piesa pe pozitia destinatie (captura)
                # destination_square contine piesa de pe pozitia destinatie (sau None daca nu exista)
                if destination_square is not None:
                    # Exista piesa pe destinatie - facem captura
                    print(f"Captura detectata pe {result[2:]}")
                    robot.take_piece_and_move(result[:2], result[2:])
                else:
                    # Nu exista piesa - mutare simpla
                    robot.move_piece_between_squares(result[:2], result[2:])
                
                # Succes - pregatim pentru urmatoarea mutare
                GenerarePozaAutomata('Prima_Mutare.jpg',delay=5)
                os.remove('A_Doua_Mutare.jpg')

                break  # Iesim din loop-ul de retry daca totul a mers bine
                
            except Exception as e:
                print(f"Eroare la procesarea mutarii: {e}")
                print("Reincercam... Fa din nou a doua poza.")
                GenerarePoze('A_Doua_Mutare.jpg')  # Generam o noua poza inainte de retry
                continue 


    




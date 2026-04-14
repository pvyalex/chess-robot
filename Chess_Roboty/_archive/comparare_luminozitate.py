import cv2
import numpy as np

def process_board(image_path):
    # Citește imaginea
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Nu am găsit {image_path}")

    # Convertim în grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Dimensiunea tablei
    h, w = gray.shape
    cell_h, cell_w = h // 8, w // 8

    # Kernel pentru convoluție (blur 3x3)
    kernel = np.ones((3,3), np.float32) / 9.0

    # Matrice luminozitate 8x8
    lum_matrix = np.zeros((8,8), dtype=np.float32)

    for i in range(8):
        for j in range(8):
            # Decupăm celula
            y1, y2 = i*cell_h, (i+1)*cell_h
            x1, x2 = j*cell_w, (j+1)*cell_w
            cell = gray[y1:y2, x1:x2]

            # Convoluție
            conv = cv2.filter2D(cell, -1, kernel)

            # Luminozitate medie
            lum_matrix[i,j] = np.mean(conv)

    return lum_matrix

def gasire_miscari(lum_matrix_original,lum_matrix_mutata):
# Calculează diferența absolută între matrici
    diff_matrix = np.abs(lum_matrix_original - lum_matrix_mutata)

# Găsește cele mai mari două diferențe
    flat_diff = diff_matrix.flatten()
# Obține indicii celor mai mari două valori (începând de la sfârșit)
    max_indices = flat_diff.argsort()[-2:]

# Convertim indicii platiți înapoi în coordonate 2D
    max_positions = [np.unravel_index(idx, diff_matrix.shape) for idx in max_indices]
    max_values = [flat_diff[idx] for idx in max_indices]
    

    mutare = []  # Initialize empty list
    # Afișăm rezultatele în ordine descrescătoare
    print("Cele mai mari două diferențe de luminozitate:")
    for i in range(1, -1, -1):
        
        pos = max_positions[i]
        diff = max_values[i]
        orig_val = lum_matrix_original[pos]
        mutata_val = lum_matrix_mutata[pos]
    
        print(f"Diferența {i+1}: {diff:.2f} la poziția {pos}")
        print(f"  Valoare în prima imagine: {orig_val:.2f}")
        print(f"  Valoare în a doua imagine: {mutata_val:.2f}")
    
        if orig_val > mutata_val:
            print(f"  Prima imagine este mai luminoasă cu {diff:.2f}")
        else:
            print(f"  A doua imagine este mai luminoasă cu {diff:.2f}")
        print()
        #print("pos=",pos)
        val = [ '1','2','3','4','5','6','7','8']
        valoare1 = val[int(pos[0])]# 2
        poz = ['h','g','f','e','d','c','b','a'] 
        valoare2 = poz[int(pos[1])]  # 5
        
        mutare.append(valoare2+str(valoare1))  # Append new move to list


    return mutare    


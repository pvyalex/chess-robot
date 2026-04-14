import cv2 
import numpy as np
import sys

# Read image with error handling
#img =cv2.imread("poza_calibrare.jpg")
#img1=cv2.imread("x.jpg")
#img2=cv2.imread("y.jpg")

#if img is None:
    #print("Error: Could not load image 'poza_calibrare.jpg'")
    #ys.exit(1)
def gasire_colturi(img):
    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Preprocessing to improve corner detection
    gray = cv2.GaussianBlur(gray, (5,5), 0)

    # Pattern size = nr. de intersecții interioare
    pattern_size = (7, 7)

    # Find corners
    ret, corners = cv2.findChessboardCorners(
        gray, pattern_size, 
        flags=cv2.CALIB_CB_ADAPTIVE_THRESH + cv2.CALIB_CB_NORMALIZE_IMAGE
    )

    print("ret =", ret)
    print("corners =", corners)
    
    if ret:
        # Refine corner detection
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
        corners = cv2.cornerSubPix(gray, corners, (11,11), (-1,-1), criteria)
        
        # Array simplu (N,2)
        corners = corners.reshape(-1, 2)

        # Get the four corner points of the detected interior grid
        # (these are the actual corners detected by findChessboardCorners)
        c0 = corners[0]
        c1 = corners[pattern_size[0] - 1]
        c2 = corners[-pattern_size[0]]
        c3 = corners[-1]
        four_corners = np.array([c0, c1, c2, c3], dtype=np.float32)

        # Reorder based on image coordinates to preserve original orientation:
        # top-left = smallest (x + y), bottom-right = largest (x + y)
        # top-right = smallest (y - x), bottom-left = largest (y - x)
        s = four_corners.sum(axis=1)
        diff = four_corners[:, 1] - four_corners[:, 0]
        
        top_left = four_corners[np.argmin(s)]
        bottom_right = four_corners[np.argmax(s)]
        top_right = four_corners[np.argmin(diff)]
        bottom_left = four_corners[np.argmax(diff)]

        square_size_x = np.linalg.norm(top_right - top_left) / (pattern_size[0] - 1)
        square_size_y = np.linalg.norm(bottom_left - top_left) / (pattern_size[1] - 1)
        square_size = int((square_size_x + square_size_y) / 2)
        
        print("Dimensiune pătrat estimată (px):", square_size)
        
        # Extindem fiecare colț cu 1 pătrat
        # (vectori direcție aproximativi)
        vec_horiz = (top_right - top_left) / np.linalg.norm(top_right - top_left)
        vec_vert  = (bottom_left - top_left) / np.linalg.norm(bottom_left - top_left)
        
        top_left_exp     = top_left     - vec_horiz*square_size - vec_vert*square_size
        top_right_exp    = top_right    + vec_horiz*square_size - vec_vert*square_size
        bottom_right_exp = bottom_right + vec_horiz*square_size + vec_vert*square_size
        bottom_left_exp  = bottom_left  - vec_horiz*square_size + vec_vert*square_size
        
        pts_src = np.array([top_left_exp, top_right_exp, bottom_right_exp, bottom_left_exp], dtype="float32")
        
        # Dimensiune țintă = 8x8 pătrate
        w = h = square_size * 8
        pts_dst = np.array([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]], dtype="float32")
        
        # Transformare perspectivă
        M = cv2.getPerspectiveTransform(pts_src, pts_dst)
        
    else:
        print("Nu am detectat tabla de șah")
    
    return M, w, h


#cv2.destroyAllWindows()
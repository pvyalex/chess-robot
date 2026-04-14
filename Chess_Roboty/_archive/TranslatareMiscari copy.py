import chess
import chess.engine


def white_Square(move1, move2, board):


    sq1 = chess.parse_square(move1)
    sq2 = chess.parse_square(move2)

    piece1 = board.piece_at(sq1)
    piece2 = board.piece_at(sq2)

    if piece1 is not None and piece1.color == chess.WHITE:
        return (move1, move2)
    elif piece2 is not None and piece2.color == chess.WHITE:
        return (move2, move1)
    else:
        # Neither has a white piece; return original order
        return (move1, move2)
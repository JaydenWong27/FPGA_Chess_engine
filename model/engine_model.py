from model.constants import VALUE, BB_WHITE, BB_BLACK
import chess

PAWN_PRINTED = (
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
    5,  5, 10, 25, 25, 10,  5,  5,
    0,  0,  0, 20, 20,  0,  0,  0,
    5, -5,-10,  0,  0,-10, -5,  5,
    5, 10, 10,-20,-20, 10, 10,  5,
    0,  0,  0,  0,  0,  0,  0,  0
)

KNIGHT_PRINTED = (
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
)

BISHOP_PRINTED = (
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
)

ROOK_PRINTED = ( 
     0,  0,  0,  0,  0,  0,  0,  0,
    5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    0,  0,  0,  5,  5,  0,  0,  0
)

QUEEN_PRINTED = (
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
    -5,  0,  5,  5,  5,  5,  0, -5,
    0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20
)

KING_PRINTED = (
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
    20, 20,  0,  0,  0,  0, 20, 20,
    20, 30, 10,  0,  0, 10, 30, 20
)

#do note king printed only counts as the kings middle game

PRINTED = (PAWN_PRINTED, KNIGHT_PRINTED, BISHOP_PRINTED,
           ROOK_PRINTED, QUEEN_PRINTED, KING_PRINTED)


PST = tuple(tuple(table[sq ^ 56] for sq in range (64)) for table in PRINTED)
#this line does the flip , table's first printed entry is a8 not a1 XORing with 56 swaps rank 1 with 8 rank 2 with 7 and etc without changing file


def squares(bb):
    while bb:
        sq = (bb & -bb).bit_length() - 1
        yield sq
        bb &= bb - 1


def evaluate(pos):
    total = material(pos) + pst_score(pos)
    return -total if pos.stm else total 


def material(pos):
    total = 0
    for t in range(1, 7): 
        board = pos.bb[t-1]
        total += VALUE[t] * (board & pos.bb[BB_WHITE]).bit_count()
        total -= VALUE[t] * (board & pos.bb[BB_BLACK]).bit_count()
    return total 


def pst_score(pos):
    total = 0
    for t in range(1, 7):
        board = pos.bb[t - 1]
        for sq in squares(board & pos.bb[BB_WHITE]):
            total += PST[t - 1][sq]
        for sq in squares(board & pos.bb[BB_BLACK]):
            total -= PST[t - 1][sq ^ 56]
    return total

def contrib(white, piece, sq):

    if white:
        return VALUE[piece] + PST[piece - 1][sq]
    else:
        return -(VALUE[piece] + PST[piece - 1][sq ^ 56])

def eval_delta(board, move):
    us = board.turn
    piece = board.piece_type_at(move.from_square)
    frm = move.from_square
    to = move.to_square

    d = -contrib(us, piece, frm)

    new_piece = move.promotion if move.promotion is not None else piece
    d += contrib(us, new_piece, to)

    if board.is_en_passant(move):
        victim_sq = to - 8 if us else to + 8    # the pawn that's passed by
        d -= contrib(not us, chess.PAWN, victim_sq)
    elif board.piece_at(to) is not None:
        d -= contrib(not us, board.piece_type_at(to), to)

    if board.is_castling(move):
        if board.is_kingside_castling(move):
            rook_from, rook_to = frm + 3, frm + 1   # h-file to f-file
        else:
            rook_from, rook_to = frm - 4, frm - 1   # a-file to d-file
        d -= contrib(us, chess.ROOK, rook_from)
        d += contrib(us, chess.ROOK, rook_to)

    return d
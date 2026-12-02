from pathlib import Path
import sys
import chess
import random

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import os

from model.constants import MATE, INF, DRAW, MAX_PLY
from model.encode import from_board
from model.engine_model import evaluate

class Stats:
    def __init__(self):
        self.nodes = 0

def is_tactical(board, move):
    return board.is_capture(move) or move.promotion is not None

def hw_key(board, move):
    piece   = board.piece_type_at(move.from_square) - 1
    frm     = move.from_square
    to      = move.to_square

    if move.promotion is not None:
        promo = 5 - move.promotion 
    else :
        promo = 0

    return (piece, frm, to, promo)

VICTIM = {None: 0, chess.PAWN: 1, chess.KNIGHT: 2, chess.BISHOP: 3, chess.ROOK: 4, chess.QUEEN: 5}

def mvv_lva(board, move):
    if board.is_en_passant(move):
        victim = chess.PAWN
    else:
        victim = board.piece_type_at(move.to_square)
    attacker = board.piece_type_at(move.from_square)
    return VICTIM[victim] * 8 + (7 - attacker)

def order_moves(board, killers=None):
    k1, k2 = killers if killers else (None, None)
    def key(m):
        if is_tactical(board, m):
            return (0, -mvv_lva(board, m), hw_key(board, m))
        if m == k1:
            return (0, -2, hw_key(board, m))
        if m == k2:
            return (0, -1, hw_key(board, m))
        return (1, 0, hw_key(board, m))                   
    return sorted(board.legal_moves, key=key)

def qsearch(board, alpha, beta, ply, stats=None):
    if stats is not None:
        stats.nodes += 1

    stand = evaluate(from_board(board))
    if ply == MAX_PLY - 1:                       
        return stand

    in_check = board.is_check()

    if in_check:
        best = -INF                          
    else:
        if stand >= beta:
            return stand
        best = stand
        if stand > alpha:
            alpha = stand

    moves = order_moves(board)
    if in_check and not moves:                   
        return -(MATE - ply)                               

    for m in moves:
        if not in_check and not is_tactical(board, m):
            continue                              
        board.push(m)
        score = -qsearch(board, -beta, -alpha, ply + 1, stats)
        board.pop()

        if score > best:
            best = score
        if score > alpha:
            alpha = score
        if alpha >= beta:
            break

    return best

def negamax(board, depth, ply):
    if depth == 0:
        return qsearch(board, -INF, INF, ply), None

    moves = order_moves(board)

    if not moves:
        if (board.is_check() is True):
            return -(MATE - ply), None
        return DRAW, None

    best = -INF
    best_move = None
    for m in moves:
        board.push(m)
        score, _ = negamax(board, depth - 1, ply + 1)
        score = -score
        board.pop()

        if score > best:
            best = score
            best_move = m

    return best, best_move

def alphabeta(board, depth, ply, alpha, beta, stats=None, killers=None):
    if depth == 0:
        return qsearch(board, alpha, beta, ply, stats), None

    if stats is not None:
        stats.nodes += 1

    moves = order_moves(board, killers[ply] if killers else None)

    if not moves:
        if (board.is_check() is True):
            return -(MATE - ply), None
        return DRAW, None

    best = -INF
    best_move = None
    for m in moves:
        board.push(m)
        score, _ = alphabeta(board, depth - 1, ply + 1, -beta, -alpha, stats, killers)
        score = -score
        board.pop()

        if score > best:
            best = score
            best_move = m

        if score > alpha:
            alpha = score

        if alpha >= beta:
            if killers is not None and not is_tactical(board, m):
                k = killers[ply]
                if m != k[0]:
                    k[1] = k[0]
                    k[0] = m
            break

    return best, best_move

def search(board, depth, stats=None):
    killers = [[None, None] for _ in range(MAX_PLY)]
    return alphabeta(board, depth, 0, -INF, INF, stats, killers)
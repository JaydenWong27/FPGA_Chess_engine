import chess
import model.search as ms
from model.reference import random_boards
from model.search import negamax, alphabeta, search, Stats, order_moves, qsearch
from model.constants import MATE, INF, DRAW


def test_nodes_depth1_startpos():
    stats = Stats()
    search(chess.Board(), 1, stats)
    assert stats.nodes == 21

def test_nodes_no_moves():
    stats = Stats()
    search(chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"), 3, stats)
    assert stats.nodes == 1

def test_mate_in_one():
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    score, move = search(board, 2)
    assert move == chess.Move.from_uci("a1a8")
    assert score == MATE - 1

def test_stalemate():
    board = chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    score, move = search(board, 1)
    assert score == DRAW and move is None

def test_takes_free_queen():
    board = chess.Board("4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1")
    score, move = search(board, 1)
    assert move == chess.Move.from_uci("e4d5")


def test_alphabeta_matches_negamax():
    for board in random_boards(20, seed=5):
        assert alphabeta(board, 2, 0, -INF, INF) == negamax(board, 2, 0)

def test_captures_first_keeps_score():
    for board in random_boards(20, seed=7):
        for depth in (1, 2, 3):
            ab_score, _ = search(board, depth)
            nm_score, _ = negamax(board, depth, 0)
            assert ab_score == nm_score

def test_qsearch_sees_recapture():
    board = chess.Board("4k3/8/4p3/3p4/8/8/8/3QK3 w - - 0 1")
    score, move = search(board, 1)
    assert move != chess.Move.from_uci("d1d5")

def test_nodes_depth0_quiet():
    stats = Stats()
    search(chess.Board(), 0, stats)
    assert stats.nodes == 1

def test_mvv_lva_order():
    board = chess.Board("4k3/8/8/p2q4/1P6/8/8/3QK3 w - - 0 1")
    moves = order_moves(board)
    assert moves[0] == chess.Move.from_uci("d1d5")
    assert moves[1] == chess.Move.from_uci("b4a5")

def old_order(board, killers=None):
    return sorted(board.legal_moves,
                  key=lambda m: (0 if ms.is_tactical(board, m) else 1, ms.hw_key(board, m)))


def total_nodes(boards, depth):
    n = 0
    for b in boards:
        st = Stats()
        search(b, depth, st)
        n += st.nodes
    return n

def test_mvv_lva_fewer_nodes(monkeypatch):
    boards = random_boards(20, seed=11)
    new = total_nodes(boards, 2)
    monkeypatch.setattr(ms, "order_moves", old_order)
    old = total_nodes(boards, 2)
    print(f"nodes: old {old}, mvv-lva {new}")
    assert new < old

def test_qsearch_sees_mate_in_check():
    board = chess.Board()
    for m in ["f2f3", "e7e5", "g2g4", "d8h4"]
        board.push_uci(m)
    assert board.is_checkmate()
    assert qsearch(board, -INF, INF,0) == -MATE

def test_killers_same_score_fewer_nodes():
    boards = random_boards(10, seed=13)
    with_k = without_k = 0
    for b in boards:
        s1 = Stats()
        score_k, _ = search(b, 3, s1)
        s2 = Stats()
        score_n, _ = alphabeta(b, 3, 0, -INF, INF, s2)
        assert score_k == score_n, b.fen()
        with_k += s1.nodes
        without_k += s2.nodes
    print(f"nodes: no killers {without_k}, killers {with_k}")
    assert with_k < without_k
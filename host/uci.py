from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import argparse
import time
import chess
from host.link import Link, ModelLink
from host.driver import Engine
from model.constants import MATE, MATE_BOUND

def send(text):
    print(text, flush=True)

def set_position(tokens):
    if tokens[1] == "startpos":
        board = chess.Board()
        rest = tokens[2:]
    elif tokens[1] == "fen":
        board = chess.Board(" ".join(tokens[2:8]))
        rest = tokens[8:]
    if rest and rest[0] == "moves":
        for m in rest[1:]:
            board.push_uci(m)
    return board

GO_KEYS = ("wtime", "btime", "winc", "binc", "movetime", "movestogo", "depth")

def parse_go(tokens):
    opts = {}
    i = 1
    while i < len(tokens) - 1:
        if tokens[i] in GO_KEYS:
            opts[tokens[i]] = int(tokens[i + 1])
            i += 2
        else:
            i += 1
    return opts

def time_budget(opts, white):
    if "movetime" in opts:
        return opts["movetime"] / 1000
    left = opts.get("wtime" if white else "btime")
    if left is None:
        return None
    inc = opts.get("winc" if white else "binc", 0)
    mtg = opts.get("movestogo", 30)
    budget = left / mtg + inc * 0.8
    return min(budget, left * 0.5) / 1000

MAX_DEPTH = 20

def uci_score(score):
    if score >= MATE_BOUND:
        p = MATE - score
        return f"mate {(p + 1) // 2}"
    if score <= -MATE_BOUND:
        p = MATE + score
        return f"mate -{(p + 1) // 2}"
    return f"cp {score}"

def search_timed(engine, board, budget, fixed_depth):
    if budget is None:
        return engine.best_move(board, fixed_depth)

    best = (None, 0)
    start = time.monotonic()
    prev = None

    for d in range(1, MAX_DEPTH + 1):
        t0 = time.monotonic()
        try:
            move, score = engine.best_move(board, d)
        except Exception as e:
            send(f"info string depth {d} failed: {e}")
            break
        took = time.monotonic() - t0
        best = (move, score)
        send(f"info depth {d} score {uci_score(score)} time {int(took * 1000)}")

        if move is None:
            break

        factor = took/ prev if prev and prev > 0.001 else 6
        factor = max(factor, 3)
        used = time.monotonic() - start
        if used + took * factor > budget:
            break
        prev = took

    if best[0] is None and any(board.legal_moves):
        best = (next(iter(board.legal_moves)), 0)
    return best

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--depth", type=int, default=3)
    args = ap.parse_args()

    link = Link(args.port) if args.port else ModelLink()
    engine = Engine(link, args.depth)
    board = chess.Board()

    for line in sys.stdin:
        tokens = line.split()
        if not tokens:
            continue
        cmd = tokens[0]

        if cmd == "uci":
            send("id name FPGA_Chess")
            send("id author Jayden Wong")
            send("uciok")
        elif cmd == "isready":
            send("readyok")
        elif cmd == "ucinewgame":
            board = chess.Board()
        elif cmd == "position":
            board = set_position(tokens)
        elif cmd == "go":
            opts = parse_go(tokens)
            if "depth" in opts:
                budget, fixed = None, opts["depth"]
            else:
                budget, fixed = time_budget(opts, board.turn == chess.WHITE), args.depth
            move, score = search_timed(engine, board, budget, fixed)
            send("bestmove " + (move.uci() if move else "0000"))
        elif cmd == "quit":
            break

    link.close()

if __name__ == "__main__":
    main()
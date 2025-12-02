import math, random
from typing import List, Tuple, Optional

def legal_moves(board: List[List[str]]) -> List[Tuple[int,int]]:
    return [(r,c) for r in range(3) for c in range(3) if board[r][c] == " "]

def other_player(mark: str) -> str:
    return "O" if mark == "X" else "X"

def winner_on_board(board: List[List[str]]) -> Optional[str]:
    lines = [
        [(0,0),(0,1),(0,2)],[(1,0),(1,1),(1,2)],[(2,0),(2,1),(2,2)],
        [(0,0),(1,0),(2,0)],[(0,1),(1,1),(2,1)],[(0,2),(1,2),(2,2)],
        [(0,0),(1,1),(2,2)],[(0,2),(1,1),(2,0)]
    ]
    for a,b,c in lines:
        v = board[a[0]][a[1]]
        if v != " " and v == board[b[0]][b[1]] == board[c[0]][c[1]]:
            return v
    return None

def terminal(board: List[List[str]]):
    w = winner_on_board(board)
    if w: return True, w, False
    if not legal_moves(board): return True, None, True
    return False, None, False

def apply_move(board: List[List[str]], move: Tuple[int,int], mark: str):
    r,c = move
    b = [row[:] for row in board]
    b[r][c] = mark
    return b

class Node:
    def __init__(self, board, to_move, parent=None, move=None):
        self.board = board
        self.to_move = to_move
        self.parent = parent
        self.move = move
        self.children = []
        self.untried = legal_moves(board)
        self.visits = 0
        self.wins = 0.0

    def uct(self, c=math.sqrt(2.0)):
        return max(
            self.children,
            key=lambda n: (n.wins / (n.visits + 1e-9)) + c * math.sqrt(math.log(self.visits + 1) / (n.visits + 1e-9))
        )

    def expand(self):
        m = self.untried.pop()
        child = Node(apply_move(self.board, m, self.to_move), other_player(self.to_move), self, m)
        self.children.append(child)
        return child

    def backprop(self, res):
        n = self
        v = res
        while n:
            n.visits += 1
            n.wins += v
            v = 1.0 - v
            n = n.parent

def _rollout(board, to_move, target):
    b = [row[:] for row in board]
    tm = to_move
    while True:
        done, w, tie = terminal(b)
        if done:
            return 0.5 if tie else (1.0 if w == target else 0.0)
        m = random.choice(legal_moves(b))
        b = apply_move(b, m, tm)
        tm = other_player(tm)

def mcts_search(board, to_move, simulations):
    root = Node([row[:] for row in board], to_move)
    for _ in range(simulations):
        n = root
        while not n.untried and n.children:
            n = n.uct()
        done, _, _ = terminal(n.board)
        if n.untried and not done:
            n = n.expand()
        res = _rollout(n.board, n.to_move, other_player(n.to_move))
        n.backprop(res)
    best = max(root.children, key=lambda c: c.visits) if root.children else None
    if not best:
        moves = legal_moves(board)
        mv = moves[0] if moves else (0,0)
        return mv, {"children": [], "policy": [], "simulations": simulations}
    total = sum(ch.visits for ch in root.children) or 1
    children = [{"move": ch.move, "visits": ch.visits, "q": ch.wins/(ch.visits or 1)} for ch in root.children]
    policy = [{"move": ch.move, "p": ch.visits/total} for ch in root.children]
    return best.move, {
        "children": children,
        "policy": policy,
        "best_visits": best.visits,
        "best_q": best.wins/(best.visits or 1),
        "simulations": simulations
    }

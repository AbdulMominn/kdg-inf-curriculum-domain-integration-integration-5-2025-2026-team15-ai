from backend.core.mcts import mcts_search

def test_mcts_returns_legal():
    board = [[" "] * 3 for _ in range(3)]
    (r, c), stats = mcts_search(board, "X", simulations=50)
    assert board[r][c] == " "
    assert "policy" in stats

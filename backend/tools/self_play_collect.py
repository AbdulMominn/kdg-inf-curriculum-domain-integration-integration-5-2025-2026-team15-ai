import argparse
import json
import logging
import os
import random
import sys
import time
from datetime import datetime

import pandas as pd

try:
    from tqdm import tqdm
except Exception:
    tqdm = None

from ..tictactoe_api import (
    legal_moves,
    apply_move,
    other_player,
    terminal,
    mcts_search,
)

logger = logging.getLogger("self_play_collect")

SKILL_TO_SIMS = {"easy": 200, "medium": 1000, "hard": 4000}
EVAL_SIMS_DEFAULT = 8000  # strong evaluator for "best move"


def board_to_str(board):
    # compact board encoding for logging
    return "".join("".join(row) for row in board)


def choose_move(board, to_move, skill: str, epsilon: float):
    # epsilon-greedy exploration for diversity
    moves = legal_moves(board)
    if not moves:
        return None, {"policy": [], "children": [], "simulations": 0}
    if random.random() < epsilon:
        mv = random.choice(moves)
        return mv, {"policy": [], "children": [], "simulations": 0}
    sims = SKILL_TO_SIMS.get(skill, 1000)
    mv, stats = mcts_search(board, to_move, simulations=sims, return_stats=True)
    return mv, stats


def evaluate_best_move(board, to_move, eval_sims: int):
    # strong MCTS to log "best move" and policy
    mv, stats = mcts_search(board, to_move, simulations=eval_sims, return_stats=True)
    return mv, stats


def play_game(skill_p1: str, skill_p2: str, epsilon: float, eval_sims: int, seed: int | None):
    if seed is not None:
        random.seed(seed)

    board = [[" "] * 3 for _ in range(3)]
    to_move = "X"
    move_idx = 0
    moves_log = []
    t0 = time.time()

    while True:
        done, winner, tie = terminal(board)
        if done:
            duration_ms = int((time.time() - t0) * 1000)
            outcome = "draw" if tie else f"{winner}_wins"
            summary = {
                "total_moves": move_idx,
                "winner": winner if winner else None,
                "tie": bool(tie),
                "outcome": outcome,
                "duration_ms": duration_ms,
                "skill_p1": skill_p1,
                "skill_p2": skill_p2,
            }
            return moves_log, summary

        # pick skill per side
        skill = skill_p1 if to_move == "X" else skill_p2

        try:
            # evaluate strong best move for logging
            strong_mv, strong_stats = evaluate_best_move(board, to_move, eval_sims)

            # agent picks its move (with noise)
            chosen_mv, agent_stats = choose_move(board, to_move, skill, epsilon)
            if chosen_mv is None:
                # no legal moves (should be terminal already)
                chosen_mv = strong_mv
        except Exception:
            logger.exception("move selection failed at ply=%s to_move=%s board=%s", move_idx, to_move, board_to_str(board))
            raise

        # log pre-move state
        row = {
            "ply": move_idx,
            "to_move": to_move,
            "board_before": board_to_str(board),
            "legal_count": len(legal_moves(board)),
            "skill_side": skill,
            "epsilon": float(epsilon),
            # agent choice
            "move_row": int(chosen_mv[0]),
            "move_col": int(chosen_mv[1]),
            "agent_sims": int(agent_stats.get("simulations", 0)),
            "agent_policy": json.dumps(agent_stats.get("policy", [])),
            # strong evaluator
            "best_row": int(strong_mv[0]),
            "best_col": int(strong_mv[1]),
            "best_visits": int(strong_stats.get("best_visits", 0)),
            "best_q": float(strong_stats.get("best_q", 0.0)),
            "best_policy": json.dumps(strong_stats.get("policy", [])),
        }
        moves_log.append(row)

        # apply move
        board = apply_move(board, chosen_mv, to_move)
        move_idx += 1
        to_move = other_player(to_move)


def parse_pair_list(s: str):
    # e\.g\.: "easy,medium;medium,hard;hard,hard"
    pairs = []
    for part in s.split(";"):
        if not part.strip():
            continue
        a, b = [x.strip() for x in part.split(",")]
        pairs.append((a, b))
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=1000, help="number of games to generate")
    ap.add_argument("--epsilon", type=float, default=0.10, help="epsilon-greedy exploration rate")
    ap.add_argument("--eval-sims", type=int, default=EVAL_SIMS_DEFAULT, help="simulations for strong evaluator")
    ap.add_argument(
        "--pairs",
        type=str,
        default="easy,medium;medium,hard;hard,hard",
        help="semicolon-separated skill pairs 'X_skill,Y_skill'",
    )
    ap.add_argument("--version", type=str, default="v1", help="dataset version folder")
    ap.add_argument("--seed", type=int, default=None, help="global RNG seed")
    ap.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="logging verbosity",
    )
    ap.add_argument("--progress", action="store_true", help="show progress bar (requires tqdm)")
    ap.add_argument("--log-every", type=int, default=50, help="log a progress line every N games when no progress bar")
    ap.add_argument("--stop-on-error", action="store_true", help="stop immediately on first error")
    ap.add_argument("--heartbeat", type=str, default="", help="optional path to write heartbeat JSON")
    args = ap.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stdout,
        force=True,
    )

    if args.seed is not None:
        random.seed(args.seed)

    if args.progress and tqdm is None:
        logger.warning("`--progress` requested but `tqdm` is not installed; falling back to periodic logging.")

    skill_pairs = parse_pair_list(args.pairs)
    rows = []
    games = args.games

    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out_dir = os.path.join("data", "raw", args.version)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"selfplay_{ts}.parquet")
    hb_path = args.heartbeat if args.heartbeat else os.path.join(out_dir, "heartbeat.json")

    logger.info(
        "start self-play: games=%s pairs=%s epsilon=%.3f eval_sims=%s version=%s out=%s",
        games,
        skill_pairs,
        args.epsilon,
        args.eval_sims,
        args.version,
        out_path,
    )

    game_iter = range(games)
    if args.progress and tqdm is not None:
        game_iter = tqdm(range(games), desc="self-play games", unit="game")

    start_time = time.time()

    for g in game_iter:
        p = random.choice(skill_pairs)
        game_seed = None if args.seed is None else (args.seed + g)

        try:
            logger.debug(
                "game %s/%s start: X=%s O=%s seed=%s",
                g + 1,
                games,
                p[0],
                p[1],
                game_seed,
            )
            moves, summary = play_game(
                skill_p1=p[0],
                skill_p2=p[1],
                epsilon=args.epsilon,
                eval_sims=args.eval_sims,
                seed=game_seed,
            )
        except Exception:
            logger.exception("game %s failed; X=%s O=%s seed=%s", g + 1, p[0], p[1], game_seed)
            if args.stop_on_error:
                raise
            else:
                continue

        # attach game-level metadata to each move row
        for r in moves:
            r.update(
                {
                    "game_id": f"{ts}_{g:06d}",
                    "skill_p1": summary["skill_p1"],
                    "skill_p2": summary["skill_p2"],
                    "winner": summary["winner"],
                    "tie": summary["tie"],
                    "outcome": summary["outcome"],
                    "total_moves": summary["total_moves"],
                }
            )
        rows.extend(moves)

        # per-game completion log
        logger.info(
            "game %s/%s done: outcome=%s winner=%s tie=%s moves=%s duration_ms=%s",
            g + 1,
            games,
            summary["outcome"],
            summary["winner"],
            summary["tie"],
            summary["total_moves"],
            summary.get("duration_ms", -1),
        )

        # heartbeat for external monitoring
        try:
            hb = {
                "timestamp": datetime.utcnow().isoformat(),
                "completed_games": g + 1,
                "total_games": games,
                "percent": round(((g + 1) / games) * 100, 2),
                "last_outcome": summary["outcome"],
                "last_duration_ms": summary.get("duration_ms", None),
                "rows_buffered": len(rows),
                "output_path": out_path,
            }
            with open(hb_path, "w", encoding="utf-8") as f:
                json.dump(hb, f)
        except Exception:
            logger.debug("failed to write heartbeat to %s", hb_path, exc_info=True)

        # periodic progress line when no progress bar
        if not (args.progress and tqdm is not None):
            if ((g + 1) % max(1, args.log_every) == 0) or (g + 1 == games):
                elapsed = time.time() - start_time
                rate = (g + 1) / elapsed if elapsed > 0 else 0.0
                logger.info(
                    "progress: %s/%s (%.2f%%) elapsed=%.1fs rate=%.2f games/s rows=%s",
                    g + 1,
                    games,
                    ((g + 1) / games) * 100.0,
                    elapsed,
                    rate,
                    len(rows),
                )

    if not rows:
        logger.warning("no data generated.")
        print("No data generated.")  # keeps old behavior too
        return

    df = pd.DataFrame(rows)
    df = df.sample(frac=1.0, random_state=args.seed).reset_index(drop=True)

    try:
        df.to_parquet(out_path, index=False)
        logger.info("wrote %s rows to %s", len(df), out_path)
        print(f"Wrote {len(df)} rows to {out_path}")
    except Exception:
        logger.exception("failed to write parquet to %s", out_path)
        raise


if __name__ == "__main__":
    main()

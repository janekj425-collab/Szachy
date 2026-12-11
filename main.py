import io
import math
import os
import re
import subprocess
import threading
import tkinter as tk
from pathlib import Path
import chess
import chess.engine
import chess.pgn
import pygame
import requests

SQ = 92
BOARD_SIZE = SQ * 8
EVAL_BAR_W = 32
SIDE_W = 500
WIN_W = EVAL_BAR_W + BOARD_SIZE + SIDE_W
WIN_H = BOARD_SIZE + 40

BASE_DIR = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "PygameStockfishAnalyzer/1.0"}

# Zachowujemy głębokość 18; przyspieszenie daje selektywne MultiPV (drugi wariant tylko gdy zagrano najlepszy ruch).
ANALYSIS_DEPTH = 18

# Kolory planszy zbliżone do widoku Chess.com ze zrzutu użytkownika.
LIGHT_SQ = (239, 231, 218)
DARK_SQ = (76, 145, 166)
LAST_SQ_LIGHT = (246, 214, 106, 120)
LAST_SQ_DARK = (218, 178, 66, 130)

BG_PANEL = (16, 20, 30)
CARD_BG = (28, 34, 48)
CARD_BORDER = (66, 78, 104)
INPUT_BG = (21, 26, 38)
INPUT_ACTIVE = (30, 39, 56)
INPUT_BORDER_ACTIVE = (92, 172, 255)

BTN_PRIMARY = (44, 126, 232)
BTN_PRIMARY_HOVER = (68, 152, 255)
BTN_SEC = (38, 46, 62)
BTN_SEC_HOVER = (56, 68, 88)
BTN_SUCCESS = (46, 158, 92)
BTN_SUCCESS_HOVER = (64, 184, 110)

TEXT_MAIN = (246, 248, 252)
TEXT_MUTED = (158, 170, 190)
ACCENT_EVAL = (115, 224, 145)
ACCENT_BEST = (105, 185, 255)
ACCENT_WARN = (248, 198, 78)
ACCENT_ERR = (238, 92, 92)

TAG_ORDER = [
    "Genialny",
    "Świetny",
    "Najlepszy",
    "Znakomity",
    "Dobry",
    "Książkowy",
    "Niedokładność",
    "Błąd",
    "Przeoczenie",
    "Poważny błąd",
]

TAG_COLORS = {
    "Genialny": (38, 198, 218),
    "Świetny": (92, 156, 245),
    "Najlepszy": (110, 210, 75),
    "Znakomity": (132, 218, 118),
    "Dobry": (156, 204, 112),
    "Książkowy": (188, 146, 102),
    "Niedokładność": (245, 200, 70),
    "Błąd": (245, 140, 50),
    "Przeoczenie": (235, 90, 75),
    "Poważny błąd": (232, 52, 64),
}

TAG_SYMBOLS = {
    "Genialny": "!!",
    "Świetny": "!",
    "Najlepszy": "★",
    "Znakomity": "▲",
    "Dobry": "✓",
    "Książkowy": "B",
    "Niedokładność": "?!",
    "Błąd": "?",
    "Przeoczenie": "X",
    "Poważny błąd": "??",
}

LAST_MOVE_ARROW_RGBA = {
    "Genialny": (38, 198, 218, 215),
    "Świetny": (92, 156, 245, 200),
    "Najlepszy": (110, 210, 75, 195),
    "Znakomity": (108, 204, 106, 190),
    "Dobry": (145, 195, 110, 185),
    "Książkowy": (188, 146, 102, 185),
    "Niedokładność": (235, 185, 45, 190),
    "Błąd": (235, 125, 35, 195),
    "Przeoczenie": (225, 75, 55, 200),
    "Poważny błąd": (225, 42, 54, 210),
}

UNICODE_PIECES = {
    "P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
    "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚",
}

SAMPLE_PGN = """[Event "Sample"]
[White "White"]
[Black "Black"]
[Opening "Ruy Lopez: Morphy Defense"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *
"""

PIECE_VALUES = {
    chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
    chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0,
}

EP_EXCELLENT = 0.02
EP_GOOD = 0.05
EP_INACCURACY = 0.10
EP_MISTAKE = 0.20

BOOK_LINES = [
    "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Nb8 d4 Nbd7",
    "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8",
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O",
    "e4 e5 Nf3 Nc6 Bc4 Nf6 d4 exd4 O-O Nxe4 Re1 d5 Bxd5 Qxd5 Nc3 Qa5",
    "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6 dxc6 bxc6 Be2 h6",
    "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nxc6 bxc6 e5 Qe7 Qe2 Nd5 c4 Ba6",
    "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3 Nc6 O-O Be7 c4 Nb4",
    "e4 e5 Nf3 d6 d4 Nf6 Nc3 Nbd7 Bc4 Be7 O-O O-O Re1 c6",
    "e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3 Be7 d3 Nxc3 bxc3 O-O",
    "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ne5 Nf6 Bc4 d5 exd5 Bd6",
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6 f3 Be7 Qd2 O-O O-O-O Nbd7",
    "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 Nf6 Nc3 e5 Ndb5 d6 Bg5 a6 Na3 b5 Nd5 Be7",
    "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6 Be3 Bg7 f3 O-O Qd2 Nc6",
    "e4 c5 Nf3 e6 d4 cxd4 Nxd4 Nc6 Nc3 Qc7 Be3 a6 Qd2 Nf6 O-O-O Bb4",
    "e4 c5 c3 Nf6 e5 Nd5 d4 cxd4 Nf3 Nc6 cxd4 d6 Bc4 Nb6 Bb3 dxe5 Nxe5 Nxe5 dxe5 Qxd1+ Kxd1",
    "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7 e5 Nfd7 Bxe7 Qxe7 f4 O-O Nf3 c5",
    "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3 Ne7 Qg4 Qc7",
    "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6 Bd3 Bd6 O-O O-O",
    "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6 Nf3 Nd7 h5 Bh7 Bd3 Bxd3 Qxd3 e6",
    "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2 c5 Be3 Nd7",
    "e4 c6 d4 d5 exd5 cxd5 c4 Nf6 Nc3 e6 Nf3 Be7",
    "e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4 Bf5 Bd2 e6 Nd5 Qd8",
    "e4 d6 d4 Nf6 Nc3 g6 Nf3 Bg7 Be2 O-O O-O c6 a4 Nbd7",
    "e4 Nf6 e5 Nd5 d4 d6 Nf3 Bg4 Be2 e6 O-O Be7 c4 Nb6 Nc3 O-O",
    "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3 dxc4 Bxc4 Nd5 Bxe7 Qxe7 O-O Nxc3 Rxc3 e5",
    "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 Qe2 b5 Bb3 Nc6 Rd1 Qc7",
    "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O Nbd7",
    "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Bd3 dxc4 Bxc4 b5 Bd3 a6 e4 c5",
    "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5 O-O Nc6 a3 Bxc3 b3 dxc4 Bxc4 Qc7",
    "d4 Nf6 c4 e6 Nc3 Bb4 Qc2 O-O a3 Bxc3+ Qxc3 b6 Bg5 Bb7 e3 d6 f3 Nbd7",
    "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 Ne1 Nd7 Be3 f5 f3 f4",
    "d4 Nf6 c4 g6 Nc3 d5 cxd5 Nxd5 e4 Nxc3 bxc3 Bg7 Nf3 c5 Rb1 O-O Be2 cxd4 cxd4 Qa5+ Bd2 Qxa2 O-O Bg4",
    "d4 Nf6 c4 e6 Nf3 b6 g3 Bb7 Bg2 Be7 O-O O-O Nc3 Ne4 Qc2 Nxc3 Qxc3 c5",
    "d4 Nf6 c4 e6 g3 d5 Bg2 Be7 Nf3 O-O O-O dxc4 Qc2 a6 Qxc4 b5 Qc2 Bb7 Bd2 Be4 Qc1 Bb7",
    "d4 d5 Bf4 Nf6 e3 e6 Nf3 Bd6 Bg3 O-O Nbd2 c5 c3 Nc6 Bd3 Qe7",
    "d4 Nf6 Bf4 e6 e3 c5 c3 Nc6 Nd2 d5 Ngf3 Bd6 Bg3 O-O",
    "d4 f5 g3 Nf6 Bg2 e6 Nf3 Be7 O-O O-O c4 d6 Nc3 Qe8",
    "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2 Nb6 O-O Be7 d3 O-O",
    "c4 c5 Nf3 Nf6 Nc3 Nc6 g3 g6 Bg2 Bg7 O-O O-O d4 cxd4 Nxd4 d6",
    "Nf3 d5 g3 Nf6 Bg2 e6 O-O Be7 d3 O-O Nbd2 c5 e4 Nc6 c3 b5",
    "Nf3 Nf6 c4 g6 Nc3 Bg7 e4 d6 d4 O-O Be2 e5",
]


def _build_book() -> set:
    book = set()
    for line in BOOK_LINES:
        b = chess.Board()
        for san in line.split():
            try:
                b.push_san(san)
            except ValueError:
                break
            book.add(b.epd())
    return book


BOOK_POSITIONS = _build_book()
EVAL_CACHE: dict[tuple, dict] = {}


def find_stockfish_exe() -> Path:
    candidates = [
        BASE_DIR / "stockfish.exe",
        BASE_DIR / "stockfish" / "stockfish-windows-x86-64-universal.exe",
        BASE_DIR / "stockfish-windows-x86-64-universal.exe",
        BASE_DIR / "stockfish" / "stockfish",
        BASE_DIR / "stockfish",
    ]
    for cand in candidates:
        if cand.exists() and cand.is_file():
            return cand
    stockfish_dir = BASE_DIR / "stockfish"
    if stockfish_dir.exists():
        for exe in stockfish_dir.glob("stockfish*"):
            if exe.is_file() and exe.suffix in ("", ".exe"):
                return exe
    return BASE_DIR / "stockfish.exe"


def find_nnue_file() -> Path | None:
    for folder in (BASE_DIR / "stockfish", BASE_DIR):
        if folder.exists():
            nnues = sorted(folder.glob("*.nnue"), key=lambda p: p.stat().st_size, reverse=True)
            if nnues:
                return nnues[0]
    return None


STOCKFISH_EXE = find_stockfish_exe()


def set_clipboard_text(text: str) -> bool:
    try:
        root = tk.Tk()
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        root.destroy()
        return True
    except Exception:
        pass

    try:
        pygame.scrap.init()
        pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
        return True
    except Exception:
        return False


def get_clipboard_text() -> str:
    try:
        root = tk.Tk()
        root.withdraw()
        text = root.clipboard_get()
        root.destroy()
        if text:
            return str(text).replace("\x00", "")
    except Exception:
        pass

    try:
        pygame.scrap.init()
        raw = pygame.scrap.get_text() if hasattr(pygame.scrap, "get_text") else pygame.scrap.get(pygame.SCRAP_TEXT)
        if raw:
            if isinstance(raw, bytes):
                return raw.decode("utf-8", errors="ignore").replace("\x00", "")
            return str(raw).replace("\x00", "")
    except Exception:
        pass

    return ""


def _find_case_insensitive_file(directory: Path, target_name: str) -> Path | None:
    direct = directory / target_name
    if direct.exists() and direct.is_file():
        return direct
    if not directory.exists():
        return None
    low = target_name.lower()
    for entry in directory.iterdir():
        if entry.is_file() and entry.name.lower() == low:
            return entry
    return None


def _safe_load_image(path: Path, box_size: tuple[int, int], alpha: bool, keep_aspect: bool = False):
    try:
        raw = pygame.image.load(str(path))
        img = raw.convert_alpha() if alpha else raw.convert()
        target_w, target_h = box_size
        if keep_aspect and img.get_width() > 0 and img.get_height() > 0:
            scale = min(target_w / img.get_width(), target_h / img.get_height())
            new_w = max(1, int(round(img.get_width() * scale)))
            new_h = max(1, int(round(img.get_height() * scale)))
            return pygame.transform.smoothscale(img, (new_w, new_h))
        return pygame.transform.smoothscale(img, (target_w, target_h))
    except Exception as exc:
        print(f"[PNG] Błąd wczytywania {path}: {exc}")
        return None


def load_custom_assets():
    assets_dir = BASE_DIR / "assets"
    pieces_dir = assets_dir / "pieces"

    bg_file = None
    for cand_name in (
        "background.png", "background.jpg",
        "bg.png", "bg.jpg",
        "wallpaper.png", "wallpaper.jpg",
        "tlo.png", "tlo.jpg",
    ):
        bg_file = _find_case_insensitive_file(assets_dir, cand_name)
        if bg_file is not None:
            break

    custom_bg = None
    if bg_file is not None:
        custom_bg = _safe_load_image(bg_file, (WIN_W, WIN_H), alpha=False, keep_aspect=False)
        if custom_bg is not None:
            print(f"[PNG] Wczytano własne tło z {bg_file}")

    board_file = _find_case_insensitive_file(assets_dir, "board.png")
    board_img = None
    if board_file is not None:
        board_img = _safe_load_image(board_file, (BOARD_SIZE, BOARD_SIZE), alpha=False, keep_aspect=False)
    else:
        print(f"[PNG] Brak {assets_dir / 'board.png'} — używam domyślnej planszy.")

    file_map = {
        "P": "wP.png", "N": "wN.png", "B": "wB.png",
        "R": "wR.png", "Q": "wQ.png", "K": "wK.png",
        "p": "bP.png", "n": "bN.png", "b": "bB.png",
        "r": "bR.png", "q": "bQ.png", "k": "bK.png",
    }
    piece_imgs = {}
    pad = int(SQ * 0.08)
    for sym, fname in file_map.items():
        p = _find_case_insensitive_file(pieces_dir, fname)
        if p is not None:
            loaded = _safe_load_image(p, (SQ - pad * 2, SQ - pad * 2), alpha=True, keep_aspect=True)
            if loaded is not None:
                piece_imgs[sym] = loaded

    print(f"[PNG] Wczytano figur: {len(piece_imgs)}/12 z {pieces_dir}")
    return custom_bg, board_img, piece_imgs


def format_score_white(pov_score: chess.engine.PovScore) -> str:
    score = pov_score.white()
    if score.is_mate():
        mate_in = score.mate()
        if mate_in is None:
            return "Mat"
        return f"+M{mate_in}" if mate_in > 0 else f"-M{abs(mate_in)}"
    cp = score.score()
    if cp is None:
        return "?"
    return f"{cp / 100:+.2f}"


def wp_from_score(pov_score: chess.engine.PovScore, side: chess.Color) -> float:
    score = pov_score.pov(side)
    if score.is_mate():
        m = score.mate()
        return 1.0 if (m is not None and m > 0) else 0.0
    cp = score.score()
    if cp is None:
        return 0.5
    cp = max(-1000, min(1000, cp))
    return 1.0 / (1.0 + math.exp(-0.00368208 * cp))


def analyse_position(engine: chess.engine.SimpleEngine, board: chess.Board, depth: int, multipv: int = 1) -> dict:
    rep_flag = board.is_repetition(2)
    # Repetition history affects draw claims and therefore the engine score.
    # Include the complete move history so transpositions from different games
    # cannot incorrectly reuse a cached evaluation.
    history_key = tuple(m.uci() for m in board.move_stack)
    cache_key = (board.fen(), board.halfmove_clock, rep_flag, history_key, depth, multipv)
    if cache_key in EVAL_CACHE:
        return EVAL_CACHE[cache_key]

    if board.is_game_over(claim_draw=False):
        if board.is_checkmate():
            wp_w = 0.0 if board.turn == chess.WHITE else 1.0
            text = "0-1" if board.turn == chess.WHITE else "1-0"
        else:
            wp_w, text = 0.5, "0.00"
        res = {"wp_w": wp_w, "text": text, "best": None, "gap": 0.0, "legal": 0}
        EVAL_CACHE[cache_key] = res
        return res

    if not board.is_valid():
        raise ValueError(f"Nieprawidłowa pozycja szachowa (FEN: {board.fen()})")

    legal_count = board.legal_moves.count()
    mpv = min(max(1, int(multipv)), max(1, legal_count))
    infos = engine.analyse(
        board,
        chess.engine.Limit(depth=depth),
        multipv=mpv,
        info=chess.engine.INFO_SCORE | chess.engine.INFO_PV,
    )
    if isinstance(infos, dict):
        infos = [infos]

    top = infos[0]
    pov = top["score"]
    wp_stm = wp_from_score(pov, board.turn)
    gap = 0.0
    if len(infos) > 1 and "score" in infos[1]:
        gap = max(0.0, wp_stm - wp_from_score(infos[1]["score"], board.turn))

    wp_w = wp_stm if board.turn == chess.WHITE else 1.0 - wp_stm
    pv = top.get("pv") or []
    res = {
        "wp_w": wp_w,
        "text": format_score_white(pov),
        "best": pv[0] if pv else None,
        "gap": gap,
        "legal": legal_count,
    }
    EVAL_CACHE[cache_key] = res
    return res


def is_piece_sacrifice(board_before, board_after, move, side) -> bool:
    piece = board_before.piece_at(move.from_square)
    if piece is None or piece.piece_type in (chess.PAWN, chess.KING):
        return False
    moved_val = PIECE_VALUES[piece.piece_type]
    cap = board_before.piece_at(move.to_square)
    cap_val = PIECE_VALUES[cap.piece_type] if cap else 0

    if moved_val - cap_val < 180:
        return False

    attacks_on_to = list(board_after.attackers(not side, move.to_square))
    if not attacks_on_to:
        return False

    defended = board_after.is_attacked_by(side, move.to_square)
    lowest_att = min(
        (PIECE_VALUES.get(board_after.piece_type_at(sq), 10000) for sq in attacks_on_to),
        default=10000,
    )
    return (not defended) or (lowest_att < moved_val - 80)


def classify_move(board_before, board_after, move, ana_before, ana_after,
                  side, prev_move, prev_loss):
    wp_before = ana_before["wp_w"] if side == chess.WHITE else 1.0 - ana_before["wp_w"]
    wp_after = ana_after["wp_w"] if side == chess.WHITE else 1.0 - ana_after["wp_w"]

    is_best = ana_before["best"] is not None and move == ana_before["best"]
    loss = 0.0 if is_best else max(0.0, wp_before - wp_after)

    if board_after.epd() in BOOK_POSITIONS and loss <= EP_GOOD:
        return "Książkowy", TAG_SYMBOLS["Książkowy"], loss, loss * 100

    if (loss <= EP_EXCELLENT
            and wp_before < 0.92
            and wp_after >= 0.42
            and not board_after.is_checkmate()
            and is_piece_sacrifice(board_before, board_after, move, side)):
        return "Genialny", TAG_SYMBOLS["Genialny"], loss, loss * 100

    is_recapture = (prev_move is not None and move.to_square == prev_move.to_square
                    and board_before.is_capture(move))
    if (is_best and ana_before["legal"] > 1 and ana_before["gap"] >= 0.16
            and wp_before < 0.95 and not is_recapture):
        return "Świetny", TAG_SYMBOLS["Świetny"], loss, loss * 100

    if is_best:
        return "Najlepszy", TAG_SYMBOLS["Najlepszy"], 0.0, 0.0
    if loss <= EP_EXCELLENT:
        return "Znakomity", TAG_SYMBOLS["Znakomity"], loss, loss * 100
    if loss <= EP_GOOD:
        return "Dobry", TAG_SYMBOLS["Dobry"], loss, loss * 100
    if prev_loss >= EP_INACCURACY and wp_before >= 0.55 and loss <= EP_MISTAKE:
        return "Przeoczenie", TAG_SYMBOLS["Przeoczenie"], loss, loss * 100
    if loss <= EP_INACCURACY:
        return "Niedokładność", TAG_SYMBOLS["Niedokładność"], loss, loss * 100
    if loss <= EP_MISTAKE:
        return "Błąd", TAG_SYMBOLS["Błąd"], loss, loss * 100
    return "Poważny błąd", TAG_SYMBOLS["Poważny błąd"], loss, loss * 100


def _estimate_game_rating(avg_acc: float, side_counts: dict) -> int:
    brilliant = side_counts.get("Genialny", 0)
    great = side_counts.get("Świetny", 0)
    blunders = side_counts.get("Poważny błąd", 0)
    mistakes = side_counts.get("Błąd", 0)
    misses = side_counts.get("Przeoczenie", 0)
    inaccuracies = side_counts.get("Niedokładność", 0)

    base = 420 + (avg_acc - 50.0) * 46.0
    bonus = brilliant * 55 + great * 22
    penalty = blunders * 155 + mistakes * 85 + misses * 70 + inaccuracies * 22
    rating = base + bonus - penalty
    return max(600, min(3100, int(round(rating / 10.0) * 10)))


def compute_game_report(states: list[dict], headers: dict) -> dict:
    white_name = headers.get("White", "Białe") or "Białe"
    black_name = headers.get("Black", "Czarne") or "Czarne"
    opening = headers.get("Opening") or headers.get("ECO") or "Partia szachowa"

    counts = {c: {k: 0 for k in TAG_ORDER} for c in (chess.WHITE, chess.BLACK)}
    acc_samples = {chess.WHITE: [], chess.BLACK: []}

    for st in states[1:]:
        side, tag = st.get("side_moving"), st.get("move_tag")
        if side in counts and tag in counts[side]:
            counts[side][tag] += 1
            if tag == "Książkowy":
                acc_samples[side].append(100.0)
            else:
                drop = st.get("win_drop", 0.0)
                acc = 103.1668 * math.exp(-0.04354 * drop) - 3.1669
                acc_samples[side].append(max(0.0, min(100.0, acc)))

    def avg(v):
        return sum(v) / len(v) if v else 100.0

    w_acc = avg(acc_samples[chess.WHITE])
    b_acc = avg(acc_samples[chess.BLACK])

    return {
        "white_name": white_name,
        "black_name": black_name,
        "opening": opening,
        "counts": counts,
        "white_acc": w_acc,
        "black_acc": b_acc,
        "white_rating": _estimate_game_rating(w_acc, counts[chess.WHITE]),
        "black_rating": _estimate_game_rating(b_acc, counts[chess.BLACK]),
    }


def build_pgn_from_moves(moves: list[chess.Move], outcome_result: str = "*") -> str:
    game = chess.pgn.Game()
    game.headers["Event"] = "Gra w dwójkę"
    game.headers["White"] = "Gracz 1 (Białe)"
    game.headers["Black"] = "Gracz 2 (Czarne)"
    game.headers["Result"] = outcome_result

    board = chess.Board()
    node = game
    for mv in moves:
        node = node.add_variation(mv)
        board.push(mv)

    exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
    return game.accept(exporter)


def _extract_moves_fallback_pgn(text: str) -> str | None:
    cleaned = re.sub(r"\{[^}]*\}", " ", text)
    tokens = re.findall(
        r"\b(?:O-O-O|O-O|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?|[a-h]x[a-h][1-8](?:=[QRBN])?|[a-h][1-8](?:=[QRBN])?)[+#]?\b",
        cleaned,
    )
    if len(tokens) >= 2:
        pgn_moves = []
        for idx, tok in enumerate(tokens):
            if idx % 2 == 0:
                pgn_moves.append(f"{idx // 2 + 1}. {tok}")
            else:
                pgn_moves.append(tok)
        return " ".join(pgn_moves) + " *"
    return None


def resolve_pgn_from_input(raw_input: str) -> tuple[str, str]:
    text = (raw_input or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("Wklej PGN lub ID/link Lichess")

    lichess_match = re.search(r"lichess\.org/([A-Za-z0-9]{8})", text)
    if lichess_match:
        gid = lichess_match.group(1)
    elif re.fullmatch(r"[A-Za-z0-9]{8}", text):
        gid = text
    else:
        gid = None

    if gid:
        url = f"https://lichess.org/game/export/{gid}"
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        return resp.text, f"Lichess: {gid}"

    test_game = chess.pgn.read_game(io.StringIO(text))
    if test_game is not None and list(test_game.mainline_moves()):
        return text, "Wklejony PGN"

    split_match = re.search(r"(?:^|\s)(1\.\s*\S+)", text)
    if split_match:
        start_idx = split_match.start(1)
        headers_part = text[:start_idx].strip()
        moves_part = text[start_idx:].strip()
        fixed_headers = re.sub(r"\]\s*\[", "]\n[", headers_part)
        candidate = f"{fixed_headers}\n\n{moves_part}"
        game2 = chess.pgn.read_game(io.StringIO(candidate))
        if game2 is not None and list(game2.mainline_moves()):
            return candidate, "Wklejony PGN"

    fallback = _extract_moves_fallback_pgn(text)
    if fallback:
        game3 = chess.pgn.read_game(io.StringIO(fallback))
        if game3 is not None and list(game3.mainline_moves()):
            return fallback, "Wykryte ruchy"

    raise ValueError("Brak poprawnych ruchów w PGN")


def _configure_stockfish_19(engine: chess.engine.SimpleEngine, threads: int):
    available = engine.options
    cfg = {}
    if "Threads" in available:
        cfg["Threads"] = threads
    if "Hash" in available:
        cfg["Hash"] = 256
    if "UCI_ShowWDL" in available:
        cfg["UCI_ShowWDL"] = True
    if "UCI_AnalyseMode" in available:
        cfg["UCI_AnalyseMode"] = True

    nnue_path = find_nnue_file()
    if nnue_path is not None and "EvalFile" in available:
        cfg["EvalFile"] = str(nnue_path)

    if cfg:
        engine.configure(cfg)


def _popen_stockfish():
    if not STOCKFISH_EXE.exists() or not STOCKFISH_EXE.is_file():
        raise FileNotFoundError(
            "Nie znaleziono Stockfish. Umieść stockfish.exe obok main.py "
            "albo w folderze stockfish."
        )
    kwargs = {}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        return chess.engine.SimpleEngine.popen_uci(str(STOCKFISH_EXE), **kwargs)
    except Exception as exc:
        raise RuntimeError(
            f"Nie można uruchomić silnika Stockfish ({STOCKFISH_EXE.name}): {exc}"
        ) from exc


def analyze_pgn_states(pgn_text: str, depth: int = ANALYSIS_DEPTH, progress_cb=None):
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None or not list(game.mainline_moves()):
        raise ValueError("Niepoprawny lub pusty PGN.")

    headers = dict(game.headers)
    moves = list(game.mainline_moves())
    total = len(moves)
    board = game.board()
    if not board.is_valid():
        raise ValueError("Nieprawidłowa pozycja początkowa w PGN.")

    threads = min(4, max(1, (os.cpu_count() or 2)))

    with _popen_stockfish() as engine:
        engine_name = engine.id.get("name", "Stockfish")
        _configure_stockfish_19(engine, threads)
        engine.protocol.send_line("ucinewgame")

        if progress_cb:
            progress_cb(0, total, f"Analiza startu (0/{total})...")
        ana = analyse_position(engine, board, depth)

        states = [{
            "board": board.copy(), "last_move": None, "last_san": "",
            "best_move": ana["best"], "eval_text": ana["text"],
            "eval_ratio": max(0.03, min(0.97, ana["wp_w"])),
            "move_tag": "Start", "move_symbol": "", "pawn_loss": 0.0,
            "win_drop": 0.0, "side_moving": None, "ply": 0,
            "engine_name": engine_name,
        }]

        prev_move, prev_loss = None, 0.0
        for i, move in enumerate(moves, start=1):
            if progress_cb:
                pct = int((i / total) * 100)
                progress_cb(i, total, f"Analizuję ruch {i}/{total} ({pct}%)")

            side = board.turn
            san_move = board.san(move)
            board_before = board.copy(stack=True)
            ana_before = ana

            # Dodatkowy drugi wariant liczymy tylko wtedy, gdy gracz zagrał
            # najlepszy ruch Stockfisha. Dzięki temu zachowujemy informację
            # potrzebną do oznaczenia ruchu jako „Świetny”, ale nie liczymy
            # MultiPV=2 dla każdej pozycji.
            if (move == ana_before.get("best") and ana_before.get("legal", 0) > 1
                    and ana_before.get("gap", 0.0) == 0.0):
                ana_before = analyse_position(engine, board, depth, multipv=2)
                ana = ana_before

            board.push(move)
            board_after = board.copy(stack=True)
            ana = analyse_position(engine, board_after, depth)

            tag, sym, loss, win_drop = classify_move(
                board_before, board_after, move, ana_before, ana,
                side, prev_move, prev_loss,
            )

            states.append({
                "board": board.copy(stack=False), "last_move": move, "last_san": san_move,
                "best_move": ana["best"], "eval_text": ana["text"],
                "eval_ratio": max(0.03, min(0.97, ana["wp_w"])),
                "move_tag": tag, "move_symbol": sym, "pawn_loss": loss,
                "win_drop": win_drop, "side_moving": side, "ply": i,
                "engine_name": engine_name,
            })
            prev_move, prev_loss = move, loss

    return states, compute_game_report(states, headers)


def build_fancy_backdrop(custom_bg: pygame.Surface | None = None) -> pygame.Surface:
    if custom_bg is not None:
        return custom_bg

    bg = pygame.Surface((WIN_W, WIN_H))

    top_col = (12, 16, 26)
    bot_col = (22, 27, 42)
    for y in range(WIN_H):
        t = y / max(1, WIN_H - 1)
        r = int(top_col[0] + (bot_col[0] - top_col[0]) * t)
        g = int(top_col[1] + (bot_col[1] - top_col[1]) * t)
        b = int(top_col[2] + (bot_col[2] - top_col[2]) * t)
        pygame.draw.line(bg, (r, g, b), (0, y), (WIN_W, y))

    glow = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)

    blobs = [
        (240, 150, 290, (38, 198, 218, 28)),
        (640, 560, 340, (82, 162, 255, 26)),
        (EVAL_BAR_W + BOARD_SIZE + 140, 150, 320, (58, 150, 255, 34)),
        (WIN_W - 110, 440, 300, (110, 210, 75, 24)),
        (WIN_W - 140, WIN_H - 120, 320, (235, 175, 55, 24)),
    ]
    for cx, cy, rad, col in blobs:
        for step in range(7, 0, -1):
            rr = int(rad * (step / 7.0))
            alpha = max(4, col[3] // 6)
            pygame.draw.circle(glow, (col[0], col[1], col[2], alpha), (cx, cy), rr)

    step_g = 32
    for x in range(0, WIN_W, step_g):
        pygame.draw.line(glow, (150, 175, 220, 14), (x, 0), (x, WIN_H), width=1)
    for y in range(0, WIN_H, step_g):
        pygame.draw.line(glow, (150, 175, 220, 14), (0, y), (WIN_W, y), width=1)

    pygame.draw.circle(glow, (110, 195, 255, 24), (WIN_W - 95, 95), 135, width=2)
    pygame.draw.circle(glow, (110, 195, 255, 15), (WIN_W - 95, 95), 175, width=1)
    pygame.draw.circle(glow, (235, 195, 95, 22), (WIN_W - 85, WIN_H - 85), 140, width=2)

    bg.blit(glow, (0, 0))
    return bg


def draw_tag_icon(screen: pygame.Surface, cx: int, cy: int, radius: int, tag: str, font_tiny: pygame.font.Font):
    col = TAG_COLORS.get(tag, ACCENT_BEST)
    pygame.draw.circle(screen, col, (cx, cy), radius)
    pygame.draw.circle(screen, (250, 252, 255), (cx, cy), radius, width=1)

    dark = (18, 22, 28)
    light = (255, 255, 255)

    if tag == "Najlepszy":
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * (math.pi / 5)
            r = radius * 0.62 if k % 2 == 0 else radius * 0.28
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        pygame.draw.polygon(screen, dark, pts)
    elif tag == "Znakomity":
        for dy in (-2, 3):
            p1 = (cx - radius * 0.42, cy + dy + 2)
            p2 = (cx, cy + dy - 3)
            p3 = (cx + radius * 0.42, cy + dy + 2)
            pygame.draw.lines(screen, dark, False, [p1, p2, p3], width=2)
    elif tag == "Dobry":
        p1 = (cx - radius * 0.42, cy + 1)
        p2 = (cx - radius * 0.10, cy + radius * 0.36)
        p3 = (cx + radius * 0.45, cy - radius * 0.32)
        pygame.draw.lines(screen, dark, False, [p1, p2, p3], width=2)
    elif tag == "Książkowy":
        book_r = pygame.Rect(cx - radius * 0.45, cy - radius * 0.42, radius * 0.9, radius * 0.84)
        pygame.draw.rect(screen, dark, book_r, border_radius=2)
        pygame.draw.line(screen, light, (cx, book_r.top + 2), (cx, book_r.bottom - 2), width=1)
    elif tag == "Przeoczenie":
        d = radius * 0.36
        pygame.draw.line(screen, light, (cx - d, cy - d), (cx + d, cy + d), width=2)
        pygame.draw.line(screen, light, (cx + d, cy - d), (cx - d, cy + d), width=2)
    else:
        txt = TAG_SYMBOLS.get(tag, "•")
        t_col = light if tag in ("Błąd", "Poważny błąd", "Świetny", "Genialny") else dark
        s = font_tiny.render(txt, True, t_col)
        screen.blit(s, s.get_rect(center=(cx, cy)))


def square_to_grid(sq: chess.Square, flipped: bool) -> tuple[int, int]:
    file_idx = chess.square_file(sq)
    rank_idx = chess.square_rank(sq)
    if not flipped:
        col = file_idx
        row = 7 - rank_idx
    else:
        col = 7 - file_idx
        row = rank_idx
    return col, row


def grid_to_square(col: int, row: int, flipped: bool) -> chess.Square:
    if not flipped:
        file_idx = col
        rank_idx = 7 - row
    else:
        file_idx = 7 - col
        rank_idx = row
    return chess.square(file_idx, rank_idx)


def square_to_center(sq: chess.Square, flipped: bool = False) -> tuple[float, float]:
    col, row = square_to_grid(sq, flipped)
    return (col + 0.5) * SQ, (row + 0.5) * SQ


def draw_eval_bar(screen: pygame.Surface, ratio: float, eval_text: str, flipped: bool, font_tiny: pygame.font.Font):
    bar_rect = pygame.Rect(0, 0, EVAL_BAR_W, BOARD_SIZE)
    pygame.draw.rect(screen, (36, 39, 46), bar_rect)

    eff_ratio = (1.0 - ratio) if flipped else ratio
    white_h = int(round(BOARD_SIZE * eff_ratio))
    black_h = BOARD_SIZE - white_h

    top_col = (238, 241, 246) if flipped else (32, 35, 42)
    bot_col = (32, 35, 42) if flipped else (238, 241, 246)

    pygame.draw.rect(screen, top_col, (0, 0, EVAL_BAR_W, black_h))
    pygame.draw.rect(screen, bot_col, (0, black_h, EVAL_BAR_W, white_h))
    pygame.draw.line(screen, (90, 165, 255), (0, black_h), (EVAL_BAR_W, black_h), width=2)

    lbl_col = (240, 242, 246) if eff_ratio < 0.5 else (25, 28, 34)
    lbl_y = 16 if eff_ratio < 0.5 else BOARD_SIZE - 16
    surf = font_tiny.render(eval_text.replace("+", ""), True, lbl_col)
    screen.blit(surf, surf.get_rect(center=(EVAL_BAR_W // 2, lbl_y)))


def draw_board_layer(screen: pygame.Surface, board_img, offset_x: int, flipped: bool = False):
    if board_img is not None:
        screen.blit(board_img, (offset_x, 0))
        return
    for r in range(8):
        for c in range(8):
            color = LIGHT_SQ if (r + c) % 2 == 0 else DARK_SQ
            cell = pygame.Rect(offset_x + c * SQ, r * SQ, SQ, SQ)
            pygame.draw.rect(screen, color, cell)
            # Delikatna tekstura ukośnych smug na niebieskich polach.
            if (r + c) % 2:
                stripe = (91, 158, 177)
                for k in range(-SQ, SQ * 2, 22):
                    x1 = max(cell.left, cell.left + k)
                    y1 = max(cell.top, cell.top - k)
                    x2 = min(cell.right, cell.left + k + SQ)
                    y2 = min(cell.bottom, cell.top - k + SQ)
                    if x1 <= x2 and y1 <= y2:
                        pygame.draw.line(screen, stripe, (x1, y1), (x2, y2), 2)


def draw_last_move_highlight(screen: pygame.Surface, move: chess.Move | None, offset_x: int, flipped: bool):
    if move is None:
        return
    overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
    for sq in (move.from_square, move.to_square):
        col, row = square_to_grid(sq, flipped)
        is_light = (row + col) % 2 == 0
        col_rgba = LAST_SQ_LIGHT if is_light else LAST_SQ_DARK
        pygame.draw.rect(overlay, col_rgba, (col * SQ, row * SQ, SQ, SQ))
    screen.blit(overlay, (offset_x, 0))


def draw_legal_move_highlights(
    screen: pygame.Surface,
    board: chess.Board,
    selected_sq: chess.Square | None,
    legal_targets: set[chess.Square],
    offset_x: int,
    flipped: bool,
):
    if selected_sq is None:
        return
    overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)
    sc, sr = square_to_grid(selected_sq, flipped)
    pygame.draw.rect(overlay, (76, 175, 255, 110), (sc * SQ, sr * SQ, SQ, SQ))
    pygame.draw.rect(overlay, (130, 210, 255, 220), (sc * SQ, sr * SQ, SQ, SQ), width=3)

    for sq in legal_targets:
        c, r = square_to_grid(sq, flipped)
        cx = c * SQ + SQ // 2
        cy = r * SQ + SQ // 2
        is_cap = board.is_capture(chess.Move(selected_sq, sq)) or (
            board.piece_at(selected_sq) is not None
            and board.piece_at(selected_sq).piece_type == chess.PAWN
            and sq == board.ep_square
        )
        if is_cap:
            pygame.draw.circle(overlay, (235, 82, 82, 165), (cx, cy), int(SQ * 0.41), width=5)
        else:
            pygame.draw.circle(overlay, (42, 48, 60, 125), (cx, cy), int(SQ * 0.16))
            pygame.draw.circle(overlay, (245, 248, 255, 175), (cx, cy), int(SQ * 0.16), width=2)

    screen.blit(overlay, (offset_x, 0))


def draw_move_piece_badge(
    screen: pygame.Surface,
    move: chess.Move | None,
    offset_x: int,
    tag: str,
    elapsed_s: float,
    flipped: bool,
    font_tiny: pygame.font.Font,
):
    if move is None or tag == "Start":
        return
    col, row = square_to_grid(move.to_square, flipped)
    sq_x = offset_x + col * SQ
    sq_y = row * SQ

    bob = 0
    if tag == "Genialny":
        bob = -int(3.0 * (0.5 + 0.5 * math.sin(elapsed_s * 7.5)))
    elif tag == "Poważny błąd":
        bob = int(2.5 * (0.5 + 0.5 * math.sin(elapsed_s * 9.0)))

    r = 13
    cx = sq_x + SQ - r - 3
    cy = sq_y + r + 3 + bob
    draw_tag_icon(screen, cx, cy, r, tag, font_tiny)


def draw_brilliant_animation(screen: pygame.Surface, move: chess.Move | None, offset_x: int, elapsed_s: float, flipped: bool):
    if move is None:
        return
    cx, cy = square_to_center(move.to_square, flipped)
    overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)

    phase1 = (elapsed_s * 2.0) % 1.0
    phase2 = (elapsed_s * 2.0 + 0.5) % 1.0
    pulse = 0.5 + 0.5 * math.sin(elapsed_s * 7.5)

    pygame.draw.circle(overlay, (38, 198, 218, int(200 * (1.0 - phase1))), (int(cx), int(cy)), int(SQ * (0.32 + phase1 * 0.32)), width=4)
    pygame.draw.circle(overlay, (130, 245, 255, int(155 * (1.0 - phase2))), (int(cx), int(cy)), int(SQ * (0.30 + phase2 * 0.28)), width=2)
    pygame.draw.circle(overlay, (38, 198, 218, int(65 + 55 * pulse)), (int(cx), int(cy)), int(SQ * 0.42), width=3)

    for k in range(8):
        ang = elapsed_s * 1.6 + k * (math.pi / 4.0)
        r_in = SQ * 0.42
        r_out = SQ * (0.51 + 0.06 * pulse)
        x_in = cx + math.cos(ang) * r_in
        y_in = cy + math.sin(ang) * r_in
        x_out = cx + math.cos(ang) * r_out
        y_out = cy + math.sin(ang) * r_out
        pygame.draw.line(overlay, (140, 248, 255, int(140 + 85 * pulse)), (x_in, y_in), (x_out, y_out), width=2)
        pygame.draw.circle(overlay, (220, 255, 255, int(170 + 75 * pulse)), (int(x_out), int(y_out)), 3)

    screen.blit(overlay, (offset_x, 0))


def draw_blunder_animation(screen: pygame.Surface, move: chess.Move | None, offset_x: int, elapsed_s: float, flipped: bool):
    if move is None:
        return
    cx, cy = square_to_center(move.to_square, flipped)
    overlay = pygame.Surface((BOARD_SIZE, BOARD_SIZE), pygame.SRCALPHA)

    phase = (elapsed_s * 2.4) % 1.0
    pulse = 0.5 + 0.5 * math.sin(elapsed_s * 9.0)

    pygame.draw.circle(overlay, (232, 52, 64, int(190 * (1.0 - phase))), (int(cx), int(cy)), int(SQ * (0.34 + phase * 0.26)), width=4)
    pygame.draw.rect(
        overlay,
        (225, 42, 54, int(55 + 45 * pulse)),
        pygame.Rect(int(cx - SQ * 0.44), int(cy - SQ * 0.44), int(SQ * 0.88), int(SQ * 0.88)),
        width=3,
        border_radius=10,
    )
    pygame.draw.line(
        overlay,
        (255, 95, 105, int(125 + 75 * pulse)),
        (cx - SQ * 0.28, cy - SQ * 0.28),
        (cx + SQ * 0.28, cy + SQ * 0.28),
        width=2,
    )
    pygame.draw.line(
        overlay,
        (255, 95, 105, int(125 + 75 * pulse)),
        (cx + SQ * 0.28, cy - SQ * 0.28),
        (cx - SQ * 0.28, cy + SQ * 0.28),
        width=2,
    )

    screen.blit(overlay, (offset_x, 0))


def draw_pieces_layer(screen: pygame.Surface, board: chess.Board, piece_imgs: dict, offset_x: int, flipped: bool, font_piece: pygame.font.Font):
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if not piece:
            continue
        col, row = square_to_grid(sq, flipped)
        cx = offset_x + col * SQ + SQ // 2
        cy = row * SQ + SQ // 2

        sym = piece.symbol()
        if sym in piece_imgs:
            img = piece_imgs[sym]
            rect = img.get_rect(center=(cx, cy))
            screen.blit(img, rect)
        else:
            glyph = UNICODE_PIECES.get(sym, sym)
            txt_color = (255, 255, 255) if piece.color == chess.WHITE else (20, 20, 20)
            outline_color = (20, 20, 20) if piece.color == chess.WHITE else (230, 230, 230)
            for ox, oy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                o_surf = font_piece.render(glyph, True, outline_color)
                screen.blit(o_surf, o_surf.get_rect(center=(cx + ox, cy + oy)))
            surf = font_piece.render(glyph, True, txt_color)
            screen.blit(surf, surf.get_rect(center=(cx, cy)))


def _draw_arrow_segment(
    surf: pygame.Surface,
    p1: tuple[float, float],
    p2: tuple[float, float],
    width: float,
    color: tuple[int, int, int, int],
    round_start: bool = True,
    round_end: bool = True,
):
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1e-3:
        return
    px, py = (-dy / dist) * (width * 0.5), (dx / dist) * (width * 0.5)
    pts = [
        (x1 + px, y1 + py),
        (x2 + px, y2 + py),
        (x2 - px, y2 - py),
        (x1 - px, y1 - py),
    ]
    pygame.draw.polygon(surf, color, pts)
    r = width * 0.5
    if round_start:
        pygame.draw.circle(surf, color, (x1, y1), r)
    if round_end:
        pygame.draw.circle(surf, color, (x2, y2), r)


def draw_arrow_layer(
    screen: pygame.Surface,
    move: chess.Move | None,
    offset_x: int,
    rgba: tuple[int, int, int, int],
    flipped: bool = False,
    lateral_shift: float = 0.0,
):
    if move is None:
        return

    c1, r1 = square_to_grid(move.from_square, flipped)
    c2, r2 = square_to_grid(move.to_square, flipped)
    dc, dr = c2 - c1, r2 - r1
    if dc == 0 and dr == 0:
        return

    SS = 2
    sq_ss = SQ * SS
    overlay_ss = pygame.Surface((BOARD_SIZE * SS, BOARD_SIZE * SS), pygame.SRCALPHA)

    x1, y1 = (c1 + 0.5) * sq_ss, (r1 + 0.5) * sq_ss
    x2, y2 = (c2 + 0.5) * sq_ss, (r2 + 0.5) * sq_ss

    shaft_w = sq_ss * 0.145
    head_len = sq_ss * 0.36
    head_half_w = sq_ss * 0.22
    start_inset = sq_ss * 0.16
    end_inset = sq_ss * 0.09

    is_knight = (abs(dc) == 1 and abs(dr) == 2) or (abs(dc) == 2 and abs(dr) == 1)

    r, g, b, a = rgba
    fill_col = (r, g, b, a)
    shadow_col = (8, 10, 16, max(25, int(a * 0.22)))

    def render_pass(ox: float, oy: float, col: tuple[int, int, int, int], extra_w: float = 0.0):
        sw = shaft_w + extra_w
        hw = head_half_w + extra_w * 0.65

        if is_knight:
            if abs(dc) > abs(dr):
                elbow_x, elbow_y = x2, y1
            else:
                elbow_x, elbow_y = x1, y2

            d1x, d1y = elbow_x - x1, elbow_y - y1
            len1 = math.hypot(d1x, d1y)
            u1x, u1y = d1x / len1, d1y / len1
            sx = x1 + u1x * start_inset + ox
            sy = y1 + u1y * start_inset + oy
            ex_elb = elbow_x + ox
            ey_elb = elbow_y + oy

            d2x, d2y = x2 - elbow_x, y2 - elbow_y
            len2 = math.hypot(d2x, d2y)
            u2x, u2y = d2x / len2, d2y / len2
            p2x, p2y = -u2y, u2x

            tip_x = x2 - u2x * end_inset + ox
            tip_y = y2 - u2y * end_inset + oy
            neck_x = tip_x - u2x * head_len
            neck_y = tip_y - u2y * head_len

            _draw_arrow_segment(overlay_ss, (sx, sy), (ex_elb, ey_elb), sw, col, True, True)
            _draw_arrow_segment(overlay_ss, (ex_elb, ey_elb), (neck_x, neck_y), sw, col, True, False)

            head_pts = [
                (neck_x + p2x * hw, neck_y + p2y * hw),
                (tip_x, tip_y),
                (neck_x - p2x * hw, neck_y - p2y * hw),
            ]
            pygame.draw.polygon(overlay_ss, col, head_pts)
        else:
            dx, dy = x2 - x1, y2 - y1
            dist = math.hypot(dx, dy)
            ux, uy = dx / dist, dy / dist
            px, py = -uy, ux

            shift_x = px * (lateral_shift * SS)
            shift_y = py * (lateral_shift * SS)

            sx = x1 + ux * start_inset + ox + shift_x
            sy = y1 + uy * start_inset + oy + shift_y
            tip_x = x2 - ux * end_inset + ox + shift_x
            tip_y = y2 - uy * end_inset + oy + shift_y

            eff_head_len = min(head_len, math.hypot(tip_x - sx, tip_y - sy) * 0.45)
            neck_x = tip_x - ux * eff_head_len
            neck_y = tip_y - uy * eff_head_len

            _draw_arrow_segment(overlay_ss, (sx, sy), (neck_x, neck_y), sw, col, True, False)
            head_pts = [
                (neck_x + px * hw, neck_y + py * hw),
                (tip_x, tip_y),
                (neck_x - px * hw, neck_y - py * hw),
            ]
            pygame.draw.polygon(overlay_ss, col, head_pts)

    render_pass(3.0, 4.0, shadow_col, extra_w=2.0)
    render_pass(0.0, 0.0, fill_col, extra_w=0.0)

    smooth_overlay = pygame.transform.smoothscale(overlay_ss, (BOARD_SIZE, BOARD_SIZE))
    screen.blit(smooth_overlay, (offset_x, 0))


def draw_timeline_bar(screen: pygame.Surface, bar_rect: pygame.Rect, idx_move: int, total_plies: int, font_small: pygame.font.Font):
    pygame.draw.rect(screen, CARD_BG, bar_rect, border_radius=8)
    pygame.draw.rect(screen, CARD_BORDER, bar_rect, width=1, border_radius=8)

    if total_plies > 0:
        ratio = idx_move / total_plies
        fill_w = max(8, int(round((bar_rect.width - 6) * ratio)))
        fill_rect = pygame.Rect(bar_rect.x + 3, bar_rect.y + 3, fill_w, bar_rect.height - 6)
        pygame.draw.rect(screen, BTN_PRIMARY, fill_rect, border_radius=6)

    txt = f"Pozycja {idx_move}/{total_plies}  •  Kliknij pasek lub użyj strzałek ← / →"
    surf = font_small.render(txt, True, TEXT_MAIN)
    screen.blit(surf, surf.get_rect(center=bar_rect.center))


def draw_card(screen: pygame.Surface, rect: pygame.Rect, fill=CARD_BG, border=CARD_BORDER, alpha: int = 95):
    """Zmniejszona przezroczystość (alpha 95), aby tło (tapeta) było mocniej widoczne."""
    surf = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(surf, (*fill, alpha), (0, 0, rect.width, rect.height), border_radius=12)
    screen.blit(surf, rect.topleft)
    pygame.draw.rect(screen, border, rect, width=1, border_radius=12)


def draw_move_banner_and_opening(
    screen: pygame.Surface,
    x0: int,
    w_full: int,
    y_top: int,
    current: dict,
    opening_name: str,
    font_ui: pygame.font.Font,
    font_small: pygame.font.Font,
    font_tiny: pygame.font.Font,
):
    tag = current["move_tag"]
    col = TAG_COLORS.get(tag, ACCENT_BEST)
    san = current.get("last_san") or (current["last_move"].uci() if current.get("last_move") else "")

    if current["ply"] == 0:
        headline = "Pozycja startowa"
    elif tag == "Najlepszy":
        headline = f"{san} to najlepszy ruch"
    elif tag == "Genialny":
        headline = f"{san} to genialny ruch!"
    elif tag == "Poważny błąd":
        headline = f"{san} to poważny błąd"
    else:
        headline = f"{san} — {tag.lower()}" if san else tag

    banner_rect = pygame.Rect(x0, y_top, w_full, 42)
    draw_card(screen, banner_rect)

    circle_r = 12
    circle_cx = banner_rect.x + 22
    circle_cy = banner_rect.centery
    draw_tag_icon(screen, circle_cx, circle_cy, circle_r, tag if current["ply"] > 0 else "Najlepszy", font_tiny)

    h_surf = font_ui.render(headline[:38], True, col)
    screen.blit(h_surf, h_surf.get_rect(midleft=(circle_cx + 22, circle_cy)))

    op_rect = pygame.Rect(x0, y_top + 46, w_full, 28)
    draw_card(screen, op_rect)
    op_surf = font_small.render(opening_name[:62], True, TEXT_MUTED)
    screen.blit(op_surf, op_surf.get_rect(center=op_rect.center))


def draw_eval_graph_card(
    screen: pygame.Surface,
    rect: pygame.Rect,
    states: list[dict],
    idx_move: int,
):
    draw_card(screen, rect)
    inner = pygame.Rect(rect.x + 8, rect.y + 8, rect.width - 16, rect.height - 16)
    inner_surf = pygame.Surface((inner.width, inner.height), pygame.SRCALPHA)
    pygame.draw.rect(inner_surf, (20, 24, 33, 95), (0, 0, inner.width, inner.height), border_radius=8)
    screen.blit(inner_surf, inner.topleft)

    mid_y = inner.centery
    pygame.draw.line(screen, (72, 82, 102), (inner.x + 4, mid_y), (inner.right - 4, mid_y), width=1)

    n = len(states)
    if n <= 1:
        return

    raw_ratios = [st.get("eval_ratio", 0.5) for st in states]
    smooth_ratios = []
    for i in range(n):
        prev_r = raw_ratios[max(0, i - 1)]
        cur_r = raw_ratios[i]
        next_r = raw_ratios[min(n - 1, i + 1)]
        smooth_ratios.append(0.2 * prev_r + 0.6 * cur_r + 0.2 * next_r)

    pts = []
    for i, r_val in enumerate(smooth_ratios):
        x = inner.x + 4 + (inner.width - 8) * (i / (n - 1))
        rel = (r_val - 0.5) * 2.0
        y = mid_y - rel * ((inner.height - 12) * 0.5)
        pts.append((x, y))

    poly = [(inner.x + 4, mid_y)] + pts + [(inner.right - 4, mid_y)]
    pygame.draw.polygon(screen, (225, 229, 236), poly)
    pygame.draw.lines(screen, (244, 246, 250), False, pts, width=2)

    for i, st in enumerate(states[1:], start=1):
        t = st.get("move_tag")
        if t in ("Niedokładność", "Błąd", "Przeoczenie", "Poważny błąd"):
            dot_col = TAG_COLORS.get(t, ACCENT_ERR)
            pygame.draw.circle(screen, dot_col, (int(pts[i][0]), int(pts[i][1])), 4)

    cur_x = int(pts[idx_move][0])
    cur_y = int(pts[idx_move][1])
    pygame.draw.line(screen, (110, 195, 75), (cur_x, inner.y + 3), (cur_x, inner.bottom - 3), width=2)
    pygame.draw.circle(screen, (110, 195, 75), (cur_x, cur_y), 5)
    pygame.draw.circle(screen, (255, 255, 255), (cur_x, cur_y), 2)


def draw_accuracy_card(
    screen: pygame.Surface,
    rect: pygame.Rect,
    white_acc: float,
    black_acc: float,
    font_ui: pygame.font.Font,
    font_small: pygame.font.Font,
):
    draw_card(screen, rect)
    title = font_small.render("Accuracy", True, TEXT_MUTED)
    screen.blit(title, title.get_rect(center=(rect.centerx, rect.y + 13)))

    bar = pygame.Rect(rect.x + 12, rect.y + 26, rect.width - 24, 30)
    total_acc = max(1.0, white_acc + black_acc)
    w_part = int(round(bar.width * (white_acc / total_acc)))

    pygame.draw.rect(screen, (242, 244, 248), (bar.x, bar.y, w_part, bar.height), border_top_left_radius=6, border_bottom_left_radius=6)
    pygame.draw.rect(screen, (24, 26, 31), (bar.x + w_part, bar.y, bar.width - w_part, bar.height), border_top_right_radius=6, border_bottom_right_radius=6)
    pygame.draw.rect(screen, CARD_BORDER, bar, width=1, border_radius=6)

    w_txt = font_ui.render(f"{white_acc:.1f}%", True, (22, 24, 29))
    b_txt = font_ui.render(f"{black_acc:.1f}%", True, (242, 244, 248))
    screen.blit(w_txt, w_txt.get_rect(center=(bar.x + w_part // 2, bar.centery)))
    screen.blit(b_txt, b_txt.get_rect(center=(bar.x + w_part + (bar.width - w_part) // 2, bar.centery)))


def draw_counts_table_card(
    screen: pygame.Surface,
    rect: pygame.Rect,
    report: dict,
    font_small: pygame.font.Font,
    font_tiny: pygame.font.Font,
):
    draw_card(screen, rect)

    w_name = report["white_name"][:13]
    b_name = report["black_name"][:13]

    col_w_x = rect.x + 160
    col_sym_x = rect.x + 215
    col_b_x = rect.right - 65

    header_y = rect.y + 14
    w_hdr = font_small.render(w_name, True, TEXT_MAIN)
    b_hdr = font_small.render(b_name, True, TEXT_MAIN)
    screen.blit(w_hdr, w_hdr.get_rect(center=(col_w_x, header_y)))
    screen.blit(b_hdr, b_hdr.get_rect(center=(col_b_x, header_y)))

    row_h = 23
    start_y = rect.y + 30
    for idx_t, tag_name in enumerate(TAG_ORDER):
        ry = start_y + idx_t * row_h
        t_col = TAG_COLORS.get(tag_name, TEXT_MAIN)
        w_cnt = report["counts"][chess.WHITE][tag_name]
        b_cnt = report["counts"][chess.BLACK][tag_name]

        lbl_surf = font_small.render(tag_name, True, t_col)
        screen.blit(lbl_surf, lbl_surf.get_rect(midleft=(rect.x + 12, ry + row_h // 2)))

        w_surf = font_small.render(str(w_cnt), True, t_col if w_cnt > 0 else TEXT_MUTED)
        screen.blit(w_surf, w_surf.get_rect(center=(col_w_x, ry + row_h // 2)))

        draw_tag_icon(screen, col_sym_x, ry + row_h // 2, 9, tag_name, font_tiny)

        b_surf = font_small.render(str(b_cnt), True, t_col if b_cnt > 0 else TEXT_MUTED)
        screen.blit(b_surf, b_surf.get_rect(center=(col_b_x, ry + row_h // 2)))

    sep_y = start_y + len(TAG_ORDER) * row_h + 6
    pygame.draw.line(screen, CARD_BORDER, (rect.x + 12, sep_y), (rect.right - 12, sep_y), width=1)

    r_box_w, r_box_h = 74, 28
    w_box = pygame.Rect(col_w_x - r_box_w // 2, sep_y + 8, r_box_w, r_box_h)
    b_box = pygame.Rect(col_b_x - r_box_w // 2, sep_y + 8, r_box_w, r_box_h)
    pygame.draw.rect(screen, (42, 48, 64), w_box, border_radius=7)
    pygame.draw.rect(screen, (42, 48, 64), b_box, border_radius=7)

    lbl_gr = font_small.render("Szacunkowy ranking", True, TEXT_MUTED)
    screen.blit(lbl_gr, lbl_gr.get_rect(midleft=(rect.x + 12, w_box.centery)))

    w_r_surf = font_small.render(str(report.get("white_rating", 1500)), True, TEXT_MAIN)
    b_r_surf = font_small.render(str(report.get("black_rating", 1500)), True, TEXT_MAIN)
    screen.blit(w_r_surf, w_r_surf.get_rect(center=w_box.center))
    screen.blit(b_r_surf, b_r_surf.get_rect(center=b_box.center))


def _format_move_list(san_list: list[str]) -> str:
    if not san_list:
        return "Brak wykonanych ruchów."
    parts = []
    for i, san in enumerate(san_list):
        if i % 2 == 0:
            parts.append(f"{i // 2 + 1}.{san}")
        else:
            parts.append(san)
    return " ".join(parts)


def main():
    pygame.init()
    pygame.key.start_text_input()
    pygame.display.set_caption("Stockfish 19 • Pygame Analyzer & 2P Chess")
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    clock = pygame.time.Clock()

    font_piece = pygame.font.SysFont("Segoe UI Symbol", int(SQ * 0.72))
    font_ui = pygame.font.SysFont("Segoe UI", 16, bold=True)
    font_body = pygame.font.SysFont("Segoe UI", 15)
    font_small = pygame.font.SysFont("Segoe UI", 13)
    font_tiny = pygame.font.SysFont("Segoe UI", 10, bold=True)
    font_big = pygame.font.SysFont("Segoe UI", 21, bold=True)

    custom_bg, board_img, piece_imgs = load_custom_assets()
    fancy_bg = build_fancy_backdrop(custom_bg)
    
    analysis_flipped = False
    # Start with a valid empty position. The window must appear immediately;
    # engine analysis starts only after the user pastes a PGN and presses Analiza.
    empty_counts = {
        chess.WHITE: {name: 0 for name in TAG_ORDER},
        chess.BLACK: {name: 0 for name in TAG_ORDER},
    }
    states = [{
        "board": chess.Board(),
        "last_move": None,
        "last_san": "",
        "best_move": None,
        "eval_text": "0.00",
        "eval_ratio": 0.5,
        "move_tag": "Start",
        "move_symbol": "",
        "pawn_loss": 0.0,
        "win_drop": 0.0,
        "side_moving": None,
        "ply": 0,
        "engine_name": "Stockfish",
    }]
    report = {
        "white_name": "Białe",
        "black_name": "Czarne",
        "opening": "Wklej PGN, aby rozpocząć analizę",
        "counts": empty_counts,
        "white_acc": 0.0,
        "black_acc": 0.0,
        "white_rating": 0,
        "black_rating": 0,
    }
    idx_move = 0

    app_mode = "analysis"
    active_subtab = "summary"

    board_x = EVAL_BAR_W
    side_x = EVAL_BAR_W + BOARD_SIZE
    pad_x = 16
    w_full = SIDE_W - pad_x * 2
    x0 = side_x + pad_x

    timeline_rect = pygame.Rect(4, BOARD_SIZE + 6, EVAL_BAR_W + BOARD_SIZE - 8, 28)

    mode_two_btn = pygame.Rect(x0, 10, (w_full - 8) // 2, 34)
    mode_ana_btn = pygame.Rect(x0 + (w_full - 8) // 2 + 8, 10, (w_full - 8) // 2, 34)

    input_rect = pygame.Rect(x0, 50, w_full, 46)
    
    # Rozmieszczenie przycisków w rzędzie pod polem PGN (bezpieczne odległości, nic się nie nakłada)
    btn_w = (w_full - 24) // 4
    paste_btn = pygame.Rect(x0, 102, btn_w, 28)
    clear_btn = pygame.Rect(x0 + btn_w + 8, 102, btn_w, 28)
    analyze_btn = pygame.Rect(x0 + (btn_w + 8) * 2, 102, btn_w, 28)
    flip_ana_btn = pygame.Rect(x0 + (btn_w + 8) * 3, 102, btn_w, 28)

    status_mini_rect = pygame.Rect(x0, 136, w_full, 28)

    tab_summary_btn = pygame.Rect(x0, 170, (w_full - 8) // 2, 28)
    tab_move_btn = pygame.Rect(x0 + (w_full - 8) // 2 + 8, 170, (w_full - 8) // 2, 28)

    banner_y = 204

    graph_card = pygame.Rect(x0, 284, w_full, 96)
    acc_card = pygame.Rect(x0, 386, w_full, 62)
    table_card = pygame.Rect(x0, 454, w_full, 280)

    move_detail_card = pygame.Rect(x0, 284, w_full, 220)
    nav_card = pygame.Rect(x0, 512, w_full, 90)
    prev_btn = pygame.Rect(x0 + 12, 552, (w_full - 34) // 2, 36)
    next_btn = pygame.Rect(x0 + 22 + (w_full - 34) // 2, 552, (w_full - 34) // 2, 36)

    tp_status_card = pygame.Rect(x0, 50, w_full, 92)
    tp_ctrl_card = pygame.Rect(x0, 150, w_full, 86)
    tp_new_btn = pygame.Rect(x0 + 12, 192, 108, 34)
    tp_auto_btn = pygame.Rect(x0 + 128, 192, 118, 34)
    tp_flip_btn = pygame.Rect(x0 + 254, 192, 114, 34)
    tp_undo_btn = pygame.Rect(x0 + 376, 192, 80, 34)

    tp_moves_card = pygame.Rect(x0, 244, w_full, 316)

    tp_end_card = pygame.Rect(x0, 568, w_full, 166)
    tp_copy_pgn_btn = pygame.Rect(x0 + 14, 666, (w_full - 38) // 2, 42)
    tp_to_ana_btn = pygame.Rect(x0 + 24 + (w_full - 38) // 2, 666, (w_full - 38) // 2, 42)

    tp_board = chess.Board()
    tp_moves: list[chess.Move] = []
    tp_sans: list[str] = []
    tp_selected: chess.Square | None = None
    tp_targets: set[chess.Square] = set()
    tp_auto_flip = True
    tp_manual_flip = False
    tp_copied_flag = False
    tp_promo_piece = chess.QUEEN

    def tp_reset():
        nonlocal tp_board, tp_moves, tp_sans, tp_selected, tp_targets, tp_manual_flip, tp_copied_flag
        tp_board = chess.Board()
        tp_moves = []
        tp_sans = []
        tp_selected = None
        tp_targets = set()
        tp_manual_flip = False
        tp_copied_flag = False

    def tp_get_result_str(b: chess.Board) -> str:
        if b.is_checkmate():
            return "0-1" if b.turn == chess.WHITE else "1-0"
        if b.is_game_over():
            return "1/2-1/2"
        return "*"

    def tp_is_flipped() -> bool:
        if tp_auto_flip:
            return tp_board.turn == chess.BLACK
        return tp_manual_flip

    user_input = ""
    input_active = False
    status_msg = "Gotowe"
    status_is_error = False
    analyzing = False
    progress_val = 1.0

    lock = threading.Lock()
    result_holder = {"done": False, "error": None, "states": None, "report": None}

    def set_status(msg: str, is_error: bool = False, prog: float = 1.0):
        nonlocal status_msg, status_is_error, progress_val
        with lock:
            status_msg = msg
            status_is_error = is_error
            progress_val = max(0.0, min(1.0, prog))

    def paste_from_clipboard():
        nonlocal user_input, input_active
        pasted = get_clipboard_text()
        if pasted:
            user_input += pasted
            input_active = True
            set_status("Wklejono", False, 1.0)
        else:
            set_status("Pusty schowek", True, 1.0)

    def start_analysis(query_text: str, direct_pgn: str | None = None):
        nonlocal analyzing, app_mode, active_subtab
        nonlocal status_msg, status_is_error, progress_val
        app_mode = "analysis"
        active_subtab = "summary"
        with lock:
            if analyzing:
                return
            analyzing = True
            status_msg = "Analiza..."
            status_is_error = False
            progress_val = 0.0
            result_holder["done"] = False
            result_holder["error"] = None
            result_holder["states"] = None
            result_holder["report"] = None

        def worker():
            try:
                if direct_pgn is not None:
                    pgn_str = direct_pgn
                else:
                    pgn_str, _ = resolve_pgn_from_input(query_text)

                def on_progress(cur, total, msg):
                    ratio = (cur / total) if total > 0 else 1.0
                    set_status(msg, False, ratio)

                new_states, new_report = analyze_pgn_states(pgn_str, depth=ANALYSIS_DEPTH, progress_cb=on_progress)
                with lock:
                    result_holder["states"] = new_states
                    result_holder["report"] = new_report
                    result_holder["done"] = True
            except Exception as exc:
                with lock:
                    result_holder["error"] = str(exc)
                    result_holder["done"] = True

        threading.Thread(target=worker, daemon=True).start()

    running = True
    elapsed_s = 0.0
    try:
        while running:
            dt = clock.tick(30) / 1000.0
            elapsed_s += dt

            with lock:
                if result_holder["done"]:
                    analyzing = False
                    result_holder["done"] = False
                    if result_holder["error"]:
                        status_is_error = True
                        status_msg = str(result_holder["error"])[:22]
                    else:
                        status_is_error = False
                        states = result_holder["states"]
                        report = result_holder["report"]
                        idx_move = 0
                        status_msg = "Gotowe"
                cur_analyzing = analyzing
                cur_status_msg = status_msg
                cur_status_err = status_is_error
                cur_progress = progress_val

            is_game_over_2p = tp_board.is_game_over()
            cur_flipped = tp_is_flipped() if app_mode == "two_player" else analysis_flipped

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mx_p, my_p = event.pos

                    if mode_two_btn.collidepoint(event.pos):
                        app_mode = "two_player"
                        input_active = False
                    elif mode_ana_btn.collidepoint(event.pos):
                        app_mode = "analysis"
                    elif app_mode == "two_player":
                        board_rect = pygame.Rect(board_x, 0, BOARD_SIZE, BOARD_SIZE)
                        if tp_new_btn.collidepoint(event.pos):
                            tp_reset()
                        elif tp_auto_btn.collidepoint(event.pos):
                            tp_auto_flip = not tp_auto_flip
                            if not tp_auto_flip:
                                tp_manual_flip = (tp_board.turn == chess.BLACK)
                        elif tp_flip_btn.collidepoint(event.pos):
                            tp_auto_flip = False
                            tp_manual_flip = not tp_manual_flip
                        elif tp_undo_btn.collidepoint(event.pos) and tp_moves:
                            tp_board.pop()
                            tp_moves.pop()
                            tp_sans.pop()
                            tp_selected = None
                            tp_targets = set()
                            tp_copied_flag = False
                        elif is_game_over_2p and tp_copy_pgn_btn.collidepoint(event.pos):
                            pgn_out = build_pgn_from_moves(tp_moves, tp_get_result_str(tp_board))
                            user_input = pgn_out
                            tp_copied_flag = set_clipboard_text(pgn_out)
                        elif is_game_over_2p and tp_to_ana_btn.collidepoint(event.pos):
                            pgn_out = build_pgn_from_moves(tp_moves, tp_get_result_str(tp_board))
                            user_input = pgn_out
                            start_analysis(pgn_out, direct_pgn=pgn_out)
                        elif board_rect.collidepoint(event.pos) and not is_game_over_2p:
                            c_idx = (mx_p - board_x) // SQ
                            r_idx = my_p // SQ
                            clicked_sq = grid_to_square(c_idx, r_idx, cur_flipped)
                            piece_at_sq = tp_board.piece_at(clicked_sq)

                            if tp_selected is not None and clicked_sq in tp_targets:
                                moving_p = tp_board.piece_at(tp_selected)
                                is_promo = (
                                    moving_p is not None
                                    and moving_p.piece_type == chess.PAWN
                                    and chess.square_rank(clicked_sq) in (0, 7)
                                )
                                mv = chess.Move(
                                    tp_selected,
                                    clicked_sq,
                                    promotion=tp_promo_piece if is_promo else None,
                                )
                                if mv in tp_board.legal_moves:
                                    tp_sans.append(tp_board.san(mv))
                                    tp_board.push(mv)
                                    tp_moves.append(mv)
                                tp_selected = None
                                tp_targets = set()
                            elif piece_at_sq is not None and piece_at_sq.color == tp_board.turn:
                                tp_selected = clicked_sq
                                tp_targets = {m.to_square for m in tp_board.legal_moves if m.from_square == clicked_sq}
                            else:
                                tp_selected = None
                                tp_targets = set()
                    else:
                        input_active = input_rect.collidepoint(event.pos)
                        if paste_btn.collidepoint(event.pos):
                            paste_from_clipboard()
                        elif clear_btn.collidepoint(event.pos):
                            user_input = ""
                            input_active = True
                            set_status("Wyczyszczono", False, 1.0)
                        elif analyze_btn.collidepoint(event.pos):
                            start_analysis(user_input)
                        elif flip_ana_btn.collidepoint(event.pos):
                            analysis_flipped = not analysis_flipped
                        elif tab_summary_btn.collidepoint(event.pos):
                            active_subtab = "summary"
                        elif tab_move_btn.collidepoint(event.pos):
                            active_subtab = "move"
                        elif active_subtab == "summary" and graph_card.collidepoint(event.pos) and len(states) > 1:
                            inner_x0 = graph_card.x + 12
                            inner_w = max(1, graph_card.width - 24)
                            rel = max(0.0, min(1.0, (event.pos[0] - inner_x0) / inner_w))
                            idx_move = int(round(rel * (len(states) - 1)))
                        elif active_subtab == "move" and prev_btn.collidepoint(event.pos):
                            idx_move = max(0, idx_move - 1)
                        elif active_subtab == "move" and next_btn.collidepoint(event.pos):
                            idx_move = min(len(states) - 1, idx_move + 1)
                        elif timeline_rect.collidepoint(event.pos) and len(states) > 1:
                            rel_x = max(0.0, min(1.0, (event.pos[0] - timeline_rect.x) / timeline_rect.width))
                            idx_move = int(round(rel_x * (len(states) - 1)))

                elif event.type == pygame.KEYDOWN:
                    if app_mode == "two_player":
                        if event.key == pygame.K_q:
                            tp_promo_piece = chess.QUEEN
                        elif event.key == pygame.K_r:
                            tp_promo_piece = chess.ROOK
                        elif event.key == pygame.K_b:
                            tp_promo_piece = chess.BISHOP
                        elif event.key == pygame.K_n:
                            tp_promo_piece = chess.KNIGHT
                    else:
                        if event.key == pygame.K_RETURN and input_active:
                            start_analysis(user_input)
                        elif event.key == pygame.K_v and (event.mod & pygame.KMOD_CTRL):
                            paste_from_clipboard()
                        elif event.key == pygame.K_BACKSPACE and input_active:
                            user_input = user_input[:-1]
                        elif not input_active:
                            if event.key == pygame.K_RIGHT:
                                idx_move = min(len(states) - 1, idx_move + 1)
                            elif event.key == pygame.K_LEFT:
                                idx_move = max(0, idx_move - 1)
                elif event.type == pygame.TEXTINPUT and input_active and app_mode == "analysis":
                    user_input += event.text

            screen.blit(fancy_bg, (0, 0))
            mouse_pos = pygame.mouse.get_pos()

            if app_mode == "two_player":
                last_mv_2p = tp_moves[-1] if tp_moves else None
                ratio_2p = 0.5
                eval_txt_2p = "0.00"
                if tp_board.is_checkmate():
                    ratio_2p = 0.0 if tp_board.turn == chess.WHITE else 1.0
                    eval_txt_2p = "0-1" if tp_board.turn == chess.WHITE else "1-0"

                draw_eval_bar(screen, ratio_2p, eval_txt_2p, cur_flipped, font_tiny)
                draw_board_layer(screen, board_img, board_x)
                draw_last_move_highlight(screen, last_mv_2p, board_x, cur_flipped)
                draw_legal_move_highlights(screen, tp_board, tp_selected, tp_targets, board_x, cur_flipped)
                draw_pieces_layer(screen, tp_board, piece_imgs, board_x, cur_flipped, font_piece)
                draw_arrow_layer(screen, last_mv_2p, board_x, (72, 196, 96, 195), cur_flipped)

                tl_2p_rect = pygame.Rect(4, BOARD_SIZE + 6, EVAL_BAR_W + BOARD_SIZE - 8, 28)
                pygame.draw.rect(screen, CARD_BG, tl_2p_rect, border_radius=8)
                pygame.draw.rect(screen, CARD_BORDER, tl_2p_rect, width=1, border_radius=8)
                turn_txt = "Ruch Białych" if tp_board.turn == chess.WHITE else "Ruch Czarnych"
                if is_game_over_2p:
                    turn_txt = f"Koniec partii ({tp_get_result_str(tp_board)})"
                promo_lbl = {chess.QUEEN: "H", chess.ROOK: "W", chess.BISHOP: "G", chess.KNIGHT: "S"}[tp_promo_piece]
                tl_surf = font_small.render(f"{turn_txt}  •  Ruchów: {len(tp_moves)}  •  Promocja: {promo_lbl} (Q/R/B/N)", True, TEXT_MAIN)
                screen.blit(tl_surf, tl_surf.get_rect(center=tl_2p_rect.center))
            else:
                current = states[idx_move]
                tag = current["move_tag"]
                tag_col = TAG_COLORS.get(tag, TEXT_MAIN)
                last_arrow_col = LAST_MOVE_ARROW_RGBA.get(tag, (72, 196, 96, 195))

                draw_eval_bar(screen, current["eval_ratio"], current["eval_text"], False, font_tiny)
                draw_board_layer(screen, board_img, board_x)
                draw_last_move_highlight(screen, current["last_move"], board_x, analysis_flipped)
                draw_pieces_layer(screen, current["board"], piece_imgs, board_x, analysis_flipped, font_piece)

                if tag == "Genialny":
                    draw_brilliant_animation(screen, current["last_move"], board_x, elapsed_s, analysis_flipped)
                elif tag == "Poważny błąd":
                    draw_blunder_animation(screen, current["last_move"], board_x, elapsed_s, analysis_flipped)

                same_line = (
                    current["last_move"] is not None
                    and current["best_move"] is not None
                    and current["last_move"] == current["best_move"]
                )
                draw_arrow_layer(
                    screen,
                    current["last_move"],
                    board_x,
                    last_arrow_col,
                    analysis_flipped,
                    lateral_shift=-5.0 if same_line else 0.0,
                )
                draw_arrow_layer(
                    screen,
                    current["best_move"],
                    board_x,
                    (55, 145, 245, 190),
                    analysis_flipped,
                    lateral_shift=5.0 if same_line else 0.0,
                )
                draw_move_piece_badge(screen, current["last_move"], board_x, tag, elapsed_s, analysis_flipped, font_tiny)
                draw_timeline_bar(screen, timeline_rect, idx_move, len(states) - 1, font_small)

            panel_surf = pygame.Surface((SIDE_W, WIN_H), pygame.SRCALPHA)
            pygame.draw.rect(panel_surf, (*BG_PANEL, 65), (0, 0, SIDE_W, WIN_H))
            screen.blit(panel_surf, (side_x, 0))
            pygame.draw.line(screen, (84, 108, 150), (side_x, 0), (side_x, WIN_H), width=2)

            for m_btn, m_lbl, m_key in [
                (mode_two_btn, "Gra w dwójkę", "two_player"),
                (mode_ana_btn, "Analiza", "analysis"),
            ]:
                sel = app_mode == m_key
                m_col = BTN_PRIMARY if sel else (BTN_SEC_HOVER if m_btn.collidepoint(mouse_pos) else BTN_SEC)
                pygame.draw.rect(screen, m_col, m_btn, border_radius=8)
                s_m = font_ui.render(m_lbl, True, TEXT_MAIN)
                screen.blit(s_m, s_m.get_rect(center=m_btn.center))

            if app_mode == "two_player":
                draw_card(screen, tp_status_card)
                if tp_board.is_checkmate():
                    winner = "Czarne wygrywają przez mata!" if tp_board.turn == chess.WHITE else "Białe wygrywają przez mata!"
                    st_head = winner
                    st_head_col = ACCENT_EVAL
                elif tp_board.is_stalemate():
                    st_head = "Remis przez pat"
                    st_head_col = ACCENT_WARN
                elif tp_board.is_insufficient_material():
                    st_head = "Remis — brak materiału"
                    st_head_col = ACCENT_WARN
                elif tp_board.can_claim_threefold_repetition() or tp_board.is_fivefold_repetition():
                    st_head = "Remis — powtórzenie pozycji"
                    st_head_col = ACCENT_WARN
                else:
                    st_head = "Kolej Białych" if tp_board.turn == chess.WHITE else "Kolej Czarnych"
                    st_head_col = TEXT_MAIN

                screen.blit(font_ui.render(st_head, True, st_head_col), (tp_status_card.x + 14, tp_status_card.y + 12))
                chk_txt = "Szach!" if tp_board.is_check() else "Plansza obraca się po każdym ruchu"
                chk_col = ACCENT_ERR if tp_board.is_check() else TEXT_MUTED
                screen.blit(font_small.render(chk_txt, True, chk_col), (tp_status_card.x + 14, tp_status_card.y + 38))
                last_s = tp_sans[-1] if tp_sans else "—"
                screen.blit(font_small.render(f"Ostatni ruch: {last_s}", True, ACCENT_BEST), (tp_status_card.x + 14, tp_status_card.y + 62))

                draw_card(screen, tp_ctrl_card)
                screen.blit(font_small.render("Sterowanie partią:", True, TEXT_MUTED), (tp_ctrl_card.x + 12, tp_ctrl_card.y + 10))

                auto_lbl = "Obrót: AUTO" if tp_auto_flip else "Obrót: RĘCZ"
                for b_r, b_txt in [
                    (tp_new_btn, "Nowa gra"),
                    (tp_auto_btn, auto_lbl),
                    (tp_flip_btn, "Obróć teraz"),
                    (tp_undo_btn, "Cofnij"),
                ]:
                    b_col = BTN_SEC_HOVER if b_r.collidepoint(mouse_pos) else BTN_SEC
                    pygame.draw.rect(screen, b_col, b_r, border_radius=7)
                    pygame.draw.rect(screen, CARD_BORDER, b_r, width=1, border_radius=7)
                    t_b = font_small.render(b_txt, True, TEXT_MAIN)
                    screen.blit(t_b, t_b.get_rect(center=b_r.center))

                draw_card(screen, tp_moves_card)
                screen.blit(font_ui.render("Zapis ruchów", True, TEXT_MAIN), (tp_moves_card.x + 14, tp_moves_card.y + 12))

                moves_line = _format_move_list(tp_sans)
                wrapped = []
                line_buf = ""
                for tok in moves_line.split(" "):
                    cand = (line_buf + " " + tok).strip()
                    if len(cand) <= 52:
                        line_buf = cand
                    else:
                        wrapped.append(line_buf)
                        line_buf = tok
                if line_buf:
                    wrapped.append(line_buf)

                max_lines = 10
                shown_lines = wrapped[-max_lines:]
                for idx_l, wl in enumerate(shown_lines):
                    screen.blit(font_body.render(wl, True, TEXT_MAIN), (tp_moves_card.x + 14, tp_moves_card.y + 44 + idx_l * 24))

                draw_card(screen, tp_end_card)
                if is_game_over_2p:
                    screen.blit(font_ui.render(f"Partia zakończona ({tp_get_result_str(tp_board)})", True, ACCENT_EVAL), (tp_end_card.x + 14, tp_end_card.y + 12))
                    info_copy = "Skopiowano PGN do schowka!" if tp_copied_flag else "Skopiuj PGN lub przejdź do Analizy."
                    screen.blit(font_small.render(info_copy, True, ACCENT_WARN if tp_copied_flag else TEXT_MUTED), (tp_end_card.x + 14, tp_end_card.y + 36))

                    c_col = BTN_SEC_HOVER if tp_copy_pgn_btn.collidepoint(mouse_pos) else BTN_SEC
                    a_col = BTN_SUCCESS_HOVER if tp_to_ana_btn.collidepoint(mouse_pos) else BTN_SUCCESS
                    pygame.draw.rect(screen, c_col, tp_copy_pgn_btn, border_radius=8)
                    pygame.draw.rect(screen, a_col, tp_to_ana_btn, border_radius=8)
                    s_c = font_ui.render("Kopiuj PGN", True, TEXT_MAIN)
                    s_a = font_ui.render("Analiza", True, TEXT_MAIN)
                    screen.blit(s_c, s_c.get_rect(center=tp_copy_pgn_btn.center))
                    screen.blit(s_a, s_a.get_rect(center=tp_to_ana_btn.center))
                else:
                    screen.blit(font_ui.render("Po zakończeniu partii", True, TEXT_MAIN), (tp_end_card.x + 14, tp_end_card.y + 14))
                    screen.blit(font_small.render("Gdy gra się skończy, pojawią się tu przyciski", True, TEXT_MUTED), (tp_end_card.x + 14, tp_end_card.y + 42))
                    screen.blit(font_small.render("Kopiuj PGN oraz Analiza.", True, TEXT_MUTED), (tp_end_card.x + 14, tp_end_card.y + 62))
            else:
                in_border = INPUT_BORDER_ACTIVE if input_active else CARD_BORDER
                draw_card(screen, input_rect, fill=INPUT_ACTIVE if input_active else INPUT_BG, border=in_border)

                clean_preview = " ".join(user_input.split())
                display_txt = clean_preview if clean_preview else "Wklej PGN (Ctrl+V lub Wklej) i kliknij Analizuj..."
                txt_col = TEXT_MAIN if clean_preview else TEXT_MUTED
                line1 = display_txt[:60]
                line2 = display_txt[60:120]
                screen.blit(font_small.render(line1, True, txt_col), (input_rect.x + 10, input_rect.y + 7))
                if line2:
                    screen.blit(font_small.render(line2, True, txt_col), (input_rect.x + 10, input_rect.y + 25))

                # Rysowanie przycisków akcji
                for btn_r, lbl, is_prim in [
                    (paste_btn, "Wklej", False),
                    (clear_btn, "Wyczyść", False),
                    (analyze_btn, "Analiza" if not cur_analyzing else "Czekaj", True),
                ]:
                    col = BTN_PRIMARY_HOVER if (is_prim and analyze_btn.collidepoint(mouse_pos)) else (BTN_SEC_HOVER if btn_r.collidepoint(mouse_pos) else (BTN_PRIMARY if is_prim else BTN_SEC))
                    pygame.draw.rect(screen, col, btn_r, border_radius=7)
                    s_lbl = font_small.render(lbl, True, TEXT_MAIN)
                    screen.blit(s_lbl, s_lbl.get_rect(center=btn_r.center))

                # Przycisk obracania planszy w trybie Analizy
                f_col = BTN_SEC_HOVER if flip_ana_btn.collidepoint(mouse_pos) else BTN_SEC
                pygame.draw.rect(screen, f_col, flip_ana_btn, border_radius=7)
                s_flip = font_tiny.render("Obróć" if not analysis_flipped else "Obróć(cz)", True, TEXT_MAIN)
                screen.blit(s_flip, s_flip.get_rect(center=flip_ana_btn.center))

                # Pasek postępu analizy
                prog_rect = status_mini_rect
                draw_card(screen, prog_rect)
                if cur_analyzing:
                    fill_w = int(prog_rect.width * cur_progress)
                    if fill_w > 0:
                        fill_bar = pygame.Rect(prog_rect.x, prog_rect.y, fill_w, prog_rect.height)
                        pygame.draw.rect(screen, (38, 120, 200, 160), fill_bar, border_radius=8)
                st_col = ACCENT_ERR if cur_status_err else ACCENT_WARN
                st_surf = font_tiny.render(cur_status_msg[:38], True, st_col)
                screen.blit(st_surf, st_surf.get_rect(center=prog_rect.center))

                for t_btn, t_lbl, t_key in [
                    (tab_summary_btn, "Raport i wykres", "summary"),
                    (tab_move_btn, "Szczegóły ruchu", "move"),
                ]:
                    is_sel = active_subtab == t_key
                    t_col = BTN_PRIMARY if is_sel else (BTN_SEC_HOVER if t_btn.collidepoint(mouse_pos) else BTN_SEC)
                    pygame.draw.rect(screen, t_col, t_btn, border_radius=7)
                    t_surf = font_small.render(t_lbl, True, TEXT_MAIN)
                    screen.blit(t_surf, t_surf.get_rect(center=t_btn.center))

                draw_move_banner_and_opening(screen, x0, w_full, banner_y, current, report["opening"], font_ui, font_small, font_tiny)

                if active_subtab == "summary":
                    draw_eval_graph_card(screen, graph_card, states, idx_move)
                    draw_accuracy_card(screen, acc_card, report["white_acc"], report["black_acc"], font_ui, font_small)
                    draw_counts_table_card(screen, table_card, report, font_small, font_tiny)
                else:
                    draw_card(screen, move_detail_card)
                    mx = move_detail_card.x + 14
                    my = move_detail_card.y + 14

                    screen.blit(font_body.render(f"Ruch: {current['ply']} / {len(states) - 1}", True, TEXT_MAIN), (mx, my))
                    screen.blit(font_big.render(f"Ocena: {current['eval_text']}", True, ACCENT_EVAL), (mx + 180, my - 4))

                    my += 36
                    loss_str = f"  (-{current['pawn_loss']:.2f} pkt)" if current["ply"] > 0 and current["pawn_loss"] >= 0.01 else ""
                    sym_str = f" [{current['move_symbol']}]" if current["move_symbol"] else ""
                    screen.blit(font_ui.render(f"Klasyfikacja: {tag}{sym_str}{loss_str}", True, tag_col), (mx, my))

                    my += 36
                    last_uci = current["last_move"].uci() if current["last_move"] else "-"
                    best_uci = current["best_move"].uci() if current["best_move"] else "-"
                    screen.blit(font_body.render(f"Ostatni ruch: {last_uci}", True, tag_col), (mx, my))
                    my += 28
                    screen.blit(font_body.render(f"Najlepszy ruch: {best_uci}", True, ACCENT_BEST), (mx, my))
                    my += 36
                    screen.blit(font_small.render("Kliknij poza pole PGN, by używać strzałek ← / →.", True, TEXT_MUTED), (mx, my))

                    draw_card(screen, nav_card)
                    screen.blit(font_small.render("Przewijanie ruchów:", True, TEXT_MUTED), (nav_card.x + 12, nav_card.y + 10))
                    p_c = BTN_SEC_HOVER if prev_btn.collidepoint(mouse_pos) else BTN_SEC
                    n_c = BTN_SEC_HOVER if next_btn.collidepoint(mouse_pos) else BTN_SEC
                    pygame.draw.rect(screen, p_c, prev_btn, border_radius=8)
                    pygame.draw.rect(screen, n_c, next_btn, border_radius=8)
                    screen.blit(font_small.render("< Poprzedni", True, TEXT_MAIN), font_small.render("< Poprzedni", True, TEXT_MAIN).get_rect(center=prev_btn.center))
                    screen.blit(font_small.render("Następny >", True, TEXT_MAIN), font_small.render("Następny >", True, TEXT_MAIN).get_rect(center=next_btn.center))

            pygame.display.flip()
    except KeyboardInterrupt:
        pass
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
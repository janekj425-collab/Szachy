import asyncio
import math
import random
import sys
import pygame

BOARD_SIZE = 640
PANEL_HEIGHT = 96
WIDTH = BOARD_SIZE
HEIGHT = BOARD_SIZE + PANEL_HEIGHT
SQ_SIZE = BOARD_SIZE // 8
FPS = 60

LIGHT_SQ = (238, 214, 177)
DARK_SQ = (181, 136, 99)
BG_PANEL = (24, 26, 32)
TEXT_MAIN = (240, 242, 245)
TEXT_MUTED = (165, 172, 185)

SELECT_COLOR = (90, 185, 255)
MOVE_DOT_COLOR = (34, 197, 94)
CAPTURE_COLOR = (239, 68, 68)
LAST_MOVE_COLOR = (246, 224, 94)
CHECK_COLOR = (220, 38, 38)
GOLD = (250, 204, 21)

WHITE = "w"
BLACK = "b"


class Particle:
    def __init__(self, x, y, color, speed_range=(60, 260), size_range=(3, 7), life=1.4):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(*speed_range)
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 40
        self.color = color
        self.size = random.uniform(*size_range)
        self.life = life
        self.max_life = life
        self.gravity = 240

    def update(self, dt):
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surface, offset_x=0, offset_y=0):
        if self.life <= 0:
            return
        alpha = max(0, min(255, int(255 * (self.life / self.max_life))))
        s = pygame.Surface((int(self.size * 2) + 2, int(self.size * 2) + 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, alpha), (int(self.size) + 1, int(self.size) + 1), int(self.size))
        surface.blit(s, (self.x + offset_x - self.size, self.y + offset_y - self.size))


class Shockwave:
    def __init__(self, x, y, color, max_radius=420, speed=360):
        self.x = x
        self.y = y
        self.radius = 12
        self.max_radius = max_radius
        self.speed = speed
        self.color = color
        self.alpha = 220

    def update(self, dt):
        self.radius += self.speed * dt
        progress = min(1.0, self.radius / self.max_radius)
        self.alpha = int(220 * (1.0 - progress))

    def draw(self, surface, offset_x=0, offset_y=0):
        if self.alpha <= 0:
            return
        size = int(self.radius * 2) + 12
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        center = size // 2
        pygame.draw.circle(s, (*self.color, self.alpha), (center, center), int(self.radius), width=5)
        surface.blit(s, (self.x + offset_x - center, self.y + offset_y - center))


class ChessGame:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Szachy Pygame — Ruchy, Bicia, Szach i Animacja Mata")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font_title = pygame.font.SysFont("segoeui, arial, dejavusans", 22, bold=True)
        self.font_sub = pygame.font.SysFont("segoeui, arial, dejavusans", 15)
        self.font_coord = pygame.font.SysFont("segoeui, arial, dejavusans", 12, bold=True)
        self.font_mate = pygame.font.SysFont("segoeui, arial, dejavusans", 48, bold=True)
        self.font_mate_sub = pygame.font.SysFont("segoeui, arial, dejavusans", 20, bold=True)
        self.reset_game()

    def reset_game(self):
        self.board = self.create_starting_board()
        self.turn = WHITE
        self.selected = None
        self.legal_moves = []
        self.last_move = None
        self.en_passant = None
        self.castling_rights = {
            "wK": True,
            "wQ": True,
            "bK": True,
            "bQ": True,
        }
        self.in_check = False
        self.check_king_pos = None
        self.game_over = None
        self.winner = None
        self.mate_time = 0.0
        self.particles = []
        self.shockwaves = []
        self.spawn_timer = 0.0
        self.update_status()

    @staticmethod
    def create_starting_board():
        back_rank = ["R", "N", "B", "Q", "K", "B", "N", "R"]
        board = [[None for _ in range(8)] for _ in range(8)]
        for c, p in enumerate(back_rank):
            board[0][c] = BLACK + p
            board[7][c] = WHITE + p
        for c in range(8):
            board[1][c] = BLACK + "P"
            board[6][c] = WHITE + "P"
        return board

    @staticmethod
    def in_bounds(r, c):
        return 0 <= r < 8 and 0 <= c < 8

    def find_king(self, board, color):
        target = color + "K"
        for r in range(8):
            for c in range(8):
                if board[r][c] == target:
                    return (r, c)
        return None

    def is_square_attacked(self, board, target_r, target_c, attacker_color):
        pawn_dir = 1 if attacker_color == BLACK else -1
        for dc in (-1, 1):
            pr, pc = target_r - pawn_dir, target_c - dc
            if self.in_bounds(pr, pc) and board[pr][pc] == attacker_color + "P":
                return True

        knight_offsets = [
            (-2, -1), (-2, 1), (-1, -2), (-1, 2),
            (1, -2), (1, 2), (2, -1), (2, 1),
        ]
        for dr, dc in knight_offsets:
            nr, nc = target_r + dr, target_c + dc
            if self.in_bounds(nr, nc) and board[nr][nc] == attacker_color + "N":
                return True

        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                kr, kc = target_r + dr, target_c + dc
                if self.in_bounds(kr, kc) and board[kr][kc] == attacker_color + "K":
                    return True

        straight_dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        for dr, dc in straight_dirs:
            r, c = target_r + dr, target_c + dc
            while self.in_bounds(r, c):
                piece = board[r][c]
                if piece is not None:
                    if piece[0] == attacker_color and piece[1] in ("R", "Q"):
                        return True
                    break
                r += dr
                c += dc

        diag_dirs = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
        for dr, dc in diag_dirs:
            r, c = target_r + dr, target_c + dc
            while self.in_bounds(r, c):
                piece = board[r][c]
                if piece is not None:
                    if piece[0] == attacker_color and piece[1] in ("B", "Q"):
                        return True
                    break
                r += dr
                c += dc

        return False

    def generate_pseudo_legal_moves(self, board, r, c, en_passant, castling_rights):
        piece = board[r][c]
        if not piece:
            return []
        color, ptype = piece[0], piece[1]
        enemy = BLACK if color == WHITE else WHITE
        moves = []

        def add_move(tr, tc, capture=False, ep=False, castle=None):
            moves.append({"to": (tr, tc), "capture": capture, "ep": ep, "castle": castle})

        if ptype == "P":
            direction = -1 if color == WHITE else 1
            start_row = 6 if color == WHITE else 1
            nr = r + direction
            if self.in_bounds(nr, c) and board[nr][c] is None:
                add_move(nr, c)
                nr2 = r + 2 * direction
                if r == start_row and board[nr2][c] is None:
                    add_move(nr2, c)
            for dc in (-1, 1):
                nc = c + dc
                if self.in_bounds(nr, nc):
                    target = board[nr][nc]
                    if target is not None and target[0] == enemy:
                        add_move(nr, nc, capture=True)
                    elif en_passant == (nr, nc):
                        add_move(nr, nc, capture=True, ep=True)

        elif ptype == "N":
            for dr, dc in [
                (-2, -1), (-2, 1), (-1, -2), (-1, 2),
                (1, -2), (1, 2), (2, -1), (2, 1),
            ]:
                nr, nc = r + dr, c + dc
                if self.in_bounds(nr, nc):
                    target = board[nr][nc]
                    if target is None:
                        add_move(nr, nc)
                    elif target[0] == enemy:
                        add_move(nr, nc, capture=True)

        elif ptype in ("R", "B", "Q"):
            dirs = []
            if ptype in ("R", "Q"):
                dirs.extend([(-1, 0), (1, 0), (0, -1), (0, 1)])
            if ptype in ("B", "Q"):
                dirs.extend([(-1, -1), (-1, 1), (1, -1), (1, 1)])
            for dr, dc in dirs:
                nr, nc = r + dr, c + dc
                while self.in_bounds(nr, nc):
                    target = board[nr][nc]
                    if target is None:
                        add_move(nr, nc)
                    else:
                        if target[0] == enemy:
                            add_move(nr, nc, capture=True)
                        break
                    nr += dr
                    nc += dc

        elif ptype == "K":
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if self.in_bounds(nr, nc):
                        target = board[nr][nc]
                        if target is None:
                            add_move(nr, nc)
                        elif target[0] == enemy:
                            add_move(nr, nc, capture=True)

            home_row = 7 if color == WHITE else 0
            if r == home_row and c == 4 and not self.is_square_attacked(board, r, c, enemy):
                if castling_rights.get(color + "K"):
                    if (
                        board[home_row][5] is None
                        and board[home_row][6] is None
                        and board[home_row][7] == color + "R"
                        and not self.is_square_attacked(board, home_row, 5, enemy)
                        and not self.is_square_attacked(board, home_row, 6, enemy)
                    ):
                        add_move(home_row, 6, castle="K")
                if castling_rights.get(color + "Q"):
                    if (
                        board[home_row][3] is None
                        and board[home_row][2] is None
                        and board[home_row][1] is None
                        and board[home_row][0] == color + "R"
                        and not self.is_square_attacked(board, home_row, 3, enemy)
                        and not self.is_square_attacked(board, home_row, 2, enemy)
                    ):
                        add_move(home_row, 2, castle="Q")

        return moves

    def simulate_move(self, board, fr, fc, move, en_passant, castling_rights):
        new_board = [row[:] for row in board]
        new_castling = dict(castling_rights)
        new_ep = None

        piece = new_board[fr][fc]
        color, ptype = piece[0], piece[1]
        tr, tc = move["to"]

        new_board[fr][fc] = None

        if move.get("ep"):
            cap_row = fr
            new_board[cap_row][tc] = None

        if move.get("castle") == "K":
            new_board[tr][5] = new_board[tr][7]
            new_board[tr][7] = None
        elif move.get("castle") == "Q":
            new_board[tr][3] = new_board[tr][0]
            new_board[tr][0] = None

        if ptype == "P" and (tr == 0 or tr == 7):
            new_board[tr][tc] = color + "Q"
        else:
            new_board[tr][tc] = piece

        if ptype == "P" and abs(tr - fr) == 2:
            new_ep = ((fr + tr) // 2, fc)

        if ptype == "K":
            new_castling[color + "K"] = False
            new_castling[color + "Q"] = False
        elif ptype == "R":
            if color == WHITE and fr == 7 and fc == 7:
                new_castling["wK"] = False
            elif color == WHITE and fr == 7 and fc == 0:
                new_castling["wQ"] = False
            elif color == BLACK and fr == 0 and fc == 7:
                new_castling["bK"] = False
            elif color == BLACK and fr == 0 and fc == 0:
                new_castling["bQ"] = False

        if tr == 0 and tc == 0:
            new_castling["bQ"] = False
        elif tr == 0 and tc == 7:
            new_castling["bK"] = False
        elif tr == 7 and tc == 0:
            new_castling["wQ"] = False
        elif tr == 7 and tc == 7:
            new_castling["wK"] = False

        return new_board, new_ep, new_castling

    def get_legal_moves_for_square(self, r, c):
        piece = self.board[r][c]
        if not piece or piece[0] != self.turn:
            return []
        color = piece[0]
        enemy = BLACK if color == WHITE else WHITE
        pseudo = self.generate_pseudo_legal_moves(
            self.board, r, c, self.en_passant, self.castling_rights
        )
        legal = []
        for mv in pseudo:
            sim_board, _, _ = self.simulate_move(
                self.board, r, c, mv, self.en_passant, self.castling_rights
            )
            king_pos = self.find_king(sim_board, color)
            if king_pos and not self.is_square_attacked(sim_board, king_pos[0], king_pos[1], enemy):
                legal.append(mv)
        return legal

    def has_any_legal_move(self, color):
        saved_turn = self.turn
        self.turn = color
        found = False
        for r in range(8):
            for c in range(8):
                p = self.board[r][c]
                if p and p[0] == color and self.get_legal_moves_for_square(r, c):
                    found = True
                    break
            if found:
                break
        self.turn = saved_turn
        return found

    def update_status(self):
        enemy = BLACK if self.turn == WHITE else WHITE
        king_pos = self.find_king(self.board, self.turn)
        self.check_king_pos = king_pos
        self.in_check = bool(king_pos and self.is_square_attacked(self.board, king_pos[0], king_pos[1], enemy))

        if not self.has_any_legal_move(self.turn):
            if self.in_check:
                self.game_over = "checkmate"
                self.winner = enemy
                self.mate_time = 0.0
                self.trigger_checkmate_effects()
            else:
                self.game_over = "stalemate"
                self.winner = None
        else:
            self.game_over = None
            self.winner = None

    def trigger_checkmate_effects(self):
        if self.check_king_pos:
            kr, kc = self.check_king_pos
            kx = kc * SQ_SIZE + SQ_SIZE // 2
            ky = kr * SQ_SIZE + SQ_SIZE // 2
        else:
            kx, ky = WIDTH // 2, BOARD_SIZE // 2

        self.shockwaves.append(Shockwave(kx, ky, CHECK_COLOR, max_radius=320, speed=380))
        self.shockwaves.append(Shockwave(WIDTH // 2, BOARD_SIZE // 2, GOLD, max_radius=480, speed=260))

        for _ in range(90):
            color = random.choice([GOLD, CHECK_COLOR, (255, 255, 255), (251, 146, 60)])
            self.particles.append(Particle(kx, ky, color, speed_range=(80, 360), life=1.8))

    def make_move(self, fr, fc, move):
        tr, tc = move["to"]
        self.board, self.en_passant, self.castling_rights = self.simulate_move(
            self.board, fr, fc, move, self.en_passant, self.castling_rights
        )
        self.last_move = ((fr, fc), (tr, tc))
        self.selected = None
        self.legal_moves = []
        self.turn = BLACK if self.turn == WHITE else WHITE
        self.update_status()

    def handle_click(self, pos):
        x, y = pos
        if y >= BOARD_SIZE:
            return
        if self.game_over:
            return

        r = y // SQ_SIZE
        c = x // SQ_SIZE

        if self.selected is not None:
            for mv in self.legal_moves:
                if mv["to"] == (r, c):
                    self.make_move(self.selected[0], self.selected[1], mv)
                    return

        piece = self.board[r][c]
        if piece and piece[0] == self.turn:
            self.selected = (r, c)
            self.legal_moves = self.get_legal_moves_for_square(r, c)
        else:
            self.selected = None
            self.legal_moves = []

    def draw_board(self, surface, ox, oy):
        files = "abcdefgh"
        ranks = "87654321"

        for r in range(8):
            for c in range(8):
                color = LIGHT_SQ if (r + c) % 2 == 0 else DARK_SQ
                rect = pygame.Rect(c * SQ_SIZE + ox, r * SQ_SIZE + oy, SQ_SIZE, SQ_SIZE)
                pygame.draw.rect(surface, color, rect)

        if self.last_move:
            for lr, lc in self.last_move:
                overlay = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                overlay.fill((*LAST_MOVE_COLOR, 95))
                surface.blit(overlay, (lc * SQ_SIZE + ox, lr * SQ_SIZE + oy))

        if self.selected:
            sr, sc = self.selected
            overlay = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            overlay.fill((*SELECT_COLOR, 110))
            surface.blit(overlay, (sc * SQ_SIZE + ox, sr * SQ_SIZE + oy))
            pygame.draw.rect(
                surface,
                SELECT_COLOR,
                (sc * SQ_SIZE + ox, sr * SQ_SIZE + oy, SQ_SIZE, SQ_SIZE),
                width=3,
            )

        if self.in_check and self.check_king_pos:
            kr, kc = self.check_king_pos
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.012)
            alpha = int(110 + 110 * pulse)
            overlay = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
            overlay.fill((*CHECK_COLOR, alpha))
            surface.blit(overlay, (kc * SQ_SIZE + ox, kr * SQ_SIZE + oy))
            pygame.draw.rect(
                surface,
                CHECK_COLOR,
                (kc * SQ_SIZE + ox, kr * SQ_SIZE + oy, SQ_SIZE, SQ_SIZE),
                width=4,
            )

        for i in range(8):
            f_lbl = self.font_coord.render(files[i], True, (80, 55, 35) if i % 2 == 0 else (235, 215, 185))
            r_lbl = self.font_coord.render(ranks[i], True, (235, 215, 185) if i % 2 == 0 else (80, 55, 35))
            surface.blit(f_lbl, (i * SQ_SIZE + SQ_SIZE - 14 + ox, BOARD_SIZE - 16 + oy))
            surface.blit(r_lbl, (4 + ox, i * SQ_SIZE + 3 + oy))

    def draw_move_hints(self, surface, ox, oy):
        for mv in self.legal_moves:
            tr, tc = mv["to"]
            cx = tc * SQ_SIZE + SQ_SIZE // 2 + ox
            cy = tr * SQ_SIZE + SQ_SIZE // 2 + oy

            if mv["capture"]:
                pulse = 3 + int(2 * math.sin(pygame.time.get_ticks() * 0.01))
                pygame.draw.circle(surface, CAPTURE_COLOR, (cx, cy), SQ_SIZE // 2 - 5, width=pulse)
                rect = pygame.Rect(tc * SQ_SIZE + 3 + ox, tr * SQ_SIZE + 3 + oy, SQ_SIZE - 6, SQ_SIZE - 6)
                pygame.draw.rect(surface, CAPTURE_COLOR, rect, width=2, border_radius=8)
            else:
                s = pygame.Surface((SQ_SIZE, SQ_SIZE), pygame.SRCALPHA)
                pygame.draw.circle(s, (*MOVE_DOT_COLOR, 185), (SQ_SIZE // 2, SQ_SIZE // 2), 13)
                pygame.draw.circle(s, (255, 255, 255, 140), (SQ_SIZE // 2, SQ_SIZE // 2), 13, width=2)
                surface.blit(s, (tc * SQ_SIZE + ox, tr * SQ_SIZE + oy))

    def draw_piece(self, surface, piece, r, c, ox, oy):
        color, ptype = piece[0], piece[1]
        cx = c * SQ_SIZE + SQ_SIZE // 2 + ox
        cy = r * SQ_SIZE + SQ_SIZE // 2 + oy

        fill = (252, 250, 245) if color == WHITE else (34, 36, 42)
        stroke = (25, 25, 30) if color == WHITE else (225, 228, 235)
        accent = (212, 175, 55) if ptype == "K" else stroke

        if ptype == "P":
            pygame.draw.circle(surface, fill, (cx, cy - 11), 11)
            pygame.draw.circle(surface, stroke, (cx, cy - 11), 11, width=2)
            pts = [(cx - 14, cy + 16), (cx + 14, cy + 16), (cx + 8, cy), (cx - 8, cy)]
            pygame.draw.polygon(surface, fill, pts)
            pygame.draw.polygon(surface, stroke, pts, width=2)
            pygame.draw.rect(surface, fill, (cx - 17, cy + 15, 34, 6), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 17, cy + 15, 34, 6), width=2, border_radius=2)

        elif ptype == "R":
            pygame.draw.rect(surface, fill, (cx - 13, cy - 8, 26, 24), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 13, cy - 8, 26, 24), width=2, border_radius=2)
            for bx in (-14, -4, 6):
                pygame.draw.rect(surface, fill, (cx + bx, cy - 17, 8, 9))
                pygame.draw.rect(surface, stroke, (cx + bx, cy - 17, 8, 9), width=2)
            pygame.draw.rect(surface, fill, (cx - 17, cy + 15, 34, 6), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 17, cy + 15, 34, 6), width=2, border_radius=2)

        elif ptype == "N":
            pts = [
                (cx - 12, cy + 16),
                (cx - 10, cy - 2),
                (cx - 16, cy - 6),
                (cx - 6, cy - 20),
                (cx + 8, cy - 17),
                (cx + 14, cy - 5),
                (cx + 9, cy + 4),
                (cx + 12, cy + 16),
            ]
            pygame.draw.polygon(surface, fill, pts)
            pygame.draw.polygon(surface, stroke, pts, width=2)
            pygame.draw.circle(surface, stroke, (cx - 4, cy - 11), 2.5)
            pygame.draw.rect(surface, fill, (cx - 16, cy + 15, 32, 6), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 16, cy + 15, 32, 6), width=2, border_radius=2)

        elif ptype == "B":
            pygame.draw.ellipse(surface, fill, (cx - 12, cy - 16, 24, 30))
            pygame.draw.ellipse(surface, stroke, (cx - 12, cy - 16, 24, 30), width=2)
            pygame.draw.circle(surface, fill, (cx, cy - 19), 4)
            pygame.draw.circle(surface, stroke, (cx, cy - 19), 4, width=2)
            pygame.draw.line(surface, stroke, (cx - 5, cy - 4), (cx + 5, cy + 4), width=2)
            pygame.draw.rect(surface, fill, (cx - 16, cy + 15, 32, 6), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 16, cy + 15, 32, 6), width=2, border_radius=2)

        elif ptype == "Q":
            pts = [
                (cx - 14, cy + 15),
                (cx - 18, cy - 12),
                (cx - 8, cy - 2),
                (cx, cy - 20),
                (cx + 8, cy - 2),
                (cx + 18, cy - 12),
                (cx + 14, cy + 15),
            ]
            pygame.draw.polygon(surface, fill, pts)
            pygame.draw.polygon(surface, stroke, pts, width=2)
            for px, py in [(-18, -14), (-8, -4), (0, -22), (8, -4), (18, -14)]:
                pygame.draw.circle(surface, GOLD, (cx + px, cy + py), 3.5)
            pygame.draw.rect(surface, fill, (cx - 17, cy + 15, 34, 6), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 17, cy + 15, 34, 6), width=2, border_radius=2)

        elif ptype == "K":
            pygame.draw.rect(surface, fill, (cx - 13, cy - 8, 26, 24), border_radius=4)
            pygame.draw.rect(surface, stroke, (cx - 13, cy - 8, 26, 24), width=2, border_radius=4)
            pygame.draw.rect(surface, accent, (cx - 3, cy - 23, 6, 16))
            pygame.draw.rect(surface, stroke, (cx - 3, cy - 23, 6, 16), width=1)
            pygame.draw.rect(surface, accent, (cx - 8, cy - 18, 16, 6))
            pygame.draw.rect(surface, stroke, (cx - 8, cy - 18, 16, 6), width=1)
            pygame.draw.rect(surface, fill, (cx - 17, cy + 15, 34, 6), border_radius=2)
            pygame.draw.rect(surface, stroke, (cx - 17, cy + 15, 34, 6), width=2, border_radius=2)

    def draw_pieces(self, surface, ox, oy):
        for r in range(8):
            for c in range(8):
                piece = self.board[r][c]
                if piece:
                    self.draw_piece(surface, piece, r, c, ox, oy)

    def draw_panel(self, surface, mouse_pos):
        panel_rect = pygame.Rect(0, BOARD_SIZE, WIDTH, PANEL_HEIGHT)
        pygame.draw.rect(surface, BG_PANEL, panel_rect)
        pygame.draw.line(surface, (55, 62, 75), (0, BOARD_SIZE), (WIDTH, BOARD_SIZE), width=2)

        turn_name = "Białe" if self.turn == WHITE else "Czarne"

        hover_capture = False
        mx, my = mouse_pos
        if my < BOARD_SIZE and self.selected and not self.game_over:
            hr, hc = my // SQ_SIZE, mx // SQ_SIZE
            for mv in self.legal_moves:
                if mv["to"] == (hr, hc) and mv["capture"]:
                    hover_capture = True
                    break

        if self.game_over == "checkmate":
            win_name = "Białe" if self.winner == WHITE else "Czarne"
            status_text = f"MAT! Wygrywają {win_name}"
            status_color = GOLD
        elif self.game_over == "stalemate":
            status_text = "PAT! Remis"
            status_color = TEXT_MAIN
        elif self.in_check:
            status_text = f"SZACH! Król ({turn_name}) zagrożony"
            status_color = CAPTURE_COLOR
        elif hover_capture:
            status_text = f"Tura: {turn_name} — MOŻNA ZBIĆ!"
            status_color = CAPTURE_COLOR
        else:
            status_text = f"Tura: {turn_name}"
            status_color = TEXT_MAIN

        lbl_status = self.font_title.render(status_text, True, status_color)
        surface.blit(lbl_status, (18, BOARD_SIZE + 14))

        cap_count = sum(1 for mv in self.legal_moves if mv["capture"])
        if self.selected and not self.game_over:
            info_msg = f"Dostępne ruchy: {len(self.legal_moves)} (w tym bicia: {cap_count}) | R — restart"
        else:
            info_msg = "Kliknij figurę, aby zobaczyć ruchy (zielone) i bicia (czerwone) | R — restart"

        lbl_info = self.font_sub.render(info_msg, True, TEXT_MUTED)
        surface.blit(lbl_info, (18, BOARD_SIZE + 52))

    def draw_checkmate_animation(self, surface, ox, oy):
        if self.game_over != "checkmate":
            return

        vignette = pygame.Surface((WIDTH, BOARD_SIZE), pygame.SRCALPHA)
        alpha = min(145, int(self.mate_time * 160))
        vignette.fill((10, 8, 16, alpha))
        surface.blit(vignette, (0, 0))

        for sw in self.shockwaves:
            sw.draw(surface, ox, oy)
        for pt in self.particles:
            pt.draw(surface, ox, oy)

        bounce = math.sin(min(1.0, self.mate_time * 3.5) * math.pi * 0.5)
        banner_w, banner_h = 460, 126
        bx = WIDTH // 2 - banner_w // 2
        by = int((BOARD_SIZE // 2 - banner_h // 2) * bounce) - int((1 - bounce) * 80)

        banner = pygame.Surface((banner_w, banner_h), pygame.SRCALPHA)
        pygame.draw.rect(banner, (20, 22, 30, 235), (0, 0, banner_w, banner_h), border_radius=16)
        pygame.draw.rect(banner, GOLD, (0, 0, banner_w, banner_h), width=3, border_radius=16)

        win_str = "WYGRAŁY BIAŁE" if self.winner == WHITE else "WYGRAŁY CZARNE"
        t1 = self.font_mate.render("SZACH-MAT!", True, GOLD)
        t2 = self.font_mate_sub.render(f"{win_str}  •  Naciśnij [R], aby zagrać ponownie", True, TEXT_MAIN)

        banner.blit(t1, (banner_w // 2 - t1.get_width() // 2, 16))
        banner.blit(t2, (banner_w // 2 - t2.get_width() // 2, 82))
        surface.blit(banner, (bx + ox, by + oy))

    def update(self, dt):
        if self.game_over == "checkmate":
            self.mate_time += dt
            self.spawn_timer += dt
            if self.spawn_timer >= 0.08:
                self.spawn_timer = 0.0
                rx = random.randint(60, WIDTH - 60)
                ry = random.randint(60, BOARD_SIZE - 60)
                for _ in range(10):
                    col = random.choice([GOLD, CHECK_COLOR, (255, 255, 255)])
                    self.particles.append(Particle(rx, ry, col, speed_range=(40, 180), life=1.2))
                if random.random() < 0.35:
                    self.shockwaves.append(Shockwave(rx, ry, GOLD, max_radius=180, speed=220))

            for sw in self.shockwaves:
                sw.update(dt)
            self.shockwaves = [sw for sw in self.shockwaves if sw.alpha > 0]

            for pt in self.particles:
                pt.update(dt)
            self.particles = [pt for pt in self.particles if pt.life > 0]

    def draw(self):
        ox, oy = 0, 0
        if self.game_over == "checkmate" and self.mate_time < 0.55:
            shake_mag = int(10 * (1.0 - self.mate_time / 0.55))
            ox = random.randint(-shake_mag, shake_mag)
            oy = random.randint(-shake_mag, shake_mag)

        self.screen.fill(BG_PANEL)
        self.draw_board(self.screen, ox, oy)
        if not self.game_over:
            self.draw_move_hints(self.screen, ox, oy)
        self.draw_pieces(self.screen, ox, oy)
        self.draw_checkmate_animation(self.screen, ox, oy)
        self.draw_panel(self.screen, pygame.mouse.get_pos())
        pygame.display.flip()

    async def run(self):
        while True:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.reset_game()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)

            self.update(dt)
            self.draw()
            await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(ChessGame().run())
"""Connect 4 - bütün layihə BİR faylda.

İşə salmaq:
    python connect4.py            # qrafik interfeys (tkinter)
    python connect4.py --cli      # terminal rejimi
    python connect4.py --test     # testlər
    python connect4.py --bench    # pruning və dərinlik ölçmələri

Fayl bölmələri: 1) oyun məntiqi  2) kompüter oyunçusu  3) GUI  4) terminal  5) testlər  6) benchmark
"""
import os
import random
import sys
import time
import unittest

try:
    import tkinter as tk
except ImportError:       
    tk = None




ROWS, COLS = 6, 7
EMPTY, P1, P2 = 0, 1, 2


CENTER_ORDER = (3, 2, 4, 1, 5, 0, 6)


DIRECTIONS = {
    "horizontal": (0, 1),
    "vertical": (1, 0),
    "diag_up": (-1, 1),   
    "diag_down": (1, 1),   
}


def other(player):
    return P2 if player == P1 else P1


class Board:
    def __init__(self):
        self.grid = [[EMPTY] * COLS for _ in range(ROWS)]
        self.heights = [0] * COLS
        self.player = P1
        self.moves = 0
        self.history = []
        self.winner = None
        self.win_cells = []


    def is_valid(self, col):
        """Sütun grid daxilindədir və dolu deyil."""
        return 0 <= col < COLS and self.heights[col] < ROWS

    def valid_moves(self):
        """Mümkün sütunlar, mərkəzdən başlayaraq (alpha-beta üçün move ordering)."""
        return [c for c in CENTER_ORDER if self.heights[c] < ROWS]

    def play(self, col):
        """Cari oyunçunun diskini sütuna atır. Düşdüyü sətri qaytarır."""
        if self.game_over():
            raise ValueError("Oyun artıq bitib")
        if not self.is_valid(col):
            raise ValueError(f"Yanlış və ya dolu sütun: {col}")
        row = ROWS - 1 - self.heights[col]      
        self.grid[row][col] = self.player
        self.heights[col] += 1
        self.moves += 1
        self.history.append((row, col))
        cells = self.find_line(row, col)        
        if cells:
            self.winner, self.win_cells = self.player, cells
        self.player = other(self.player)
        return row

    def undo(self):
        """Son gedişi geri qaytarır (minimax-da taxtanı kopyalamamaq üçün)."""
        row, col = self.history.pop()
        self.grid[row][col] = EMPTY
        self.heights[col] -= 1
        self.moves -= 1
        self.player = other(self.player)
        self.winner, self.win_cells = None, []


    def find_line(self, r, c):
        """(r, c) xanasından keçən 4+ xətt varsa, onun xanalarını qaytarır, yoxsa [].

        Hər istiqamətdə həm irəli (+), həm geri (-) sayırıq; ortadakı disk də tapılır.
        Hər addımdan ƏVVƏL sərhəd yoxlanır, ona görə grid-dən kənara çıxmırıq.
        """
        p = self.grid[r][c]
        if p == EMPTY:
            return []
        for dr, dc in DIRECTIONS.values():
            cells = [(r, c)]
            for sign in (1, -1):
                rr, cc = r + sign * dr, c + sign * dc
                while 0 <= rr < ROWS and 0 <= cc < COLS and self.grid[rr][cc] == p:
                    cells.append((rr, cc))
                    rr += sign * dr
                    cc += sign * dc
            if len(cells) >= 4:
                return sorted(cells)
        return []

    def wins_if(self, col, player):
        """`player` bu sütuna atsa qalib gələrmi? (taxtanı dəyişmədən yoxlayır)"""
        if not self.is_valid(col):
            return False
        row = ROWS - 1 - self.heights[col]
        self.grid[row][col] = player
        result = bool(self.find_line(row, col))
        self.grid[row][col] = EMPTY
        return result

    def is_draw(self):
        """Qələbə yoxlamasından SONRA: 42 gediş edilib və qalib yoxdur."""
        return self.winner is None and self.moves == ROWS * COLS

    def game_over(self):
        return self.winner is not None or self.is_draw()



WIN = 1_000_000         
INF = float("inf")
DEFAULT_DEPTH = 6       


W_THREE = 5            
W_TWO = 2               
W_OPP_THREE = 4         
W_CENTER = 3            


def _build_windows():
    """Taxtadakı bütün 4 xanalıq pəncərələr (cəmi 69 ədəd)."""
    windows = []
    for r in range(ROWS):
        for c in range(COLS):
            for dr, dc in DIRECTIONS.values():
                er, ec = r + 3 * dr, c + 3 * dc
                if 0 <= er < ROWS and 0 <= ec < COLS:
                    windows.append([(r + i * dr, c + i * dc) for i in range(4)])
    return windows


WINDOWS = _build_windows()


class Stats:
    nodes = 0



def random_move(board):
    return random.choice(board.valid_moves())


# ---------- Səviyyə 2 ----------
def medium_move(board):
    me, opp = board.player, other(board.player)
    moves = board.valid_moves()                 
    for col in moves:                       
        if board.wins_if(col, me):
            return col
    for col in moves:                  
        if board.wins_if(col, opp):
            return col
    return moves[0]                      


def evaluate(board, me):
    """Dərinlik limitində vəziyyətin evristik balı (`me` baxımından)."""
    opp, g = other(me), board.grid
    mid = COLS // 2
    score = W_CENTER * sum(1 for r in range(ROWS) if g[r][mid] == me)
    for w in WINDOWS:
        vals = [g[r][c] for r, c in w]
        m, o, e = vals.count(me), vals.count(opp), vals.count(EMPTY)
        if m == 3 and e == 1:
            score += W_THREE
        elif m == 2 and e == 2:
            score += W_TWO
        if o == 3 and e == 1:
            score -= W_OPP_THREE
    return score


def minimax(board, depth, alpha, beta, maximizing, me, stats, prune=True):
    """(bal, ən yaxşı sütun) qaytarır. `me` - kompüterin oyunçu nömrəsi."""
    stats.nodes += 1
    if board.winner is not None:            
        s = WIN + depth                        
        return (s if board.winner == me else -s), None
    if board.is_draw():
        return 0, None
    if depth == 0:
        return evaluate(board, me), None

    moves = board.valid_moves()
    best_col = moves[0]
    if maximizing:
        best = -INF
        for col in moves:
            board.play(col)
            s, _ = minimax(board, depth - 1, alpha, beta, False, me, stats, prune)
            board.undo()
            if s > best:
                best, best_col = s, col
            alpha = max(alpha, best)
            if prune and alpha >= beta:     
                break
    else:
        best = INF
        for col in moves:
            board.play(col)
            s, _ = minimax(board, depth - 1, alpha, beta, True, me, stats, prune)
            board.undo()
            if s < best:
                best, best_col = s, col
            beta = min(beta, best)
            if prune and alpha >= beta:      
                break
    return best, best_col


def search(board, depth=DEFAULT_DEPTH, prune=True):
    """(bal, sütun, yoxlanılan_mövqe_sayı)"""
    stats = Stats()
    score, col = minimax(board, depth, -INF, INF, True, board.player, stats, prune)
    return score, col, stats.nodes


def column_scores(board, depth=DEFAULT_DEPTH):
    """Debug: hər sütun üçün dəqiq bal {sütun(1-7): bal}. Sual 11 üçün."""
    me, stats, result = board.player, Stats(), {}
    for col in board.valid_moves():
        board.play(col)
        s, _ = minimax(board, depth - 1, -INF, INF, False, me, stats)
        board.undo()
        result[col + 1] = s
    return dict(sorted(result.items()))


def hard_move(board, depth=DEFAULT_DEPTH):
    return search(board, depth)[1]


def choose_move(board, level, depth=DEFAULT_DEPTH):
    if level == 1:
        return random_move(board)
    if level == 2:
        return medium_move(board)
    return hard_move(board, depth)





CELL = 90
R = CELL / 2 - 9
W, H = COLS * CELL, (ROWS + 1) * CELL  
COLORS = {P1: "#ef4444", P2: "#facc15"}
NAMES = {P1: "Qırmızı", P2: "Sarı"}
BG, BOARD, HOLE = "#0f172a", "#1d4ed8", "#0b1226"
MODES = [("2 oyunçu", 0), ("Asan", 1), ("Orta", 2), ("Çətin", 3)]
FONT = "Segoe UI"


class App:
    def __init__(self, root):
        self.root = root
        root.title("Connect 4")
        root.configure(bg=BG)
        root.resizable(False, False)
        self.mode, self.hover, self.busy = 3, None, False

        tk.Label(root, text="CONNECT 4", font=(FONT, 26, "bold"), fg="white", bg=BG).pack(pady=(14, 0))
        self.status = tk.Label(root, font=(FONT, 14), fg="#cbd5e1", bg=BG)
        self.status.pack(pady=6)

        bar = tk.Frame(root, bg=BG)
        bar.pack()
        self.mode_btns = {}
        for text, m in MODES:
            b = self._button(bar, text, lambda m=m: self.set_mode(m))
            b.pack(side="left", padx=4, pady=4)
            self.mode_btns[m] = b
        self._button(bar, "↻ Yeni oyun", self.new_game, bg="#475569").pack(side="left", padx=(14, 0))

        self.canvas = tk.Canvas(root, width=W, height=H, bg=BG, highlightthickness=0)
        self.canvas.pack(padx=20, pady=(6, 20))
        self.canvas.bind("<Motion>", self.on_move)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        self.canvas.bind("<Button-1>", self.on_click)
        self.new_game()

    @staticmethod
    def _button(parent, text, cmd, bg="#334155"):
        return tk.Button(parent, text=text, command=cmd, font=(FONT, 11, "bold"), fg="white", bg=bg,
                         activebackground="#2563eb", activeforeground="white", relief="flat",
                         bd=0, padx=14, pady=6, cursor="hand2")

    def set_mode(self, m):
        self.mode = m
        self.new_game()

    def new_game(self):
        self.board, self.busy, self.hover = Board(), False, None
        for m, b in self.mode_btns.items():
            b.configure(bg="#2563eb" if m == self.mode else "#334155")
        self.draw()
        self.update_status()

    def ai_turn(self):
        return self.mode > 0 and self.board.player == P2

    def can_human_move(self):
        return not self.busy and not self.board.game_over() and not self.ai_turn()

    def update_status(self, text=None):
        b = self.board
        if text is None:
            if b.winner:
                text = f"🏆 {NAMES[b.winner]} qalib gəldi!"
            elif b.is_draw():
                text = "Heç-heçə!"
            elif self.ai_turn():
                text = "Kompüter düşünür…"
            else:
                text = f"{NAMES[b.player]} oyunçunun növbəsidir"
        color = COLORS[b.winner] if b.winner else "#cbd5e1"
        self.status.configure(text=text, fg=color)

    def draw(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, CELL, W, H, fill=BOARD, outline="")
        win = set(self.board.win_cells)
        for r in range(ROWS):
            for col in range(COLS):
                cx, cy = col * CELL + CELL / 2, CELL + r * CELL + CELL / 2
                v = self.board.grid[r][col]
                hit = (r, col) in win
                c.create_oval(cx - R, cy - R, cx + R, cy + R, fill=COLORS.get(v, HOLE),
                              outline="white" if hit else "", width=5 if hit else 0)
        if self.hover is not None and self.can_human_move():
            cx = self.hover * CELL + CELL / 2
            c.create_oval(cx - R, CELL / 2 - R, cx + R, CELL / 2 + R,
                          fill=COLORS[self.board.player], outline="")

    def animate_drop(self, col, row, color, done):
        cx = col * CELL + CELL / 2
        target = CELL + row * CELL + CELL / 2
        item = self.canvas.create_oval(cx - R, CELL / 2 - R, cx + R, CELL / 2 + R, fill=color, outline="")
        s = {"y": CELL / 2, "v": 4.0}

        def step():
            s["v"] += 2.2
            s["y"] = min(s["y"] + s["v"], target)
            self.canvas.coords(item, cx - R, s["y"] - R, cx + R, s["y"] + R)
            if s["y"] >= target:
                self.canvas.delete(item)
                done()
            else:
                self.root.after(16, step)
        step()

    def _col(self, event):
        return max(0, min(COLS - 1, int(event.x // CELL)))

    def _set_hover(self, col):
        self.hover = col
        self.draw()

    def on_move(self, event):
        if self.can_human_move():
            self._set_hover(self._col(event))

    def on_click(self, event):
        if not self.can_human_move():
            return
        col = self._col(event)
        if not self.board.is_valid(col):
            self.update_status("Bu sütun doludur, başqa sütun seç")
            return
        self.make_move(col)

    def make_move(self, col):
        self.busy = True
        self.draw()
        row = ROWS - 1 - self.board.heights[col]
        color = COLORS[self.board.player]

        def finish():
            self.board.play(col)
            self.busy = False
            self.draw()
            self.update_status()
            if self.ai_turn() and not self.board.game_over():
                self.busy = True
                self.root.after(250, self.run_ai)
        self.animate_drop(col, row, color, finish)

    def run_ai(self):
        col = choose_move(self.board, self.mode)
        self.busy = False
        self.make_move(col)


def run_gui():
    root = tk.Tk()
    App(root)
    root.mainloop()



os.system("")                                 
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SYMBOL = {0: "\033[90m·\033[0m", P1: "\033[91m●\033[0m", P2: "\033[93m●\033[0m"}


def render(board):
    print("\n  " + "   ".join(str(c + 1) for c in range(COLS)))
    for r in range(ROWS):
        print("│ " + " │ ".join(SYMBOL[v] for v in board.grid[r]) + " │")
    print("└" + "───┴" * (COLS - 1) + "───┘")


def ask_mode():
    print("1) 2 oyunçu   2) Asan   3) Orta   4) Çətin")
    while True:
        s = input("Rejim seç (1-4): ").strip()
        if s in ("1", "2", "3", "4"):
            return int(s) - 1            
        print("Yanlış seçim.")


def ask_column(board):
    while True:
        s = input(f"{NAMES[board.player]} - sütun (1-{COLS}, q = çıxış): ").strip().lower()
        if s == "q":
            raise EOFError
        if not s.isdigit() or not 1 <= int(s) <= COLS:
            print(f"1-{COLS} arası rəqəm yaz.")
        elif not board.is_valid(int(s) - 1):
            print("Bu sütun doludur.")
        else:
            return int(s) - 1


def run_cli():
    try:
        mode = ask_mode()
        board = Board()
        while True:
            render(board)
            if board.game_over():
                break
            if mode > 0 and board.player == P2:
                col = choose_move(board, mode)
                print(f"Kompüter {col + 1}-ci sütunu seçdi")
            else:
                col = ask_column(board)
            board.play(col)
        print(f"🏆 {NAMES[board.winner]} qalib gəldi!" if board.winner else "Heç-heçə!")
    except (EOFError, KeyboardInterrupt):
        print("\nOyundan çıxıldı.")




def play_all(cols):
    b = Board()
    for c in cols:
        b.play(c)
    return b


class WinTests(unittest.TestCase):
    def test_horizontal(self):
        self.assertEqual(play_all([0, 0, 1, 1, 2, 2, 3]).winner, P1)

    def test_vertical(self):
        self.assertEqual(play_all([0, 1, 0, 1, 0, 1, 0]).winner, P1)

    def test_diagonal_up(self):
        b = play_all([0, 1, 1, 2, 3, 2, 2, 3, 6, 3, 3])
        self.assertEqual(b.winner, P1)
        self.assertEqual(b.win_cells, [(2, 3), (3, 2), (4, 1), (5, 0)])

    def test_diagonal_down(self):
        b = play_all([6, 5, 5, 4, 3, 4, 4, 3, 0, 3, 3])
        self.assertEqual(b.winner, P1)
        self.assertEqual(b.win_cells, [(2, 3), (3, 4), (4, 5), (5, 6)])

    def test_win_with_middle_disc(self):

        b = play_all([0, 0, 1, 1, 3, 3, 2])
        self.assertEqual(b.winner, P1)

    def test_no_wraparound_at_edges(self):
        b = play_all([4, 4, 5, 5, 6, 6, 0])  
        self.assertIsNone(b.winner)

    def test_three_in_row_is_not_win(self):
        self.assertIsNone(play_all([0, 0, 1, 1, 2, 2]).winner)


class RuleTests(unittest.TestCase):
    def test_gravity(self):
        b = Board()
        self.assertEqual(b.play(3), ROWS - 1)
        self.assertEqual(b.play(3), ROWS - 2)

    def test_full_column_rejected(self):
        b = play_all([0, 0, 0, 0, 0, 0])
        self.assertFalse(b.is_valid(0))
        self.assertNotIn(0, b.valid_moves())
        with self.assertRaises(ValueError):
            b.play(0)

    def test_invalid_column_rejected(self):
        b = Board()
        for bad in (-1, 7, 100):
            self.assertFalse(b.is_valid(bad))
            with self.assertRaises(ValueError):
                b.play(bad)

    def test_undo_restores_state(self):
        b = play_all([3, 3, 4])
        before = ([r[:] for r in b.grid], b.player, b.moves, b.heights[:])
        b.play(2)
        b.undo()
        self.assertEqual(before, ([r[:] for r in b.grid], b.player, b.moves, b.heights[:]))

    def test_draw_on_42nd_move(self):
        pat = [1, 1, 2, 2, 1, 1, 2]       
        b = Board()
        for r in range(ROWS):
            for c in range(COLS):
                b.grid[r][c] = pat[c] if r % 2 == 0 else 3 - pat[c]
        b.grid[0][6] = 0                
        b.heights = [6] * 6 + [5]
        b.moves, b.player = 41, P2
        for r in range(ROWS):
            for c in range(COLS):
                if b.grid[r][c]:
                    self.assertEqual(b.find_line(r, c), [])
        self.assertFalse(b.is_draw())
        b.play(6)
        self.assertTrue(b.is_draw())
        self.assertIsNone(b.winner)
        self.assertTrue(b.game_over())


class AITests(unittest.TestCase):
    WIN_IN_ONE = [0, 0, 1, 1, 2, 2]    
    MUST_BLOCK = [0, 6, 1, 6, 2]         

    def test_medium_takes_win(self):
        self.assertEqual(medium_move(play_all(self.WIN_IN_ONE)), 3)

    def test_medium_blocks(self):
        self.assertEqual(medium_move(play_all(self.MUST_BLOCK)), 3)

    def test_medium_prefers_center(self):
        self.assertEqual(medium_move(Board()), 3)

    def test_hard_takes_win_and_blocks(self):
        self.assertEqual(choose_move(play_all(self.WIN_IN_ONE), 3, depth=4), 3)
        self.assertEqual(choose_move(play_all(self.MUST_BLOCK), 3, depth=4), 3)

    def test_random_move_is_valid(self):
        b = play_all([0, 0, 0, 0, 0, 0])
        for _ in range(50):
            self.assertTrue(b.is_valid(choose_move(b, 1)))

    def test_pruning_same_result_fewer_nodes(self):
        b = play_all([3, 3, 4, 2])
        s1, c1, n1 = search(b, 4, prune=True)
        s2, c2, n2 = search(b, 4, prune=False)
        self.assertEqual((s1, c1), (s2, c2))
        self.assertLess(n1, n2)

    def test_evaluate_rewards_center(self):
        self.assertGreater(evaluate(play_all([3]), P1), evaluate(play_all([0]), P1))

    def test_search_leaves_board_unchanged(self):
        b = play_all([3, 4, 3])
        before = [r[:] for r in b.grid]
        search(b, 4)
        self.assertEqual(before, b.grid)


def run_benchmark():
    b = Board()
    for c in [3, 3, 4, 2]:   
        b.play(c)

    print(f"{'dərinlik':>8} {'pruning':>8} {'mövqe sayı':>12} {'vaxt (s)':>9}  seçilən sütun")
    for depth in (4, 5, 6):
        for prune in (True, False):
            if not prune and depth > 5:
                continue     
            t = time.perf_counter()
            score, col, nodes = search(b, depth, prune)
            print(f"{depth:>8} {str(prune):>8} {nodes:>12} {time.perf_counter()-t:>9.2f}  {col + 1} (bal {score})")


if __name__ == "__main__":
    if "--test" in sys.argv:
        unittest.main(argv=[sys.argv[0], "-v"])
    elif "--bench" in sys.argv:
        run_benchmark()
    elif "--cli" in sys.argv or tk is None:
        run_cli()
    else:
        run_gui()

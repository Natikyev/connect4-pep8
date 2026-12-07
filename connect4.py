"""Connect 4 - bütün layihə BİR faylda.

İşə salmaq:
    python connect4.py            # qrafik interfeys (tkinter)
    python connect4.py --cli      # terminal rejimi
    python connect4.py --test     # testlər
    python connect4.py --bench    # pruning və dərinlik ölçüləri

Fayl bölmələri: 1) oyun məntiqi  2) kompüter oyunçusu  3) GUI
4) terminal  5) testlər  6) benchmark
"""
import os
import random
import sys
import time
import unittest
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    import tkinter as tk
except ImportError:
    # tkinter olmayan mühitlərdə (məsələn, serverlərdə) proqram
    # çökməsin deyə terminal rejiminə keçilir.
    tk = None

Grid = List[List[int]]
Cell = Tuple[int, int]

# ---------------------------------------------------------------------
# Ümumi sabitlər
# ---------------------------------------------------------------------
ROWS = 6
COLUMNS = 7
WIN_LENGTH = 4

EMPTY = 0
PLAYER_ONE = 1
PLAYER_TWO = 2
PLAYER_NAMES = {PLAYER_ONE: "Qırmızı", PLAYER_TWO: "Sarı"}

MODE_TWO_PLAYERS = 0
MODE_EASY = 1
MODE_MEDIUM = 2
MODE_HARD = 3

# Mərkəz sütunları daha çox qələbə xətti keçirir; onları birinci
# yoxlamaq alfa-beta budamasının daha tez kəsilməsinə kömək edir.
CENTER_FIRST_ORDER = tuple(
    sorted(range(COLUMNS), key=lambda col: abs(col - COLUMNS // 2))
)

# (sətir_addımı, sütun_addımı): üfüqi, şaquli, yuxarı və aşağı
# diaqonal. Sıra dəyişərsə, eyni anda iki xətt tamamlananda göstərilən
# qalib xətt də dəyişər.
DIRECTIONS = ((0, 1), (1, 0), (-1, 1), (1, 1))


# ---------------------------------------------------------------------
# 1. Oyun məntiqi
# ---------------------------------------------------------------------
def other_player(player: int) -> int:
    """Rəqib oyunçunun nömrəsini qaytarır."""
    return PLAYER_TWO if player == PLAYER_ONE else PLAYER_ONE


def is_inside(row: int, col: int) -> bool:
    """Xananın lövhənin daxilində olub-olmadığını yoxlayır."""
    return 0 <= row < ROWS and 0 <= col < COLUMNS


def victory_message(player: int) -> str:
    """Qalib oyunçu üçün təbrik mətnini qaytarır."""
    return f"🏆 {PLAYER_NAMES[player]} qalib gəldi!"


class Board:
    """Connect 4 lövhəsi, gediş tarixçəsi və qalibiyyət vəziyyəti."""

    def __init__(self) -> None:
        """Boş lövhə yaradır; birinci oyunçu başlayır."""
        self.grid: Grid = [[EMPTY] * COLUMNS for _ in range(ROWS)]
        self.heights: List[int] = [0] * COLUMNS
        self.player = PLAYER_ONE
        self.moves = 0
        self.history: List[Cell] = []
        self.winner: Optional[int] = None
        self.win_cells: List[Cell] = []

    @classmethod
    def from_moves(cls, columns: Sequence[int]) -> "Board":
        """Sütun ardıcıllığını oynayıb alınan lövhəni qaytarır."""
        board = cls()
        for col in columns:
            board.play(col)
        return board

    def is_valid_move(self, col: int) -> bool:
        """Sütun lövhə daxilindədirsə və dolu deyilsə True qaytarır."""
        return 0 <= col < COLUMNS and self.heights[col] < ROWS

    def valid_moves(self) -> List[int]:
        """Mümkün sütunları mərkəzdən başlayaraq qaytarır."""
        return [col for col in CENTER_FIRST_ORDER if self.heights[col] < ROWS]

    def next_free_row(self, col: int) -> int:
        """Sütunda diskin düşəcəyi sətir indeksini qaytarır."""
        return ROWS - 1 - self.heights[col]

    def play(self, col: int) -> int:
        """Cari oyunçunun diskini sütuna atır və sətri qaytarır."""
        if self.is_game_over():
            raise ValueError("Oyun artıq bitib")
        if not self.is_valid_move(col):
            raise ValueError(f"Yanlış və ya dolu sütun: {col}")
        row = self.next_free_row(col)
        self.grid[row][col] = self.player
        self.heights[col] += 1
        self.moves += 1
        self.history.append((row, col))
        self._update_winner(row, col)
        self.player = other_player(self.player)
        return row

    def undo(self) -> None:
        """Son gedişi geri qaytarır (taxtanı kopyalamamaq üçün)."""
        row, col = self.history.pop()
        self.grid[row][col] = EMPTY
        self.heights[col] -= 1
        self.moves -= 1
        self.player = other_player(self.player)
        self.winner, self.win_cells = None, []

    def _update_winner(self, row: int, col: int) -> None:
        """Son gediş qələbə gətirdisə qalibi və xətti yadda saxlayır."""
        # Bu metod oyunçu dəyişməzdən əvvəl çağırılmalıdır, çünki qalib
        # məhz indi gediş edən oyunçudur.
        cells = self.find_line(row, col)
        if cells:
            self.winner, self.win_cells = self.player, cells

    def find_line(self, row: int, col: int) -> List[Cell]:
        """Xanadan keçən qalib xəttin xanalarını qaytarır, yoxsa [].

        Hər istiqamətdə həm irəli, həm geri sayılır; beləliklə ortada
        qoyulan disk də xətti tamamlaya bilir.
        """
        player = self.grid[row][col]
        if player == EMPTY:
            return []
        for row_step, col_step in DIRECTIONS:
            cells = self._collect_line(row, col, row_step, col_step)
            if len(cells) >= WIN_LENGTH:
                return sorted(cells)
        return []

    def _collect_line(
        self, row: int, col: int, row_step: int, col_step: int
    ) -> List[Cell]:
        """Xananı və hər iki yöndəki eyni rəngli qonşuları toplayır."""
        cells = [(row, col)]
        for sign in (1, -1):
            cells.extend(
                self._walk(row, col, sign * row_step, sign * col_step)
            )
        return cells

    def _walk(
        self, row: int, col: int, row_step: int, col_step: int
    ) -> List[Cell]:
        """Başlanğıc xanadan kənara doğru eyni rəngli xanaları sayır."""
        player = self.grid[row][col]
        cells = []
        row, col = row + row_step, col + col_step
        while is_inside(row, col) and self.grid[row][col] == player:
            cells.append((row, col))
            row, col = row + row_step, col + col_step
        return cells

    def would_win(self, col: int, player: int) -> bool:
        """`player` bu sütuna atsa qalib gələrmi? Lövhə dəyişmir."""
        if not self.is_valid_move(col):
            return False
        row = self.next_free_row(col)
        self.grid[row][col] = player
        result = bool(self.find_line(row, col))
        self.grid[row][col] = EMPTY
        return result

    def is_draw(self) -> bool:
        """Lövhə doludursa və qalib yoxdursa True qaytarır."""
        return self.winner is None and self.moves == ROWS * COLUMNS

    def is_game_over(self) -> bool:
        """Oyunun qalibiyyət və ya heç-heçə ilə bitib-bitmədiyini deyir."""
        return self.winner is not None or self.is_draw()


# ---------------------------------------------------------------------
# 2. Kompüter oyunçusu
# ---------------------------------------------------------------------
WIN_SCORE = 1_000_000
INFINITY = float("inf")
DEFAULT_DEPTH = 6

# Dörd xanalıq pəncərələrin evristik bal çəkiləri.
WEIGHT_THREE = 5
WEIGHT_TWO = 2
WEIGHT_OPPONENT_THREE = 4
WEIGHT_CENTER = 3

THREE_PIECES = WIN_LENGTH - 1
TWO_PIECES = WIN_LENGTH - 2


def make_window(
    row: int, col: int, row_step: int, col_step: int
) -> List[Cell]:
    """Başlanğıc xanadan istiqamət boyunca WIN_LENGTH xana qaytarır."""
    return [
        (row + offset * row_step, col + offset * col_step)
        for offset in range(WIN_LENGTH)
    ]


def build_windows() -> List[List[Cell]]:
    """Lövhədəki bütün dörd xanalıq pəncərələri qaytarır (69 ədəd)."""
    windows = []
    last = WIN_LENGTH - 1
    for row in range(ROWS):
        for col in range(COLUMNS):
            for row_step, col_step in DIRECTIONS:
                if is_inside(row + last * row_step, col + last * col_step):
                    windows.append(make_window(row, col, row_step, col_step))
    return windows


# Pəncərələr bir dəfə hesablanır, çünki evaluate() axtarış zamanı
# milyonlarla dəfə çağırılır.
WINDOWS = build_windows()


@dataclass
class SearchContext:
    """Axtarış parametrləri və yoxlanılan mövqe sayğacı."""

    me: int
    prune: bool = True
    nodes: int = 0


def score_window(
    values: List[int], me: int, opponent: int
) -> int:
    """Bir pəncərənin `me` baxımından evristik balını hesablayır."""
    mine = values.count(me)
    theirs = values.count(opponent)
    empty = values.count(EMPTY)
    score = 0
    if mine == THREE_PIECES and empty == WIN_LENGTH - THREE_PIECES:
        score += WEIGHT_THREE
    elif mine == TWO_PIECES and empty == WIN_LENGTH - TWO_PIECES:
        score += WEIGHT_TWO
    if theirs == THREE_PIECES and empty == WIN_LENGTH - THREE_PIECES:
        score -= WEIGHT_OPPONENT_THREE
    return score


def evaluate(board: Board, me: int) -> int:
    """Dərinlik limitində vəziyyətin evristik balı (`me` baxımından)."""
    opponent = other_player(me)
    middle = COLUMNS // 2
    score = WEIGHT_CENTER * sum(
        1 for row in board.grid if row[middle] == me
    )
    for window in WINDOWS:
        values = [board.grid[row][col] for row, col in window]
        score += score_window(values, me, opponent)
    return score


def terminal_score(
    board: Board, depth: int, me: int
) -> Optional[float]:
    """Axtarışın dayandığı vəziyyət üçün bal, əks halda None."""
    if board.winner is not None:
        # Qalan dərinlik əlavə olunur ki, daha tez qələbə üstün tutulsun.
        score = WIN_SCORE + depth
        return score if board.winner == me else -score
    if board.is_draw():
        return 0
    if depth == 0:
        return evaluate(board, me)
    return None


def is_improvement(candidate: float, best: float, maximizing: bool) -> bool:
    """Namizəd bal cari ən yaxşıdan daha yaxşıdırmı?"""
    return candidate > best if maximizing else candidate < best


def update_bounds(
    alpha: float, beta: float, best: float, maximizing: bool
) -> Tuple[float, float]:
    """Alfa-beta hüdudlarını ən yaxşı balla yeniləyir."""
    if maximizing:
        return max(alpha, best), beta
    return alpha, min(beta, best)


def minimax(
    board: Board,
    depth: int,
    alpha: float,
    beta: float,
    maximizing: bool,
    context: SearchContext,
) -> Tuple[float, Optional[int]]:
    """(bal, ən yaxşı sütun) qaytarır; `context.me` kompüterdir."""
    context.nodes += 1
    score = terminal_score(board, depth, context.me)
    if score is not None:
        return score, None
    moves = board.valid_moves()
    best_col = moves[0]
    best = -INFINITY if maximizing else INFINITY
    for col in moves:
        board.play(col)
        child, _ = minimax(
            board, depth - 1, alpha, beta, not maximizing, context
        )
        board.undo()
        if is_improvement(child, best, maximizing):
            best, best_col = child, col
        alpha, beta = update_bounds(alpha, beta, best, maximizing)
        if context.prune and alpha >= beta:
            break
    return best, best_col


def search(
    board: Board, depth: int = DEFAULT_DEPTH, prune: bool = True
) -> Tuple[float, Optional[int], int]:
    """(bal, sütun, yoxlanılan_mövqe_sayı) qaytarır."""
    context = SearchContext(me=board.player, prune=prune)
    score, col = minimax(
        board, depth, -INFINITY, INFINITY, True, context
    )
    return score, col, context.nodes


def column_scores(
    board: Board, depth: int = DEFAULT_DEPTH
) -> Dict[int, float]:
    """Debug: hər sütun üçün dəqiq bal {sütun(1-7): bal}.

    Sual 11 üçün istifadə olunur.
    """
    context = SearchContext(me=board.player)
    scores = {}
    for col in board.valid_moves():
        board.play(col)
        score, _ = minimax(
            board, depth - 1, -INFINITY, INFINITY, False, context
        )
        board.undo()
        scores[col + 1] = score
    return dict(sorted(scores.items()))


def random_move(board: Board) -> int:
    """Mümkün sütunlardan təsadüfi birini seçir (Asan səviyyə)."""
    return random.choice(board.valid_moves())


def find_winning_column(board: Board, player: int) -> Optional[int]:
    """`player` dərhal qalib gələ biləcəyi sütunu qaytarır."""
    for col in board.valid_moves():
        if board.would_win(col, player):
            return col
    return None


def medium_move(board: Board) -> int:
    """Qazan, bloklа, yoxsa mərkəzə ən yaxın sütunu seç (Orta)."""
    me = board.player
    # Öz qələbəmiz rəqibi bloklamaqdan əvvəl yoxlanılır, çünki oyunu
    # dərhal bitirmək həmişə daha yaxşıdır.
    for player in (me, other_player(me)):
        col = find_winning_column(board, player)
        if col is not None:
            return col
    return board.valid_moves()[0]


def hard_move(board: Board, depth: int = DEFAULT_DEPTH) -> int:
    """Alfa-beta axtarışı ilə ən yaxşı sütunu seçir (Çətin)."""
    return search(board, depth)[1]


def choose_move(
    board: Board, level: int, depth: int = DEFAULT_DEPTH
) -> int:
    """Çətinlik səviyyəsinə uyğun kompüter gedişini seçir."""
    if level == MODE_EASY:
        return random_move(board)
    if level == MODE_MEDIUM:
        return medium_move(board)
    return hard_move(board, depth)


# ---------------------------------------------------------------------
# 3. Qrafik interfeys (tkinter)
# ---------------------------------------------------------------------
CELL_SIZE = 90
DISC_MARGIN = 9
DISC_RADIUS = CELL_SIZE / 2 - DISC_MARGIN
CANVAS_WIDTH = COLUMNS * CELL_SIZE
# Əlavə yuxarı sətir diskin düşməzdən əvvəl dayandığı sahədir.
CANVAS_HEIGHT = (ROWS + 1) * CELL_SIZE

PLAYER_COLORS = {PLAYER_ONE: "#ef4444", PLAYER_TWO: "#facc15"}
BACKGROUND_COLOR = "#0f172a"
BOARD_COLOR = "#1d4ed8"
HOLE_COLOR = "#0b1226"
TEXT_COLOR = "#cbd5e1"
BUTTON_COLOR = "#334155"
ACCENT_COLOR = "#2563eb"
NEW_GAME_COLOR = "#475569"
WIN_OUTLINE_COLOR = "white"
WIN_OUTLINE_WIDTH = 5

FONT_FAMILY = "Segoe UI"
TITLE_FONT = (FONT_FAMILY, 26, "bold")
STATUS_FONT = (FONT_FAMILY, 14)
BUTTON_FONT = (FONT_FAMILY, 11, "bold")

MODE_BUTTONS = (
    ("2 oyunçu", MODE_TWO_PLAYERS),
    ("Asan", MODE_EASY),
    ("Orta", MODE_MEDIUM),
    ("Çətin", MODE_HARD),
)

DROP_START_SPEED = 4.0
DROP_ACCELERATION = 2.2
FRAME_DELAY_MS = 16
AI_DELAY_MS = 250

FULL_COLUMN_MESSAGE = "Bu sütun doludur, başqa sütun seç"


def cell_center(index: int) -> float:
    """Xana indeksinin piksel mərkəzini qaytarır."""
    return index * CELL_SIZE + CELL_SIZE / 2


def disc_box(center_x: float, center_y: float) -> Tuple[float, ...]:
    """Diskin sərhəd düzbucaqlısının koordinatlarını qaytarır."""
    return (
        center_x - DISC_RADIUS,
        center_y - DISC_RADIUS,
        center_x + DISC_RADIUS,
        center_y + DISC_RADIUS,
    )


def column_from_event(event: Any) -> int:
    """Siçan hadisəsini lövhə daxilindəki sütun indeksinə çevirir."""
    return max(0, min(COLUMNS - 1, int(event.x // CELL_SIZE)))


def make_button(
    parent: Any, text: str, command: Callable[[], None],
    bg: str = BUTTON_COLOR,
) -> Any:
    """Vahid üslubda düymə yaradır."""
    return tk.Button(
        parent, text=text, command=command, font=BUTTON_FONT,
        fg="white", bg=bg, activebackground=ACCENT_COLOR,
        activeforeground="white", relief="flat", bd=0,
        padx=14, pady=6, cursor="hand2",
    )


class App:
    """Connect 4 qrafik pəncərəsi və siçan hadisələrinin idarəsi."""

    def __init__(self, root: "tk.Tk") -> None:
        """Pəncərəni qurur və yeni oyun başladır."""
        self.root = root
        root.title("Connect 4")
        root.configure(bg=BACKGROUND_COLOR)
        root.resizable(False, False)
        self.mode = MODE_HARD
        self.hover: Optional[int] = None
        self.busy = False
        self.board = Board()
        self.mode_buttons: Dict[int, Any] = {}
        self._build_header()
        self._build_mode_bar()
        self._build_canvas()
        self.new_game()

    def _build_header(self) -> None:
        """Başlıq və vəziyyət yazısını yaradır."""
        title = tk.Label(
            self.root, text="CONNECT 4", font=TITLE_FONT,
            fg="white", bg=BACKGROUND_COLOR,
        )
        title.pack(pady=(14, 0))
        self.status = tk.Label(
            self.root, font=STATUS_FONT, fg=TEXT_COLOR, bg=BACKGROUND_COLOR
        )
        self.status.pack(pady=6)

    def _build_mode_bar(self) -> None:
        """Rejim düymələrini və «Yeni oyun» düyməsini yaradır."""
        bar = tk.Frame(self.root, bg=BACKGROUND_COLOR)
        bar.pack()
        for text, mode in MODE_BUTTONS:
            button = make_button(
                bar, text, lambda chosen=mode: self.set_mode(chosen)
            )
            button.pack(side="left", padx=4, pady=4)
            self.mode_buttons[mode] = button
        restart = make_button(
            bar, "↻ Yeni oyun", self.new_game, bg=NEW_GAME_COLOR
        )
        restart.pack(side="left", padx=(14, 0))

    def _build_canvas(self) -> None:
        """Lövhə kanvasını yaradır və siçan hadisələrini bağlayır."""
        self.canvas = tk.Canvas(
            self.root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
            bg=BACKGROUND_COLOR, highlightthickness=0,
        )
        self.canvas.pack(padx=20, pady=(6, 20))
        self.canvas.bind("<Motion>", self.on_move)
        self.canvas.bind("<Leave>", self.on_leave)
        self.canvas.bind("<Button-1>", self.on_click)

    def set_mode(self, mode: int) -> None:
        """Rejimi dəyişir və yeni oyun başladır."""
        self.mode = mode
        self.new_game()

    def new_game(self) -> None:
        """Lövhəni sıfırlayır və düymələrin rəngini yeniləyir."""
        self.board, self.busy, self.hover = Board(), False, None
        for mode, button in self.mode_buttons.items():
            is_selected = mode == self.mode
            button.configure(bg=ACCENT_COLOR if is_selected else BUTTON_COLOR)
        self.draw()
        self.update_status()

    def is_ai_turn(self) -> bool:
        """Növbənin kompüterdə olub-olmadığını deyir."""
        return (
            self.mode != MODE_TWO_PLAYERS
            and self.board.player == PLAYER_TWO
        )

    def can_human_move(self) -> bool:
        """İnsan oyunçunun hazırda gediş edə biləcəyini yoxlayır."""
        return (
            not self.busy
            and not self.board.is_game_over()
            and not self.is_ai_turn()
        )

    def status_text(self) -> str:
        """Oyunun cari vəziyyətinə uyğun yazını qaytarır."""
        board = self.board
        if board.winner is not None:
            return victory_message(board.winner)
        if board.is_draw():
            return "Heç-heçə!"
        if self.is_ai_turn():
            return "Kompüter düşünür…"
        return f"{PLAYER_NAMES[board.player]} oyunçunun növbəsidir"

    def update_status(self, text: Optional[str] = None) -> None:
        """Vəziyyət yazısını yeniləyir; qalib olarsa onun rəngində."""
        winner = self.board.winner
        if text is None:
            text = self.status_text()
        color = PLAYER_COLORS[winner] if winner is not None else TEXT_COLOR
        self.status.configure(text=text, fg=color)

    def draw(self) -> None:
        """Lövhəni və (lazım olarsa) üzərindəki disk önizləməsini çəkir."""
        self.canvas.delete("all")
        self.canvas.create_rectangle(
            0, CELL_SIZE, CANVAS_WIDTH, CANVAS_HEIGHT,
            fill=BOARD_COLOR, outline="",
        )
        self._draw_cells()
        self._draw_hover_disc()

    def _draw_cells(self) -> None:
        """Bütün xanaları çəkir; qalib xətt ağ haşiyə alır."""
        winning = set(self.board.win_cells)
        for row in range(ROWS):
            for col in range(COLUMNS):
                self._draw_cell(row, col, (row, col) in winning)

    def _draw_cell(self, row: int, col: int, highlighted: bool) -> None:
        """Tək xananı (boş deşik və ya disk) çəkir."""
        value = self.board.grid[row][col]
        box = disc_box(cell_center(col), cell_center(row + 1))
        self.canvas.create_oval(
            *box,
            fill=PLAYER_COLORS.get(value, HOLE_COLOR),
            outline=WIN_OUTLINE_COLOR if highlighted else "",
            width=WIN_OUTLINE_WIDTH if highlighted else 0,
        )

    def _draw_hover_disc(self) -> None:
        """Siçanın üzərindəki sütunun başında disk önizləməsi çəkir."""
        if self.hover is None or not self.can_human_move():
            return
        box = disc_box(cell_center(self.hover), cell_center(0))
        self.canvas.create_oval(
            *box, fill=PLAYER_COLORS[self.board.player], outline=""
        )

    def animate_drop(
        self, col: int, row: int, color: str, on_done: Callable[[], None]
    ) -> None:
        """Diskin düşmə animasiyasını göstərir, sonda `on_done` çağırır."""
        center_x = cell_center(col)
        target_y = cell_center(row + 1)
        y = cell_center(0)
        speed = DROP_START_SPEED
        item = self.canvas.create_oval(
            *disc_box(center_x, y), fill=color, outline=""
        )

        def step() -> None:
            """Animasiyanın bir kadrını icra edir."""
            nonlocal y, speed
            speed += DROP_ACCELERATION
            y = min(y + speed, target_y)
            self.canvas.coords(item, *disc_box(center_x, y))
            if y >= target_y:
                self.canvas.delete(item)
                on_done()
            else:
                self.root.after(FRAME_DELAY_MS, step)

        step()

    def on_leave(self, _event: Any) -> None:
        """Siçan kanvasdan çıxanda önizləməni silir."""
        self._set_hover(None)

    def _set_hover(self, col: Optional[int]) -> None:
        """Önizləmə sütununu dəyişib lövhəni yenidən çəkir."""
        self.hover = col
        self.draw()

    def on_move(self, event: Any) -> None:
        """Siçan hərəkət edəndə önizləmə sütununu yeniləyir."""
        if self.can_human_move():
            self._set_hover(column_from_event(event))

    def on_click(self, event: Any) -> None:
        """Klikə görə insan gedişini icra edir."""
        if not self.can_human_move():
            return
        col = column_from_event(event)
        if not self.board.is_valid_move(col):
            self.update_status(FULL_COLUMN_MESSAGE)
            return
        self.make_move(col)

    def make_move(self, col: int) -> None:
        """Diski animasiya ilə atır; bitdikdə gedişi tətbiq edir."""
        self.busy = True
        self.draw()
        row = self.board.next_free_row(col)
        color = PLAYER_COLORS[self.board.player]
        self.animate_drop(col, row, color, lambda: self._finish_move(col))

    def _finish_move(self, col: int) -> None:
        """Animasiya bitəndən sonra gedişi lövhəyə yazır."""
        self.board.play(col)
        self.busy = False
        self.draw()
        self.update_status()
        if self.is_ai_turn() and not self.board.is_game_over():
            # Kompüter gecikmə ilə oynayır ki, insan gedişi görə bilsin.
            self.busy = True
            self.root.after(AI_DELAY_MS, self.run_ai)

    def run_ai(self) -> None:
        """Kompüterin gedişini seçib icra edir."""
        col = choose_move(self.board, self.mode)
        self.busy = False
        self.make_move(col)


def run_gui() -> None:
    """Qrafik pəncərəni açıb hadisə dövrəsini başladır."""
    root = tk.Tk()
    App(root)
    root.mainloop()


# ---------------------------------------------------------------------
# 4. Terminal rejimi
# ---------------------------------------------------------------------
ANSI_RESET = "\033[0m"
MODE_MENU = "1) 2 oyunçu   2) Asan   3) Orta   4) Çətin"
MODE_CHOICES = tuple(str(index + 1) for index in range(len(MODE_BUTTONS)))
QUIT_COMMAND = "q"


class QuitGame(Exception):
    """İstifadəçi oyundan çıxmaq istədikdə qaldırılır."""


def colorize(symbol: str, ansi_code: str) -> str:
    """Simvolu ANSI rəng kodu ilə əhatə edir."""
    return f"{ansi_code}{symbol}{ANSI_RESET}"


CLI_SYMBOLS = {
    EMPTY: colorize("·", "\033[90m"),
    PLAYER_ONE: colorize("●", "\033[91m"),
    PLAYER_TWO: colorize("●", "\033[93m"),
}


def configure_terminal() -> None:
    """Terminalda ANSI rənglərini və UTF-8 çıxışını aktivləşdirir."""
    # Boş əmr Windows konsolunda ANSI kodlarının işləməsini açır.
    os.system("")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def print_board(board: Board) -> None:
    """Lövhəni sütun nömrələri ilə terminala çap edir."""
    numbers = "   ".join(str(col + 1) for col in range(COLUMNS))
    print("\n  " + numbers)
    for row in board.grid:
        print("│ " + " │ ".join(CLI_SYMBOLS[cell] for cell in row) + " │")
    print("└" + "───┴" * (COLUMNS - 1) + "───┘")


def ask_game_mode() -> int:
    """İstifadəçidən rejim soruşur və rejim nömrəsini qaytarır."""
    print(MODE_MENU)
    while True:
        answer = input(f"Rejim seç (1-{len(MODE_CHOICES)}): ").strip()
        if answer in MODE_CHOICES:
            # Menyu 1-dən, rejim sabitləri isə 0-dan başlayır.
            return int(answer) - 1
        print("Yanlış seçim.")


def parse_column(text: str) -> Optional[int]:
    """Daxiletməni sıfırdan başlayan sütuna çevirir, uyğun deyilsə None."""
    # isdecimal() yalnız int()-in qəbul etdiyi rəqəmləri keçirir; isdigit()
    # isə «²» kimi simvollarda proqramı çökdürərdi.
    if not text.isdecimal():
        return None
    number = int(text)
    if 1 <= number <= COLUMNS:
        return number - 1
    return None


def ask_column(board: Board) -> int:
    """Etibarlı sütun alınana qədər soruşur; `q` çıxış deməkdir."""
    prompt = (
        f"{PLAYER_NAMES[board.player]} - sütun "
        f"(1-{COLUMNS}, {QUIT_COMMAND} = çıxış): "
    )
    while True:
        answer = input(prompt).strip().lower()
        if answer == QUIT_COMMAND:
            raise QuitGame
        col = parse_column(answer)
        if col is None:
            print(f"1-{COLUMNS} arası rəqəm yaz.")
        elif not board.is_valid_move(col):
            print("Bu sütun doludur.")
        else:
            return col


def choose_cli_move(board: Board, mode: int) -> int:
    """Növbəyə görə kompüterin və ya insanın gedişini alır."""
    if mode != MODE_TWO_PLAYERS and board.player == PLAYER_TWO:
        col = choose_move(board, mode)
        print(f"Kompüter {col + 1}-ci sütunu seçdi")
        return col
    return ask_column(board)


def play_cli_game(board: Board, mode: int) -> None:
    """Oyun bitənə qədər lövhəni çəkib gedişləri icra edir."""
    while True:
        print_board(board)
        if board.is_game_over():
            return
        board.play(choose_cli_move(board, mode))


def print_result(board: Board) -> None:
    """Oyunun nəticəsini (qalib və ya heç-heçə) çap edir."""
    if board.winner is not None:
        print(victory_message(board.winner))
    else:
        print("Heç-heçə!")


def run_cli() -> None:
    """Terminal oyununu işə salır; çıxışı səliqəli idarə edir."""
    try:
        mode = ask_game_mode()
        board = Board()
        play_cli_game(board, mode)
        print_result(board)
    except (QuitGame, EOFError, KeyboardInterrupt):
        print("\nOyundan çıxıldı.")


# ---------------------------------------------------------------------
# 5. Testlər
# ---------------------------------------------------------------------
def snapshot(board: Board) -> Tuple[Any, ...]:
    """Lövhənin müqayisə üçün müstəqil surətini qaytarır."""
    grid_copy = [row[:] for row in board.grid]
    return grid_copy, board.player, board.moves, board.heights[:]


def build_almost_full_board() -> Board:
    """41 gedişli lövhə qurur: yalnız sağ üst xana boşdur."""
    pattern = [
        PLAYER_ONE, PLAYER_ONE, PLAYER_TWO, PLAYER_TWO,
        PLAYER_ONE, PLAYER_ONE, PLAYER_TWO,
    ]
    board = Board()
    for row in range(ROWS):
        for col in range(COLUMNS):
            owner = pattern[col]
            # Növbələşən sətirlər heç bir şaquli xətt yaranmasının
            # qarşısını alır.
            is_flipped = row % 2 == 1
            board.grid[row][col] = other_player(owner) if is_flipped else owner
    board.grid[0][COLUMNS - 1] = EMPTY
    board.heights = [ROWS] * (COLUMNS - 1) + [ROWS - 1]
    board.moves, board.player = ROWS * COLUMNS - 1, PLAYER_TWO
    return board


class WinTests(unittest.TestCase):
    """Dörd istiqamətdə qalibiyyət yoxlamalarının testləri."""

    def test_horizontal(self) -> None:
        """Üfüqi dörd disk qələbə verir."""
        board = Board.from_moves([0, 0, 1, 1, 2, 2, 3])
        self.assertEqual(board.winner, PLAYER_ONE)

    def test_vertical(self) -> None:
        """Şaquli dörd disk qələbə verir."""
        board = Board.from_moves([0, 1, 0, 1, 0, 1, 0])
        self.assertEqual(board.winner, PLAYER_ONE)

    def test_diagonal_up(self) -> None:
        """Yuxarı diaqonal xətt qələbə verir."""
        board = Board.from_moves([0, 1, 1, 2, 3, 2, 2, 3, 6, 3, 3])
        self.assertEqual(board.winner, PLAYER_ONE)
        expected = [(2, 3), (3, 2), (4, 1), (5, 0)]
        self.assertEqual(board.win_cells, expected)

    def test_diagonal_down(self) -> None:
        """Aşağı diaqonal xətt qələbə verir."""
        board = Board.from_moves([6, 5, 5, 4, 3, 4, 4, 3, 0, 3, 3])
        self.assertEqual(board.winner, PLAYER_ONE)
        expected = [(2, 3), (3, 4), (4, 5), (5, 6)]
        self.assertEqual(board.win_cells, expected)

    def test_win_with_middle_disc(self) -> None:
        """Xəttin ortasına qoyulan disk də qələbə verir."""
        board = Board.from_moves([0, 0, 1, 1, 3, 3, 2])
        self.assertEqual(board.winner, PLAYER_ONE)

    def test_no_wraparound_at_edges(self) -> None:
        """Lövhənin kənarından keçən xətt qələbə sayılmır."""
        board = Board.from_moves([4, 4, 5, 5, 6, 6, 0])
        self.assertIsNone(board.winner)

    def test_three_in_row_is_not_win(self) -> None:
        """Üç disk qələbə deyil."""
        board = Board.from_moves([0, 0, 1, 1, 2, 2])
        self.assertIsNone(board.winner)


class RuleTests(unittest.TestCase):
    """Oyun qaydalarının testləri."""

    def test_gravity(self) -> None:
        """Disk həmişə sütunun ən aşağı boş xanasına düşür."""
        board = Board()
        self.assertEqual(board.play(3), ROWS - 1)
        self.assertEqual(board.play(3), ROWS - 2)

    def test_full_column_rejected(self) -> None:
        """Dolu sütuna gediş rədd edilir."""
        board = Board.from_moves([0] * ROWS)
        self.assertFalse(board.is_valid_move(0))
        self.assertNotIn(0, board.valid_moves())
        with self.assertRaises(ValueError):
            board.play(0)

    def test_invalid_column_rejected(self) -> None:
        """Aralıqdan kənar sütun rədd edilir."""
        board = Board()
        for bad_column in (-1, COLUMNS, 100):
            self.assertFalse(board.is_valid_move(bad_column))
            with self.assertRaises(ValueError):
                board.play(bad_column)

    def test_undo_restores_state(self) -> None:
        """undo() lövhəni gedişdən əvvəlki vəziyyətə qaytarır."""
        board = Board.from_moves([3, 3, 4])
        before = snapshot(board)
        board.play(2)
        board.undo()
        self.assertEqual(before, snapshot(board))

    def test_draw_on_42nd_move(self) -> None:
        """Son xana dolanda və qalib olmayanda heç-heçə elan olunur."""
        board = build_almost_full_board()
        for row in range(ROWS):
            for col in range(COLUMNS):
                if board.grid[row][col] != EMPTY:
                    self.assertEqual(board.find_line(row, col), [])
        self.assertFalse(board.is_draw())
        board.play(COLUMNS - 1)
        self.assertTrue(board.is_draw())
        self.assertIsNone(board.winner)
        self.assertTrue(board.is_game_over())


class AITests(unittest.TestCase):
    """Kompüter oyunçusunun testləri."""

    WIN_IN_ONE = [0, 0, 1, 1, 2, 2]
    MUST_BLOCK = [0, 6, 1, 6, 2]
    RANDOM_TRIALS = 50

    def test_medium_takes_win(self) -> None:
        """Orta səviyyə dərhal qələbə gətirən gedişi seçir."""
        board = Board.from_moves(self.WIN_IN_ONE)
        self.assertEqual(medium_move(board), 3)

    def test_medium_blocks(self) -> None:
        """Orta səviyyə rəqibin qələbəsini bloklayır."""
        board = Board.from_moves(self.MUST_BLOCK)
        self.assertEqual(medium_move(board), 3)

    def test_medium_prefers_center(self) -> None:
        """Təhlükə yoxdursa orta səviyyə mərkəzi seçir."""
        self.assertEqual(medium_move(Board()), 3)

    def test_hard_takes_win_and_blocks(self) -> None:
        """Çətin səviyyə qələbəni alır və təhlükəni bloklayır."""
        win_board = Board.from_moves(self.WIN_IN_ONE)
        block_board = Board.from_moves(self.MUST_BLOCK)
        self.assertEqual(choose_move(win_board, MODE_HARD, depth=4), 3)
        self.assertEqual(choose_move(block_board, MODE_HARD, depth=4), 3)

    def test_random_move_is_valid(self) -> None:
        """Təsadüfi gediş həmişə etibarlı sütundur."""
        board = Board.from_moves([0] * ROWS)
        for _ in range(self.RANDOM_TRIALS):
            self.assertTrue(board.is_valid_move(choose_move(board, MODE_EASY)))

    def test_pruning_same_result_fewer_nodes(self) -> None:
        """Budama nəticəni dəyişmir, mövqe sayını azaldır."""
        board = Board.from_moves([3, 3, 4, 2])
        pruned_score, pruned_col, pruned_nodes = search(board, 4, prune=True)
        full_score, full_col, full_nodes = search(board, 4, prune=False)
        self.assertEqual((pruned_score, pruned_col), (full_score, full_col))
        self.assertLess(pruned_nodes, full_nodes)

    def test_evaluate_rewards_center(self) -> None:
        """Mərkəz sütunu kənar sütundan yüksək bal alır."""
        center = evaluate(Board.from_moves([3]), PLAYER_ONE)
        edge = evaluate(Board.from_moves([0]), PLAYER_ONE)
        self.assertGreater(center, edge)

    def test_search_leaves_board_unchanged(self) -> None:
        """Axtarış başa çatanda lövhə əvvəlki kimi qalır."""
        board = Board.from_moves([3, 4, 3])
        before = snapshot(board)
        search(board, 4)
        self.assertEqual(before, snapshot(board))


def run_tests() -> None:
    """Bütün unit testləri ətraflı rejimdə işlədir."""
    unittest.main(module=__name__, argv=[sys.argv[0], "-v"])


# ---------------------------------------------------------------------
# 6. Benchmark
# ---------------------------------------------------------------------
BENCHMARK_OPENING = (3, 3, 4, 2)
BENCHMARK_DEPTHS = (4, 5, 6)
UNPRUNED_MAX_DEPTH = 5


def print_benchmark_header() -> None:
    """Benchmark cədvəlinin başlıq sətrini çap edir."""
    print(
        f"{'dərinlik':>8} {'pruning':>8} {'mövqe sayı':>12} "
        f"{'vaxt (s)':>9}  seçilən sütun"
    )


def print_benchmark_row(board: Board, depth: int, prune: bool) -> None:
    """Bir axtarışı ölçüb nəticəni cədvəl sətri kimi çap edir."""
    start = time.perf_counter()
    score, col, nodes = search(board, depth, prune)
    elapsed = time.perf_counter() - start
    print(
        f"{depth:>8} {str(prune):>8} {nodes:>12} {elapsed:>9.2f}  "
        f"{col + 1} (bal {score})"
    )


def run_benchmark() -> None:
    """Budamalı və budamasız axtarışın sürətini müqayisə edir."""
    board = Board.from_moves(BENCHMARK_OPENING)
    print_benchmark_header()
    for depth in BENCHMARK_DEPTHS:
        for prune in (True, False):
            # Budamasız axtarış böyük dərinlikdə həddindən artıq yavaşdır.
            if not prune and depth > UNPRUNED_MAX_DEPTH:
                continue
            print_benchmark_row(board, depth, prune)


# ---------------------------------------------------------------------
# Giriş nöqtəsi
# ---------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> None:
    """Komanda sətri arqumentlərinə görə rejimi seçib işə salır."""
    args = sys.argv[1:] if argv is None else list(argv)
    configure_terminal()
    if "--test" in args:
        run_tests()
    elif "--bench" in args:
        run_benchmark()
    elif "--cli" in args or tk is None:
        run_cli()
    else:
        run_gui()


if __name__ == "__main__":
    main()

"""Launch the Slate Five desktop game with `python gui.py`."""

from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic
import tkinter as tk

from bot import BOT_NAME, get_move, swap2_propose, swap2_respond, swap2_final_choice
from game import BLACK, WHITE, SIZE, Match


BG = "#171b1b"
PANEL = "#202626"
EDGE = "#393f3c"
TEXT = "#f3eee3"
MUTED = "#b9c0b8"
ACCENT = "#e1a483"
BOARD = "#c5ac87"
BOARD_EDGE = "#6a6252"
GRID = "#73634e"
INK = "#262b2b"
IVORY = "#f7efe0"
COLUMNS = "ABCDEFGHJKLMNOP"
ROOT = Path(__file__).resolve().parents[2]
BOT_TIMEOUT = 1.0
OWN_BOT = {
    "name": BOT_NAME, "get_move": get_move, "swap2_propose": swap2_propose,
    "swap2_respond": swap2_respond, "swap2_final_choice": swap2_final_choice,
}


def opponents():
    """Use the tournament's loader for neighbouring bot submissions."""
    bots = {BOT_NAME: OWN_BOT}
    tournament = ROOT / "tic-tac-toe" / "tournament.py"
    if not tournament.is_file():
        return bots
    spec = spec_from_file_location("slate_tournament", tournament)
    if spec is None or spec.loader is None:
        return bots
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    for pattern in module.BOTS_PATTERNS:
        for bot in module.load_bots(str(ROOT / pattern)):
            if bot["id"] != "matiss_pilans":
                label = bot["name"]
                if label in bots:
                    label += " (" + bot["id"] + ")"
                bots[label] = bot
    return bots


def label(parent, text="", *, fg=TEXT, bg=BG, font=("Segoe UI", 11), **options):
    return tk.Label(parent, text=text, fg=fg, bg=bg, font=font, **options)


def button(parent, title, callback, *, primary=False):
    return tk.Button(
        parent, text=title, command=callback, bg=ACCENT if primary else "#2d3533",
        fg=INK if primary else TEXT, activebackground="#f0be9e" if primary else "#404a46",
        activeforeground=INK if primary else TEXT, disabledforeground="#9aa39b",
        bd=0, padx=12, pady=8, cursor="hand2", font=("Segoe UI", 10, "bold"),
        highlightthickness=1, highlightbackground=EDGE, highlightcolor=ACCENT,
    )


class SlateFive:
    def __init__(self, root):
        self.root = root
        self.root.title("Slate Five | Piecu rindā")
        self.root.geometry("1100x800")
        self.root.minsize(795, 655)
        self.root.configure(bg=BG)
        self.bots = opponents()
        self.bot_choice = tk.StringVar(value=BOT_NAME)
        self.first_choice = tk.StringVar(value="Es sāku")
        self.workers = ThreadPoolExecutor(max_workers=2)
        self.generation = 0
        self.future = None
        self.poll_id = None
        self.closed = False
        self.match = None
        self.error = None
        self.hover = None
        self.keyboard = None
        self._build()
        self.new_game()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=25, pady=(15, 12))
        left = tk.Frame(header, bg=BG)
        left.pack(side="left")
        label(left, "SLATE FIVE", fg=ACCENT, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        label(left, "Piecu rindā", font=("Georgia", 31)).pack(anchor="w")
        button(header, "Noteikumi", self.show_rules).pack(side="right", pady=7)

        workspace = tk.Frame(self.root, bg=BG)
        workspace.pack(fill="both", expand=True, padx=25, pady=(0, 18))
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(workspace, bd=0, highlightthickness=1, highlightbackground=EDGE,
                                highlightcolor=ACCENT, bg="#191e1d", takefocus=True)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 17))
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<Motion>", self.point_at)
        self.canvas.bind("<Leave>", self.clear_pointer)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<KeyPress>", self.key)
        self.canvas.bind("<FocusOut>", self.clear_pointer)
        self.canvas.bind("<FocusIn>", self.focus_board)

        rail = tk.Frame(workspace, bg=PANEL, highlightthickness=1, highlightbackground=EDGE)
        rail.grid(row=0, column=1, sticky="ns")
        rail.columnconfigure(0, minsize=263, weight=1)
        rail.rowconfigure(5, weight=1)
        settings = tk.Frame(rail, bg=PANEL, padx=14, pady=10)
        settings.grid(row=0, column=0, sticky="ew")
        self._menu(settings, "Pretinieks", self.bot_choice, list(self.bots))
        self._menu(settings, "Atklātni sāk", self.first_choice, ["Es sāku", "Bots sāk"])
        button(settings, "Jauna spēle", self.new_game, primary=True).pack(fill="x", pady=(8, 0))

        self._divider(rail, 1)
        state = tk.Frame(rail, bg=PANEL, padx=14, pady=9)
        state.grid(row=2, column=0, sticky="ew")
        self.phase_caption = label(state, fg=ACCENT, bg=PANEL, font=("Segoe UI", 9, "bold"))
        self.phase_caption.pack(anchor="w")
        self.title = label(state, bg=PANEL, font=("Georgia", 18), wraplength=232, justify="left")
        self.title.pack(anchor="w", pady=(2, 4))
        self.description = label(state, fg=MUTED, bg=PANEL, wraplength=232, justify="left")
        self.description.pack(anchor="w")
        self.palette = label(state, fg=MUTED, bg=PANEL, font=("Segoe UI", 9))
        self.palette.pack(anchor="w", pady=(6, 0))
        self.choices = tk.Frame(state, bg=PANEL)
        self.colors = tk.Frame(self.choices, bg=PANEL)
        self.colors.pack(fill="x")
        button(self.colors, "Melnie", lambda: self.choose(BLACK)).pack(side="left", expand=True, fill="x", padx=(0, 3))
        button(self.colors, "Baltie", lambda: self.choose(WHITE)).pack(side="left", expand=True, fill="x", padx=(3, 0))
        self.extra_button = button(self.choices, "Pievienot divas figūras", self.extra)

        self._divider(rail, 3)
        history = tk.Frame(rail, bg=PANEL, padx=14, pady=9)
        history.grid(row=4, column=0, sticky="ew")
        history_header = tk.Frame(history, bg=PANEL)
        history_header.pack(fill="x")
        label(history_header, "Pēdējie gājieni", bg=PANEL, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.count = label(history_header, fg=MUTED, bg=PANEL, font=("Segoe UI", 9))
        self.count.pack(side="right")
        self.history_labels = []
        for _ in range(4):
            item = label(history, fg=MUTED, bg=PANEL, font=("Consolas", 10))
            item.pack(anchor="w", pady=(2, 0))
            self.history_labels.append(item)

        label(rail, "Bulttaustiņi pārvieto kursoru · Enter liek figūru", fg=MUTED, bg=PANEL,
              font=("Segoe UI", 9), wraplength=225, justify="left").grid(
                  row=6, column=0, sticky="w", padx=14, pady=(7, 12))

    @staticmethod
    def _divider(parent, row):
        tk.Frame(parent, height=1, bg=EDGE).grid(row=row, column=0, sticky="ew")

    @staticmethod
    def _menu(parent, title, selected, choices):
        label(parent, title, fg=MUTED, bg=PANEL, font=("Segoe UI", 9)).pack(anchor="w", pady=(1, 2))
        menu = tk.OptionMenu(parent, selected, *choices)
        menu.configure(font=("Segoe UI", 10), bg="#2d3533", fg=TEXT, activebackground="#404a46",
                       activeforeground=TEXT, highlightthickness=0, bd=0, anchor="w", padx=7, pady=4)
        menu["menu"].configure(bg=PANEL, fg=TEXT, activebackground="#404a46",
                               activeforeground=TEXT, font=("Segoe UI", 10), bd=0)
        menu.pack(fill="x", pady=(0, 3))

    def new_game(self):
        if self.future and not self.future.done():
            self.future.cancel()
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
            self.poll_id = None
        self.future = None
        self.generation += 1
        self.error = None
        self.hover = self.keyboard = None
        self.selected_bot = self.bots[self.bot_choice.get()]
        self.match = Match(self.first_choice.get() == "Es sāku")
        self.refresh()

    def choose(self, symbol):
        if self.match.actor == "human" and not self.error:
            self.match.choose(symbol)
            self.refresh()

    def extra(self):
        if self.match.actor == "human" and not self.error:
            self.match.extra()
            self.refresh()

    def refresh(self):
        game = self.match
        pieces = {"X": "melno", "O": "balto"}
        labels = {
            "propose": ("SWAP2 · ATKLĀTNE", "Izvieto figūras",
                        f"Novieto {pieces.get(game.next_piece, '')} figūru. Izvietotas {len(game.moves)} no 3."),
            "respond": ("SWAP2 · LĒMUMS", "Izvēlies krāsu",
                        "Vari pārņemt krāsu vai pievienot vienu melno un vienu balto figūru."),
            "extra": ("SWAP2 · PAPILDU FIGŪRAS", "Papildini atklātni",
                      f"Novieto {pieces.get(game.next_piece, '')} figūru. Pēc tam krāsu izvēlēsies pretinieks."),
            "choose": ("SWAP2 · KRĀSU SADALE", "Izvēlies krāsu",
                       "Krāsas ir jāizvēlas pēc piecu figūru izvietošanas. Spēli turpina baltie."),
            "play": ("PAMATSPĒLE", "Tavs gājiens",
                     f"Novieto {pieces.get(game.next_piece, '')} figūru brīvā krustpunktā."),
            "finished": ("PARTIJA PABEIGTA", "Neizšķirts", "Visi krustpunkti aizņemti."),
        }
        caption, title, description = labels[game.phase]
        if game.actor == "bot":
            title, description = "Bots domā…", self.selected_bot["name"]
        if game.phase == "finished" and game.winner:
            title = "Tu uzvarēji!" if game.winner == game.human_color else "Bots uzvarēja"
            description = f"Uzvaras līnija · {len(game.line)} figūras"
        if self.error:
            title, description = "Bota kļūda", self.error
        self.phase_caption.configure(text=caption)
        self.title.configure(text=title)
        self.description.configure(text=description)
        color = {BLACK: "Tu spēlē ar melnajiem  ●", WHITE: "Tu spēlē ar baltajiem  ○"}
        self.palette.configure(text=color.get(game.human_color, "Krāsas nosaka Swap2 atklātne"))
        if game.actor == "human" and game.phase in {"respond", "choose"} and not self.error:
            self.choices.pack(fill="x", pady=(8, 0))
            if game.phase == "respond":
                self.extra_button.pack(fill="x", pady=(5, 0))
            else:
                self.extra_button.pack_forget()
        else:
            self.choices.pack_forget()
        self.count.configure(text=f"{len(game.moves)} / 225")
        recent = list(reversed(list(enumerate(game.moves, 1))[-4:]))
        for index, item in enumerate(self.history_labels):
            if index >= len(recent):
                item.configure(text="—", fg=MUTED)
                continue
            number, (r, c, piece) = recent[index]
            mark = "●" if piece == BLACK else "○"
            item.configure(text=f"{number:>3}   {mark}   {COLUMNS[c]}{SIZE - r}", fg=TEXT if not index else MUTED)
        self.draw()
        if game.actor == "bot" and not self.error and self.future is None:
            self.schedule_bot()

    def schedule_bot(self):
        game = self.match
        fn = {"propose": "swap2_propose", "respond": "swap2_respond", "choose": "swap2_final_choice", "play": "get_move"}
        args = ([row[:] for row in game.board], game.turn) if game.phase == "play" else ([row[:] for row in game.board],)
        self.bot_deadline = monotonic() + BOT_TIMEOUT
        self.future = self.workers.submit(self.selected_bot[fn[game.phase]], *args)
        self.poll_id = self.root.after(25, self.read_bot, self.generation)

    def read_bot(self, generation):
        self.poll_id = None
        if self.closed or generation != self.generation:
            return
        if not self.future.done():
            if monotonic() >= self.bot_deadline:
                self.future.cancel()
                self.future = None
                self.error = "Bots pārsniedza vienas sekundes gājiena limitu."
                self.refresh()
                return
            self.poll_id = self.root.after(25, self.read_bot, generation)
            return

        future, self.future = self.future, None
        game = self.match
        try:
            result = future.result()
            if game.phase == "propose":
                game.opening(result)
            elif game.phase == "respond":
                action = result.get("action")
                if action == "PLACE_TWO":
                    game.opening(result.get("moves"))
                elif action in {"TAKE_X", "TAKE_O"}:
                    game.choose(action[-1])
                else:
                    raise ValueError("Bots atgrieza nederīgu Swap2 izvēli.")
            elif game.phase == "choose":
                game.choose(result)
            else:
                game.place(*result)
        except Exception as exc:
            self.error = str(exc) or "Bots nevarēja pabeigt gājienu."
        self.refresh()

    def geometry(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        board_width = max(14, min(w, h) - 70)
        return (w - board_width) / 2, (h - board_width) / 2, board_width / (SIZE - 1)

    def draw(self):
        canvas = self.canvas
        canvas.delete("all")
        if self.match is None or canvas.winfo_width() < 80:
            return
        x, y, step = self.geometry()
        end = step * (SIZE - 1)
        canvas.create_rectangle(x - 21, y - 19, x + end + 24, y + end + 25, fill="#111514", outline="")
        canvas.create_rectangle(x - 22, y - 22, x + end + 22, y + end + 22, fill=BOARD, outline=BOARD_EDGE, width=2)
        for i in range(SIZE):
            d = i * step
            canvas.create_line(x, y + d, x + end, y + d, fill=GRID)
            canvas.create_line(x + d, y, x + d, y + end, fill=GRID)
            canvas.create_text(x + d, y + end + 12, text=COLUMNS[i], font=("Segoe UI", 8), fill=INK)
            canvas.create_text(x - 12, y + d, text=str(SIZE - i), font=("Segoe UI", 8), fill=INK)
        for r, c in ((3, 3), (3, 11), (7, 7), (11, 3), (11, 11)):
            cx, cy = x + c * step, y + r * step
            canvas.create_oval(cx - 2.3, cy - 2.3, cx + 2.3, cy + 2.3, fill=GRID, outline="")
        for r, c, symbol in self.match.moves:
            self.stone(x + c * step, y + r * step, step * 0.42, symbol)
        if self.match.line:
            (r1, c1), (r2, c2) = self.match.line[0], self.match.line[-1]
            canvas.create_line(x + c1 * step, y + r1 * step, x + c2 * step, y + r2 * step,
                               fill="#ec9a70", width=3, capstyle="round")
        elif self.match.moves:
            r, c, _ = self.match.moves[-1]
            cx, cy, dot = x + c * step, y + r * step, max(2, step * .09)
            canvas.create_oval(cx - dot, cy - dot, cx + dot, cy + dot, fill="#d77d59", outline="")
        cursor = self.hover if self.hover is not None else self.keyboard
        if cursor and self.can_place():
            r, c = cursor
            cx, cy = x + c * step, y + r * step
            radius = step * .43
            if self.match.vacant(r, c):
                canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                   outline=INK if self.match.next_piece == BLACK else IVORY, width=2, dash=(3, 2))
            elif self.keyboard == cursor:
                canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius, outline=ACCENT, width=2)

    def stone(self, x, y, radius, piece):
        black = piece == BLACK
        self.canvas.create_oval(x - radius + 1, y - radius + 2, x + radius + 1, y + radius + 2,
                                fill="#88745a", outline="")
        self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                fill=INK if black else IVORY, outline="#151919" if black else "#958979", width=1)
        inner = radius * .83
        self.canvas.create_arc(x - inner, y - inner, x + inner, y + inner, start=58, extent=89,
                               style="arc", outline="#626867" if black else "#fff9eb", width=1)

    def can_place(self):
        return self.match.actor == "human" and self.match.next_piece is not None and not self.error

    def cell_at(self, event):
        x, y, step = self.geometry()
        r, c = round((event.y - y) / step), round((event.x - x) / step)
        return (r, c) if 0 <= r < SIZE and 0 <= c < SIZE else None

    def point_at(self, event):
        cell = self.cell_at(event)
        if cell != self.hover:
            self.hover = cell
            self.draw()

    def clear_pointer(self, _event):
        self.hover = self.keyboard = None
        self.draw()

    def focus_board(self, _event):
        if self.keyboard is None:
            self.keyboard = (7, 7)
        self.draw()

    def click(self, event):
        self.canvas.focus_set()
        self.human_move(self.cell_at(event))

    def key(self, event):
        directions = {"Left": (0, -1), "Right": (0, 1), "Up": (-1, 0), "Down": (1, 0)}
        if event.keysym in directions:
            r, c = self.keyboard or self.hover or (7, 7)
            dr, dc = directions[event.keysym]
            self.keyboard = (max(0, min(SIZE - 1, r + dr)), max(0, min(SIZE - 1, c + dc)))
            self.hover = None
            self.draw()
            return "break"
        if event.keysym in {"Return", "space"}:
            self.human_move(self.keyboard or self.hover or (7, 7))
            return "break"
        return None

    def human_move(self, cell):
        if cell is not None and self.can_place() and self.match.vacant(*cell):
            self.match.place(*cell)
            self.refresh()

    def show_rules(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Slate Five · Noteikumi")
        dialog.configure(bg=PANEL)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        label(dialog, "Spēles noteikumi", bg=PANEL, font=("Georgia", 22)).pack(anchor="w", padx=22, pady=(16, 8))
        copy = (
            "Uzvar piecas vai vairāk tavas krāsas figūras pēc kārtas horizontāli, vertikāli vai diagonāli. "
            "Ja laukums piepildās bez uzvarētāja, ir neizšķirts.\n\n"
            "Swap2 sākumā pirmais spēlētājs izvieto melno, balto un vēl vienu melno figūru. "
            "Otrais izvēlas krāsu vai pievieno pa vienai katras krāsas figūrai, atdodot izvēli pirmajam. "
            "Pēc krāsu sadales nākamo gājienu veic baltie.\n\n"
            "Vari spēlēt ar peli vai izvēlēties laukumu ar Tab, pārvietoties ar bulttaustiņiem un likt figūru ar Enter."
        )
        label(dialog, copy, bg=PANEL, fg=MUTED, wraplength=405, justify="left").pack(padx=22)
        confirm = button(dialog, "Skaidrs", dialog.destroy, primary=True)
        confirm.pack(anchor="e", padx=22, pady=16)
        confirm.focus_set()
        dialog.bind("<Escape>", lambda _: dialog.destroy())

    def close(self):
        self.closed = True
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
        self.workers.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main():
    root = tk.Tk()
    SlateFive(root)
    root.mainloop()


if __name__ == "__main__":
    main()

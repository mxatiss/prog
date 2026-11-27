"""Conway's Game of Life with an interactive Tkinter canvas."""

import math
import tkinter as tk
from tkinter import ttk

from life_engine import PATTERNS, Simulation, centered, scatter, stroke

BG = "#19171f"
PANEL = "#22202b"
STAGE = "#15141c"
EDGE = "#403b4e"
GRID = "#242131"
TEXT = "#f3edf6"
MUTED = "#bfb6cc"
LAVENDER = "#c5b1f5"
BIRTH = "#f7b698"
FAINT = "#8370a3"
FONT = "Segoe UI"
MONO = "Consolas"
PATTERN_NOTES = {
    "Glider": "Pēc četriem soļiem pārvietojas pa diagonāli par vienu šūnu.",
    "Pulsar": "Oscilators, kas atkārtojas ik pēc trim paaudzēm.",
    "Gosper glider gun": "Ik pēc 30 paaudzēm izveido jaunu glider figūru.",
    "LW spaceship": "Kustīga figūra ar četru paaudžu periodu.",
    "Acorn": "Septiņas šūnas, no kurām izaug sarežģīta kolonija.",
    "R-pentomino": "Piecu šūnu sākumfigūra ar ilgu attīstību.",
}


def label(parent, text="", *, bg=BG, fg=TEXT, font=(FONT, 10), **options):
    return tk.Label(parent, text=text, bg=bg, fg=fg, font=font, **options)


def button(parent, title, command, *, primary=False, **options):
    return tk.Button(
        parent, text=title, command=command, bg=LAVENDER if primary else "#302b3b",
        fg=BG if primary else TEXT, disabledforeground="#a19aaf",
        activebackground="#dbcaff" if primary else "#443950",
        activeforeground=BG if primary else TEXT, bd=0,
        highlightthickness=1, highlightbackground=EDGE, highlightcolor=LAVENDER,
        font=(FONT, 10, "bold"), cursor="hand2", padx=11, pady=7, **options,
    )


def segments(cells):
    """Combine neighboring cells into runs for the smallest zoom levels."""
    rows = {}
    for x, y in cells:
        rows.setdefault(y, []).append(x)
    for y, row in rows.items():
        xs = sorted(row)
        first = end = xs[0]
        for x in xs[1:]:
            if x != end + 1:
                yield first, end, y
                first = x
            end = x
        yield first, end, y


class LifeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Dzīvības spēle | Conway’s Game of Life")
        self.root.configure(bg=BG)
        self.root.geometry("1180x800")
        self.root.minsize(850, 670)
        self.simulation = Simulation(centered(PATTERNS["Gosper glider gun"]))
        self.size = 17
        self.origin = None
        self.running = False
        self.clock = None
        self.resize_timer = None
        self.brush = "draw"
        self.placing = False
        self.pointer = None
        self.last_cell = None
        self.pan_origin = None
        self.notice = ""
        self.pattern = tk.StringVar(value="Gosper glider gun")
        self.speed = tk.IntVar(value=10)
        self.density = tk.IntVar(value=24)
        self._styles()
        self._build()
        self._bindings()
        self.sync()

    def _styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Life.TCombobox", fieldbackground="#302b3b", background="#302b3b",
                        foreground=TEXT, arrowcolor=LAVENDER, padding=5)
        style.map("Life.TCombobox", fieldbackground=[("readonly", "#302b3b")],
                  foreground=[("readonly", TEXT)], selectbackground=[("readonly", "#302b3b")],
                  selectforeground=[("readonly", TEXT)])
        style.configure("Life.Horizontal.TScale", background=LAVENDER, troughcolor="#463b56",
                        bordercolor=PANEL, lightcolor=LAVENDER, darkcolor=LAVENDER,
                        sliderlength=15)
        self.root.option_add("*TCombobox*Listbox.background", PANEL)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#4b3a5f")
        self.root.option_add("*TCombobox*Listbox.selectForeground", TEXT)

    def _build(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=24, pady=(13, 12))
        title = tk.Frame(header, bg=BG)
        title.pack(side="left")
        label(title, "KONVEJA ŠŪNU AUTOMĀTS", fg=LAVENDER, font=(MONO, 9, "bold")).pack(anchor="w")
        label(title, "Dzīvības spēle", font=("Georgia", 32)).pack(anchor="w")
        button(header, "Noteikumi", self.rules).pack(side="right")

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        field = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=EDGE)
        field.grid(row=0, column=0, sticky="nsew", padx=(0, 13))
        toolbar = tk.Frame(field, bg=PANEL)
        toolbar.pack(fill="x", padx=10, pady=7)
        self.badge = label(toolbar, bg=PANEL, fg=LAVENDER, font=(FONT, 10, "bold"))
        self.badge.pack(side="left")
        self.camera_stats = label(toolbar, bg=PANEL, fg=MUTED, font=(MONO, 9))
        self.camera_stats.pack(side="right")
        for text, action in (
            ("Ietilpināt", self.fit),
            ("+", lambda: self.zoom(1.2)),
            ("−", lambda: self.zoom(1 / 1.2)),
        ):
            button(toolbar, text, action, width=8 if text == "Ietilpināt" else 2).pack(side="right", padx=(0, 5))

        self.canvas = tk.Canvas(field, bg=STAGE, bd=0, highlightthickness=1,
                                highlightbackground=EDGE, highlightcolor=LAVENDER, takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        bottom = tk.Frame(field, bg=PANEL)
        bottom.pack(fill="x", padx=10, pady=7)
        for title, color in (("Dzīvas šūnas", LAVENDER), ("Jaundzimušās", BIRTH)):
            label(bottom, "■", bg=PANEL, fg=color, font=(FONT, 9)).pack(side="left", padx=(0, 4))
            label(bottom, title, bg=PANEL, fg=MUTED, font=(FONT, 9)).pack(side="left", padx=(0, 12))
        label(bottom, "Ritenītis · tuvināt    Labais klikšķis + vilkt · pārvietot",
              bg=PANEL, fg=MUTED, font=(FONT, 9)).pack(side="right")

        side = tk.Frame(body, bg=PANEL, width=288, highlightthickness=1, highlightbackground=EDGE)
        side.grid(row=0, column=1, sticky="ns")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)
        summary = self._section(side, 0)
        figures = tk.Frame(summary, bg=PANEL)
        figures.pack(fill="x")
        self.figures = []
        for i, name in enumerate(("Paaudze", "Dzīvas šūnas")):
            figures.columnconfigure(i, weight=1, uniform="stats")
            block = tk.Frame(figures, bg=PANEL)
            block.grid(row=0, column=i, sticky="w")
            label(block, name, bg=PANEL, fg=MUTED).pack(anchor="w")
            reading = label(block, "0", bg=PANEL, font=("Georgia", 27))
            reading.pack(anchor="w")
            self.figures.append(reading)
        self.changes = label(summary, bg=PANEL, font=(MONO, 10), fg=BIRTH)
        self.changes.pack(anchor="w", pady=(4, 0))
        self.graph = tk.Canvas(summary, width=248, height=43, bg=PANEL, bd=0, highlightthickness=0)
        self.graph.pack(fill="x", pady=(4, 0))

        actions = self._section(side, 2)
        controls = tk.Frame(actions, bg=PANEL)
        controls.pack(fill="x")
        self.play = button(controls, "Palaist", self.toggle, primary=True, width=8)
        self.play.pack(side="left", fill="x", expand=True)
        self.step_button = button(controls, "Solis", self.step_once)
        self.step_button.pack(side="left", padx=5)
        self.back_button = button(controls, "Atpakaļ", self.go_back)
        self.back_button.pack(side="right")
        self.scale(actions, "Ātrums", self.speed, 1, 30, "paaudzes/s")
        self.scale(actions, "Nejaušais blīvums", self.density, 5, 65, "%")
        row = tk.Frame(actions, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        button(row, "Nejaušs laukums", self.randomize).pack(side="left", expand=True, fill="x")
        button(row, "Notīrīt", self.clear).pack(side="right", padx=(5, 0))

        editor = self._section(side, 4)
        label(editor, "RĪKI", bg=PANEL, fg=MUTED, font=(MONO, 9, "bold")).pack(anchor="w")
        brush = tk.Frame(editor, bg=PANEL)
        brush.pack(fill="x", pady=(4, 8))
        self.draw_button = button(brush, "Zīmēt", lambda: self.select_brush("draw"))
        self.draw_button.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.erase_button = button(brush, "Dzēst", lambda: self.select_brush("erase"))
        self.erase_button.pack(side="right", expand=True, fill="x")
        label(editor, "Figūra", bg=PANEL, fg=MUTED, anchor="w").pack(fill="x")
        patterns = ttk.Combobox(editor, textvariable=self.pattern, values=tuple(PATTERNS),
                                state="readonly", style="Life.TCombobox", font=(FONT, 10))
        patterns.pack(fill="x", pady=(3, 4))
        patterns.bind("<<ComboboxSelected>>", lambda _: self.sync_pattern())
        self.pattern_note = label(editor, bg=PANEL, fg=MUTED, anchor="w", wraplength=242,
                                  justify="left", font=(FONT, 9))
        self.pattern_note.pack(fill="x")
        self.place_button = button(editor, "Ievietot figūru", self.arm_pattern)
        self.place_button.pack(fill="x", pady=(7, 0))

        side.rowconfigure(6, weight=1)
        self.status = label(side, bg=PANEL, fg=MUTED, wraplength=259, justify="left", font=(FONT, 9))
        self.status.grid(row=7, column=0, sticky="sw", padx=12, pady=(3, 10))

    @staticmethod
    def _section(side, row):
        if row:
            tk.Frame(side, bg=EDGE, height=1).grid(row=row - 1, column=0, sticky="ew")
        frame = tk.Frame(side, bg=PANEL, padx=12, pady=9)
        frame.grid(row=row, column=0, sticky="ew")
        return frame

    @staticmethod
    def scale(parent, title, variable, first, last, suffix):
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        label(row, title, bg=PANEL, fg=MUTED, font=(FONT, 9)).pack(side="left")
        reading = label(row, bg=PANEL, fg=TEXT, font=(MONO, 9))
        reading.pack(side="right")

        def update(*_):
            reading.configure(text=f"{variable.get()} {suffix}")

        variable.trace_add("write", update)
        update()
        ttk.Scale(parent, variable=variable, from_=first, to=last, orient="horizontal",
                  style="Life.Horizontal.TScale").pack(fill="x", pady=(3, 3))

    def _bindings(self):
        self.canvas.bind("<Configure>", self.resized)
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", lambda _: setattr(self, "last_cell", None))
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Leave>", self.leave)
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<Button-4>", lambda e: self.zoom(1.2, e.x, e.y))
        self.canvas.bind("<Button-5>", lambda e: self.zoom(1 / 1.2, e.x, e.y))
        for mouse_button in (2, 3):
            self.canvas.bind(f"<ButtonPress-{mouse_button}>", self.pan_start)
            self.canvas.bind(f"<B{mouse_button}-Motion>", self.pan_drag)
        for key, execute in (
            ("space", self.toggle), ("Right", self.step_once), ("Left", self.go_back),
            ("e", lambda: self.select_brush("draw" if self.brush == "erase" else "erase")),
            ("Escape", self.cancel_pattern),
        ):
            self.root.bind(f"<{key}>", lambda e, run=execute: self.shortcut(e, run))
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def sync_pattern(self):
        self.pattern_note.configure(text=PATTERN_NOTES[self.pattern.get()])
        if self.placing:
            self.draw()

    def resized(self, event):
        if self.origin is None:
            self.origin = (event.width / 2, event.height / 2)
        if self.resize_timer is not None:
            self.root.after_cancel(self.resize_timer)
        self.resize_timer = self.root.after_idle(self.resize_draw)

    def resize_draw(self):
        self.resize_timer = None
        self.draw()

    def world(self, x, y):
        ox, oy = self.origin
        return math.floor((x - ox) / self.size), math.floor((y - oy) / self.size)

    def screen(self, x, y):
        ox, oy = self.origin
        return ox + x * self.size, oy + y * self.size

    def fit(self):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        cells = self.simulation.frame.cells
        if not cells:
            self.size = 17
            self.origin = (w / 2, h / 2)
        else:
            xs, ys = zip(*cells)
            left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
            self.size = max(1, min(30, (w - 50) / (right - left + 1), (h - 50) / (bottom - top + 1)))
            self.origin = (w / 2 - (left + right + 1) * self.size / 2,
                           h / 2 - (top + bottom + 1) * self.size / 2)
        self.draw()

    def zoom(self, multiplier, px=None, py=None):
        if self.origin is None:
            return
        px = self.canvas.winfo_width() / 2 if px is None else px
        py = self.canvas.winfo_height() / 2 if py is None else py
        ox, oy = self.origin
        previous = self.size
        self.size = max(1, min(55, previous * multiplier))
        self.origin = (px - (px - ox) * self.size / previous, py - (py - oy) * self.size / previous)
        self.draw()

    def wheel(self, event):
        if event.delta:
            self.zoom(1.2 if event.delta > 0 else 1 / 1.2, event.x, event.y)
        return "break"

    def pan_start(self, event):
        self.pan_origin = (event.x, event.y, self.origin)

    def pan_drag(self, event):
        if self.pan_origin:
            x, y, (ox, oy) = self.pan_origin
            self.origin = (ox + event.x - x, oy + event.y - y)
            self.draw()

    def select_brush(self, brush):
        self.brush = brush
        self.cancel_pattern()
        self.notice = ""
        self.sync()

    def arm_pattern(self):
        self.pause()
        self.placing = not self.placing
        self.notice = ""
        self.sync()
        self.draw()

    def cancel_pattern(self):
        self.placing = False
        self.sync()
        self.draw()

    def motion(self, event):
        if self.placing:
            cell = self.world(event.x, event.y)
            if cell != self.pointer:
                self.pointer = cell
                self.draw()

    def leave(self, _):
        self.pointer = None
        if self.placing:
            self.draw()

    def press(self, event):
        self.canvas.focus_set()
        self.pause()
        self.notice = ""
        cell = self.world(event.x, event.y)
        if self.placing:
            self.simulation.edit(centered(PATTERNS[self.pattern.get()], cell))
            self.placing = False
        else:
            self.last_cell = cell
            self.simulation.edit((cell,), erase=self.brush == "erase" or bool(event.state & 1))
        self.sync()
        self.draw()

    def drag(self, event):
        if self.last_cell is not None:
            cell = self.world(event.x, event.y)
            if cell != self.last_cell:
                self.simulation.edit(stroke(self.last_cell, cell), erase=self.brush == "erase" or bool(event.state & 1))
                self.last_cell = cell
                self.sync()
                self.draw()

    def clear(self):
        self.pause()
        self.placing = False
        self.simulation.reset()
        self.notice = "Laukums notīrīts. Uzzīmē šūnas vai ievieto figūru."
        self.sync()
        self.draw()

    def randomize(self):
        self.pause()
        self.placing = False
        self.notice = ""
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        middle = self.world(w / 2, h / 2)
        columns, rows = min(120, max(1, int(w / self.size))), min(85, max(1, int(h / self.size)))
        self.simulation.reset(scatter(middle, columns, rows, self.density.get() / 100))
        self.sync()
        self.draw()

    def pause(self):
        self.running = False
        if self.clock is not None:
            self.root.after_cancel(self.clock)
            self.clock = None

    def toggle(self):
        if self.running:
            self.pause()
        elif self.simulation.frame.cells:
            self.placing = False
            self.notice = ""
            self.running = True
            self.schedule()
        self.sync()
        self.draw()

    def schedule(self):
        self.clock = self.root.after(max(1, round(1000 / self.speed.get())), self.tick)

    def tick(self):
        self.clock = None
        unchanged = self.simulation.step()
        self.notice = ""
        if not self.simulation.frame.cells:
            self.running = False
            self.notice = "Kolonija izzuda."
        elif unchanged:
            self.running = False
            self.notice = "Kolonija ir stabila."
        if self.running:
            self.schedule()
        self.sync()
        self.draw()

    def step_once(self):
        self.pause()
        self.placing = False
        if self.simulation.frame.cells:
            self.tick()
        else:
            self.sync()
            self.draw()

    def go_back(self):
        self.pause()
        self.placing = False
        self.notice = ""
        self.simulation.back()
        self.sync()
        self.draw()

    def sync(self):
        frame = self.simulation.frame
        for widget, value in zip(self.figures, (frame.generation, len(frame.cells))):
            widget.configure(text=f"{value:,}".replace(",", " "))
        self.changes.configure(text=f"+{len(frame.born)} dzimušas   −{frame.died} mirušas")
        self.badge.configure(text="Darbojas" if self.running else "Pauze", fg=BIRTH if self.running else LAVENDER)
        self.play.configure(text="Pauze" if self.running else "Palaist",
                            state="normal" if frame.cells or self.running else "disabled")
        self.step_button.configure(state="normal" if frame.cells else "disabled")
        self.back_button.configure(state="normal" if self.simulation.history else "disabled")
        self.draw_button.configure(bg="#4b3c63" if self.brush == "draw" else "#302b3b")
        self.erase_button.configure(bg="#4b3c63" if self.brush == "erase" else "#302b3b")
        self.place_button.configure(text="Atcelt ievietošanu" if self.placing else "Ievietot figūru")
        self.pattern_note.configure(text=PATTERN_NOTES[self.pattern.get()])
        message = "Klikšķini laukumā, lai ievietotu figūru." if self.placing else self.notice
        self.status.configure(text=message or "Atstarpe · palaist/pauze     ← / → · solis")
        self.sparkline()

    def sparkline(self):
        self.graph.delete("all")
        samples = [len(frame.cells) for frame in self.simulation.history]
        samples.append(len(self.simulation.frame.cells))
        w, h = max(248, self.graph.winfo_width()), 43
        self.graph.create_line(0, h - 4, w, h - 4, fill=EDGE)
        low, high = min(samples), max(samples)
        points = []
        for i, count in enumerate(samples):
            x = (w - 5) * i / max(12, len(samples) - 1) + 2
            y = h - 10 - (h - 17) * (count - low) / max(1, high - low)
            points.extend((x, y))
        if len(points) > 2:
            self.graph.create_line(*points, fill=FAINT, width=2)
        x, y = points[-2:]
        self.graph.create_oval(x-2, y-2, x+2, y+2, fill=LAVENDER, outline="")

    def draw(self):
        if self.origin is None:
            return
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        left, top = self.world(0, 0)
        right, bottom = self.world(width, height)
        self.canvas.delete("all")
        if self.size >= 7:
            for x in range(left, right + 2):
                px, _ = self.screen(x, 0)
                self.canvas.create_line(px, 0, px, height, fill=GRID)
            for y in range(top, bottom + 2):
                _, py = self.screen(0, y)
                self.canvas.create_line(0, py, width, py, fill=GRID)

        def visible(cells):
            return [(x, y) for x, y in cells if left <= x <= right and top <= y <= bottom]

        frame = self.simulation.frame
        for cells, color in ((frame.cells - frame.born, LAVENDER), (frame.born, BIRTH)):
            shown = visible(cells)
            runs = segments(shown) if self.size < 7 else ((x, x, y) for x, y in shown)
            gap = 1 if self.size >= 9 else 0
            for first, last, row in runs:
                x, y = self.screen(first, row)
                end_x, end_y = self.screen(last + 1, row + 1)
                self.canvas.create_rectangle(x + gap, y + gap, end_x - gap, end_y - gap, fill=color, outline="")
        if self.placing and self.pointer is not None:
            for x, y in visible(centered(PATTERNS[self.pattern.get()], self.pointer)):
                sx, sy = self.screen(x, y)
                self.canvas.create_rectangle(sx, sy, sx + self.size, sy + self.size, outline=BIRTH, width=1)
        self.camera_stats.configure(text=f"{self.size:.0f} px/šūna")

    @staticmethod
    def shortcut(event, action):
        if isinstance(event.widget, (tk.Button, ttk.Scale, ttk.Combobox)):
            return None
        action()
        return "break"

    def rules(self):
        window = tk.Toplevel(self.root)
        window.title("Dzīvības spēles noteikumi")
        window.transient(self.root)
        window.configure(bg=PANEL)
        window.resizable(False, False)
        window.grab_set()
        label(window, "Kā dzīvo šūnas", bg=PANEL, font=("Georgia", 24)).pack(anchor="w", padx=20, pady=(15, 7))
        label(window, "Katra šūna saskaita astoņas apkārtējās šūnas.\n"
              "Dzīva šūna izdzīvo ar diviem vai trim dzīviem kaimiņiem.\n"
              "Tukšā vietā rodas šūna, ja tai ir tieši trīs dzīvi kaimiņi.\n"
              "Visas izmaiņas notiek vienlaicīgi.\n\n"
              "Zīmē ar peli. Turi Shift, lai dzēstu. Ar ← un → pārej pa paaudzēm.",
              bg=PANEL, fg=MUTED, justify="left", wraplength=410).pack(anchor="w", padx=20)
        done = button(window, "Skaidrs", window.destroy, primary=True)
        done.pack(anchor="e", padx=20, pady=14)
        window.bind("<Escape>", lambda _: window.destroy())
        done.focus_set()

    def close(self):
        self.pause()
        if self.resize_timer is not None:
            self.root.after_cancel(self.resize_timer)
        self.root.destroy()


def main():
    root = tk.Tk()
    LifeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

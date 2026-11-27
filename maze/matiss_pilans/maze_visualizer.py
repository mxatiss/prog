"""Trace, a desktop maze visualizer with a reversible search timeline."""

import argparse
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from maze_engine import ALGORITHMS, PRESETS, Maze, Replay, bundled_path, distances, export, generate, search

BG = "#11181e"
PANEL = "#19232b"
STAGE = "#10181e"
EDGE = "#31414b"
TEXT = "#eef3f1"
MUTED = "#a9bac0"
MINT = "#83dfba"
AMBER = "#f1bd78"
FLOOR = "#18252d"
WALL = "#364651"
VISITED = "#39766f"
FRONTIER = "#70aeb4"
START = MINT
GOAL = "#ea9e82"
INSPECT = "#e6ece6"
HEAT = ("#306259", "#38786b", "#479381", "#67b29b", "#a5cdb0", "#e9cc90")
FONT = "Segoe UI"
MONO = "Consolas"


def caption(parent, content="", *, bg=BG, fg=MUTED, size=10, weight="normal", face=FONT, **options):
    return tk.Label(parent, text=content, bg=bg, fg=fg, font=(face, size, weight), **options)


def button(parent, title, command, *, primary=False, **options):
    return tk.Button(
        parent, text=title, command=command, bg=MINT if primary else "#25333d",
        fg=BG if primary else TEXT, activebackground="#a5edce" if primary else "#384d58",
        activeforeground=BG if primary else TEXT, disabledforeground="#91a2aa",
        highlightbackground=EDGE, highlightcolor=MINT, highlightthickness=1, bd=0,
        padx=11, pady=options.pop("pady", 7), cursor="hand2", font=(FONT, 10, "bold"), **options,
    )


def rgb(color):
    return bytes.fromhex(color[1:])


class Viewport:
    def __init__(self, maze, x, y, width, height, scale, center=None, sample=1):
        self.scale, self.sample = scale, sample
        self.rows = min(maze.height, max(1, height // scale) * sample)
        self.columns = min(maze.width, max(1, width // scale) * sample)
        if center is None:
            center = maze.height // 2, maze.width // 2
        self.row = min(max(0, center[0] - self.rows // 2), maze.height - self.rows)
        self.column = min(max(0, center[1] - self.columns // 2), maze.width - self.columns)
        self.pixel_width = ((self.columns + sample - 1) // sample) * scale
        self.pixel_height = ((self.rows + sample - 1) // sample) * scale
        self.x = x + (width - self.pixel_width) // 2
        self.y = y + (height - self.pixel_height) // 2

    def cell_at(self, x, y, maze_width):
        r = (y - self.y) // self.scale * self.sample
        c = (x - self.x) // self.scale * self.sample
        if 0 <= r < self.rows and 0 <= c < self.columns:
            return (self.row + r) * maze_width + self.column + c
        return None

    def pixel(self, maze, cell):
        r, c = maze.coords(cell)
        if self.row <= r < self.row + self.rows and self.column <= c < self.column + self.columns:
            return (
                self.x + (c - self.column) // self.sample * self.scale,
                self.y + (r - self.row) // self.sample * self.scale,
            )
        return None

    def raster(self, root, maze, cells, overlay):
        base = {"#": WALL, "A": START, "B": GOAL, " ": FLOOR}
        rgba = {color: rgb(color) * self.scale for color in
                (WALL, START, GOAL, FLOOR, VISITED, FRONTIER, AMBER, INSPECT, *HEAT)}
        priority = {color: i for i, color in enumerate(
            (FLOOR, WALL, VISITED, *HEAT, FRONTIER, INSPECT, AMBER, START, GOAL)
        )}
        rows = []
        if self.sample == 1:
            for r in range(self.row, self.row + self.rows):
                i = r * maze.width + self.column
                rows.append(b"".join(
                    rgba[overlay.get(cell, base[cells[cell]])]
                    for cell in range(i, i + self.columns)
                ) * self.scale)
        else:
            # Preserve routes and endpoints when several maze cells share one pixel.
            for y in range(self.row, self.row + self.rows, self.sample):
                line = []
                for x in range(self.column, self.column + self.columns, self.sample):
                    color = FLOOR
                    for r in range(y, min(y + self.sample, self.row + self.rows)):
                        for c in range(x, min(x + self.sample, self.column + self.columns)):
                            cell = r * maze.width + c
                            candidate = overlay.get(cell, base[cells[cell]])
                            if priority[candidate] > priority[color]:
                                color = candidate
                    line.append(rgba[color])
                rows.append(b"".join(line) * self.scale)
        header = f"P6\n{self.pixel_width} {self.pixel_height}\n255\n".encode("ascii")
        return tk.PhotoImage(master=root, data=header + b"".join(rows), format="PPM")


class Trace:
    def __init__(self, root, path):
        self.root = root
        self.root.title("Trace | Maze visualizer")
        self.root.configure(bg=BG)
        self.root.geometry("1250x805")
        self.root.minsize(920, 665)

        self.map = tk.StringVar(value="25 × 41")
        self.algorithm = tk.StringVar(value="BFS")
        self.speed = tk.StringVar(value="1×")
        self.tool = tk.StringVar(value="Wall")
        self.explore_all = tk.BooleanVar()
        self.compare = tk.BooleanVar()
        self.heat = tk.BooleanVar()
        self.position = 0
        self.duration = 0
        self.play_timer = self.paint_timer = None
        self.edit_cells = None
        self.drag_cell = None
        self.drag_origin = None
        self.inspect_cell = None
        self.images = []
        self.view = None
        self.comparison_views = {}
        self.zoom = 1
        self.center = None
        self._syncing = False

        self.setup_styles()
        self.build()
        self.load(path)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        for key, fn in (("space", self.toggle), ("Left", lambda: self.step(-1)),
                        ("Right", lambda: self.step(1)), ("Escape", self.escape)):
            self.root.bind(f"<{key}>", lambda e, run=fn: self.shortcut(e, run))
        self.root.bind("<Control-o>", lambda _: self.open_file())
        self.root.bind("<Control-s>", lambda _: self.save_file())

    def setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Trace.TCombobox", fieldbackground="#25333d", background="#25333d",
                        foreground=TEXT, arrowcolor=MINT, padding=5, bordercolor=EDGE)
        style.map("Trace.TCombobox", fieldbackground=[("readonly", "#25333d")],
                  foreground=[("readonly", TEXT)], selectbackground=[("readonly", "#25333d")],
                  selectforeground=[("readonly", TEXT)])
        style.configure("Trace.Horizontal.TScale", background=MINT, troughcolor="#34454e",
                        bordercolor=PANEL, lightcolor=MINT, darkcolor=MINT)
        self.root.option_add("*TCombobox*Listbox.background", PANEL)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#38535c")
        self.root.option_add("*TCombobox*Listbox.selectForeground", TEXT)

    def build(self):
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=23, pady=(15, 10))
        caption(top, "TRACE", fg=MINT, size=10, weight="bold", face=MONO).pack(anchor="w")
        heading = tk.Frame(top, bg=BG)
        heading.pack(fill="x")
        caption(heading, "Maze visualizer", fg=TEXT, size=29, face="Georgia").pack(side="left")
        actions = tk.Frame(heading, bg=BG)
        actions.pack(side="right")
        for title, entries in (
            ("File", (("Open maze…", self.open_file), ("Save maze…", self.save_file),
                      ("Export route as TXT…", lambda: self.export_route(".txt")),
                      ("Export route as SVG…", lambda: self.export_route(".svg")))),
            ("Maze", (("Generate maze…", self.new_generated), ("Edit maze", self.begin_edit))),
            ("Search", (("Explore all branches", self.toggle_all), ("Compare algorithms", self.toggle_compare),
                        ("Shade by distance", self.toggle_heat))),
        ):
            control = tk.Menubutton(actions, text=title + " ▾", bg=PANEL, fg=TEXT, bd=0,
                                    activebackground="#344652", activeforeground=TEXT,
                                    padx=12, pady=8, font=(FONT, 10), takefocus=True)
            menu = tk.Menu(control, tearoff=False)
            for label, callback in entries:
                menu.add_command(label=label, command=callback)
            control.bind("<Return>", lambda e: e.widget.tk.call("tk::MbPost", str(e.widget)))
            control.configure(menu=menu)
            control.pack(side="left", padx=(6, 0))

        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=23, pady=(0, 17))
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)
        main = tk.Frame(outer, bg=PANEL, highlightthickness=1, highlightbackground=EDGE)
        main.grid(row=0, column=0, sticky="nsew", padx=(0, 13))
        toolbar = tk.Frame(main, bg=PANEL, padx=12, pady=6)
        toolbar.pack(fill="x")
        self.map_title = caption(toolbar, "", bg=PANEL, fg=TEXT, size=11, weight="bold", anchor="w")
        self.map_title.pack(side="left", fill="x", expand=True)
        self.zoom_text = caption(toolbar, "", bg=PANEL, face=MONO, size=9)
        self.zoom_text.pack(side="right", padx=(6, 0))
        self.zoom_buttons = []
        for name, fn in (("Fit", lambda: self.change_zoom(0)), ("+", lambda: self.change_zoom(1)),
                         ("−", lambda: self.change_zoom(-1))):
            control = button(toolbar, name, fn, pady=3)
            control.pack(side="right", padx=(5, 0))
            self.zoom_buttons.append(control)

        self.canvas = tk.Canvas(main, bg=STAGE, bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.render_soon())
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", lambda _: setattr(self, "drag_cell", None))
        self.canvas.bind("<ButtonPress-3>", self.start_pan)
        self.canvas.bind("<B3-Motion>", self.pan)
        self.canvas.bind("<ButtonRelease-3>", lambda _: setattr(self, "drag_origin", None))
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<Button-4>", lambda _: self.change_zoom(1))
        self.canvas.bind("<Button-5>", lambda _: self.change_zoom(-1))

        legend = tk.Frame(main, bg=PANEL)
        legend.pack(fill="x", padx=11, pady=(6, 2))
        for title, color in (("Start", START), ("Goal", GOAL), ("Frontier", FRONTIER),
                             ("Visited", VISITED), ("Route", AMBER)):
            caption(legend, "●", fg=color, bg=PANEL, size=8).pack(side="left", padx=(0, 2))
            caption(legend, title, bg=PANEL, size=9).pack(side="left", padx=(0, 11))
        self.heat_legend = caption(legend, "Distance from A: near → far", fg=MINT, bg=PANEL, size=9)
        self.heat_legend.pack(side="right", padx=(0, 2))

        timeline = tk.Frame(main, bg=PANEL, padx=11, pady=7)
        timeline.pack(fill="x")
        self.play_button = button(timeline, "Play", self.toggle, primary=True, width=6)
        self.play_button.pack(side="left")
        self.replay_buttons = [self.play_button]
        for label, fn in (("Reset", self.reset), ("‹", lambda: self.step(-1)), ("›", lambda: self.step(1))):
            control = button(timeline, label, fn)
            control.pack(side="left", padx=(5, 0))
            self.replay_buttons.append(control)
        self.counter = caption(timeline, "", bg=PANEL, face=MONO, size=9, width=16, anchor="e")
        self.counter.pack(side="right")
        self.slider = ttk.Scale(timeline, from_=0, to=1, style="Trace.Horizontal.TScale", command=self.slide)
        self.slider.pack(side="left", expand=True, fill="x", padx=(10, 3))

        side = tk.Frame(outer, bg=PANEL, highlightthickness=1, highlightbackground=EDGE, width=285)
        side.grid(row=0, column=1, sticky="ns")
        side.grid_propagate(False)
        side.columnconfigure(0, weight=1)
        self.settings = settings = tk.Frame(side, bg=PANEL, padx=13, pady=10)
        settings.grid(row=0, column=0, sticky="ew")
        self.map_menu = self.combo(settings, "Map", self.map, PRESETS, self.select_map)
        self.algorithm_menu = self.combo(settings, "Algorithm", self.algorithm, ALGORITHMS, self.rebuild)
        self.speed_menu = self.combo(settings, "Playback speed", self.speed, ("0.5×", "1×", "2×", "4×"), None)
        self.toggles = []
        for name, variable, fn in (
            ("Explore all branches", self.explore_all, self.rebuild),
            ("Compare algorithms", self.compare, self.rebuild),
            ("Shade by distance", self.heat, self.render),
        ):
            control = tk.Checkbutton(settings, text=name, variable=variable, command=fn,
                                     bg=PANEL, activebackground=PANEL, fg=TEXT, activeforeground=TEXT,
                                     selectcolor=STAGE, disabledforeground="#91a2aa", anchor="w",
                                     highlightthickness=1, highlightcolor=MINT, highlightbackground=PANEL,
                                     font=(FONT, 9))
            control.pack(fill="x", pady=(3, 0))
            self.toggles.append(control)

        self.editor = tk.Frame(side, bg=PANEL, padx=13, pady=10)
        self.editor.grid(row=0, column=0, sticky="ew")
        self.editor.grid_remove()
        caption(self.editor, "Maze editor", bg=PANEL, fg=TEXT, size=14, weight="bold").pack(anchor="w")
        self.combo(self.editor, "Drawing tool", self.tool, ("Wall", "Corridor", "Start A", "Goal B"), None)
        caption(self.editor, "Drag to paint walls or corridors. Click to move a marker.", bg=PANEL,
                wraplength=245, justify="left").pack(anchor="w", pady=(4, 8))
        button(self.editor, "Done", lambda: self.end_edit(True), primary=True).pack(fill="x")
        button(self.editor, "Cancel", lambda: self.end_edit(False)).pack(fill="x", pady=(5, 0))

        tk.Frame(side, height=1, bg=EDGE).grid(row=1, column=0, sticky="ew")
        details = tk.Frame(side, bg=PANEL, padx=13, pady=10)
        details.grid(row=2, column=0, sticky="ew")
        self.status = caption(details, "", bg=PANEL, fg=TEXT, size=13, weight="bold", anchor="w")
        self.status.pack(fill="x")
        self.desc = caption(details, "", bg=PANEL, wraplength=240, justify="left", anchor="w")
        self.desc.pack(fill="x", pady=(3, 8))
        self.metrics = caption(details, "", bg=PANEL, fg=TEXT, justify="left", anchor="w", size=9, face=MONO)
        self.metrics.pack(fill="x")
        self.inspector = caption(details, "", bg=PANEL, fg=MINT,
                                 justify="left", anchor="w", wraplength=242, size=9)
        self.inspector.pack(fill="x", pady=(8, 0))
        side.rowconfigure(3, weight=1)
        caption(side, "Space  play/pause     ← / →  step", bg=PANEL, size=9, face=MONO).grid(
            row=4, column=0, sticky="w", padx=13, pady=(4, 11))

    @staticmethod
    def combo(parent, label, variable, values, callback):
        caption(parent, label, bg=PANEL, size=9).pack(anchor="w", pady=(3, 2))
        choice = ttk.Combobox(parent, textvariable=variable, values=values, state="readonly",
                              style="Trace.TCombobox", width=14)
        choice.pack(fill="x", pady=(0, 4))
        if callback is not None:
            choice.bind("<<ComboboxSelected>>", lambda _: callback())
        return choice

    def load(self, path):
        maze = Maze.read(path)
        self.apply_map(maze, path.name)

    def apply_map(self, maze, name):
        self.maze, self.name = maze, name
        self.center = None
        self.zoom = 1
        self.heat_overlay = None
        self.rebuild()

    def select_map(self):
        try:
            self.load(bundled_path(self.map.get()))
        except (OSError, UnicodeError, ValueError) as error:
            messagebox.showerror("Unable to open preset", str(error), parent=self.root)

    def open_file(self):
        if self.edit_cells is not None:
            return
        path = filedialog.askopenfilename(parent=self.root, title="Open a maze",
                                          filetypes=(("Maze text", "*.txt"), ("All files", "*")))
        if path:
            try:
                self.load(Path(path))
            except (OSError, UnicodeError, ValueError) as error:
                messagebox.showerror("Unable to open maze", str(error), parent=self.root)
            else:
                self.map.set("Custom")

    def save_file(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="Save maze",
                                            defaultextension=".txt", filetypes=(("Text", "*.txt"),))
        if path:
            try:
                maze = self.maze if self.edit_cells is None else self.current_edit()
                maze.save(Path(path))
            except (OSError, ValueError) as error:
                messagebox.showerror("Unable to save maze", str(error), parent=self.root)

    def focused_replay(self):
        return self.replays[self.algorithm.get()]

    def export_route(self, suffix):
        if self.edit_cells is not None:
            return
        route = self.focused_replay().result.path
        if not route:
            messagebox.showinfo("Export route", "No route exists from A to B.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, title="Export route", defaultextension=suffix,
                                            filetypes=((suffix[1:].upper(), "*" + suffix),))
        if path:
            try:
                Path(path).write_text(export(self.maze, route, suffix), encoding="utf-8")
            except (OSError, ValueError) as error:
                messagebox.showerror("Unable to export route", str(error), parent=self.root)

    def toggle_all(self):
        if self.edit_cells is None:
            self.explore_all.set(not self.explore_all.get())
            self.rebuild()

    def toggle_compare(self):
        if self.edit_cells is None:
            self.compare.set(not self.compare.get())
            self.rebuild()

    def toggle_heat(self):
        if self.edit_cells is None:
            self.heat.set(not self.heat.get())
            self.render()

    def new_generated(self):
        if self.edit_cells is not None:
            return
        size = simpledialog.askstring("Generate maze", "Rows × columns, both odd (e.g. 35x61)",
                                      initialvalue="25x41", parent=self.root)
        if size is None:
            return
        try:
            rows, columns = map(int, size.lower().replace("×", "x").split("x"))
            if not 5 <= rows <= 201 or not 5 <= columns <= 301:
                raise ValueError("Choose 5–201 rows and 5–301 columns.")
            loops = messagebox.askyesno("Extra passages", "Add loops so some areas have multiple routes?",
                                       parent=self.root)
            maze = generate(rows, columns, loops=loops)
        except ValueError as error:
            messagebox.showerror("Unable to generate maze", str(error), parent=self.root)
            return
        self.map.set("Generated")
        self.apply_map(maze, "Generated maze")

    def begin_edit(self):
        if self.edit_cells is not None:
            return
        self.pause()
        self.edit_cells = list(self.maze.cells)
        self.edit_start, self.edit_goal = self.maze.start, self.maze.goal
        self.settings.grid_remove()
        self.editor.grid()
        self.sync()
        self.render()

    def end_edit(self, apply):
        if self.edit_cells is None:
            return
        edited = self.current_edit() if apply else None
        self.edit_cells = None
        self.editor.grid_remove()
        self.settings.grid()
        if edited is not None:
            self.map.set("Edited")
            self.apply_map(edited, "Edited maze")
        else:
            self.sync()
            self.render()

    def current_edit(self):
        width = self.maze.width
        return Maze("".join(self.edit_cells[i:i + width]) for i in range(0, len(self.edit_cells), width))

    def edit(self, cell):
        tool = self.tool.get()
        if tool in {"Wall", "Corridor"}:
            if cell not in {self.edit_start, self.edit_goal}:
                self.edit_cells[cell] = "#" if tool == "Wall" else " "
        elif tool == "Start A" and cell != self.edit_goal:
            self.edit_cells[self.edit_start] = " "
            self.edit_cells[cell] = "A"
            self.edit_start = cell
        elif tool == "Goal B" and cell != self.edit_start:
            self.edit_cells[self.edit_goal] = " "
            self.edit_cells[cell] = "B"
            self.edit_goal = cell
        self.render_soon()

    def rebuild(self):
        self.pause()
        self.inspect_cell = None
        self.position = 0
        algorithms = ALGORITHMS if self.compare.get() else (self.algorithm.get(),)
        self.replays = {a: Replay(search(self.maze, a, self.explore_all.get())) for a in algorithms}
        self.duration = max(len(r.result.events) for r in self.replays.values())
        self.slider.configure(to=max(1, self.duration))
        self.seek(0)

    def pause(self):
        if self.play_timer is not None:
            self.root.after_cancel(self.play_timer)
            self.play_timer = None

    def toggle(self):
        if self.edit_cells is not None:
            return
        if self.play_timer is not None:
            self.pause()
            self.sync()
            return
        if self.position >= self.duration:
            self.seek(0)
        self.play_timer = self.root.after(self.frame_delay(), self.tick)
        self.sync()

    def frame_delay(self):
        return {"0.5×": 64, "1×": 32, "2×": 16, "4×": 16}[self.speed.get()]

    def tick(self):
        self.play_timer = None
        multiplier = 2 if self.speed.get() == "4×" else 1
        batch = max(1, round(self.duration / 340)) * multiplier
        self.seek(self.position + batch)
        if self.position < self.duration:
            self.play_timer = self.root.after(self.frame_delay(), self.tick)
            self.play_button.configure(text="Pause")

    def reset(self):
        if self.edit_cells is None:
            self.pause()
            self.inspect_cell = None
            self.seek(0)

    def slide(self, value):
        if not self._syncing and self.edit_cells is None:
            self.pause()
            self.seek(round(float(value)))

    def step(self, delta):
        if self.edit_cells is None:
            self.pause()
            self.seek(self.position + delta)

    def seek(self, position):
        self.position = min(self.duration, max(0, position))
        for replay in self.replays.values():
            replay.seek(self.position)
        self._syncing = True
        self.slider.set(self.position)
        self._syncing = False
        self.sync()
        self.render()

    def sync(self):
        editing = self.edit_cells is not None
        for control in (*self.replay_buttons, self.slider, *self.toggles, self.map_menu, self.algorithm_menu, self.speed_menu):
            if isinstance(control, ttk.Widget):
                control.state(["disabled"] if editing else ["!disabled"])
            else:
                control.configure(state="disabled" if editing else "normal")
        for control in self.zoom_buttons:
            control.configure(state="disabled" if self.compare.get() and not editing else "normal")
        self.play_button.configure(text="Pause" if self.play_timer is not None else "Play")
        self.map_title.configure(text=f"{self.maze.height} × {self.maze.width}   ·   "
                                 + ("Editing" if editing else self.name if len(self.name) < 34 else self.name[:31] + "…"))
        self.counter.configure(text=f"{self.position:,} / {self.duration:,}")
        if editing:
            self.status.configure(text="Editing the map")
            self.desc.configure(text="Apply changes with Done to run a fresh search.")
            self.metrics.configure(text="")
            self.inspector.configure(text="")
            return
        current = self.focused_replay()
        descriptions = {
            "BFS": "Expands nearby cells first. Finds a shortest route.",
            "DFS": "Follows each branch deeply. The route may be longer.",
            "A*": "Uses distance to the goal to prioritize promising cells.",
        }
        if self.compare.get():
            self.status.configure(text="Algorithm comparison")
            self.desc.configure(text="Boards advance by the same number of expansions.")
            lines = [f"{'ALG':<4}{'ROUTE':>7}{'VISITS':>9}{'MS':>8}"]
            for a, replay in self.replays.items():
                result = replay.result
                length = str(len(result.path) - 1) if result.path else "—"
                lines.append(f"{a:<4}{length:>7}{len(result.events):>9,}{result.elapsed_ms:>8.1f}")
            self.metrics.configure(text="\n".join(lines))
        else:
            done = self.position == self.duration
            title = ("Route found" if current.result.path else "No route found") if done else (
                "Searching" if self.position else "Ready to search"
            )
            self.status.configure(text=title)
            self.desc.configure(text=descriptions[self.algorithm.get()])
            route = f"{len(current.visible_path) - 1:,}" if current.visible_path else "—"
            self.metrics.configure(text=(f"Visited  {len(current.visited):>8,}\nFrontier {len(current.frontier):>8,}"
                                         f"\nMoves    {route:>8}\nSearch   {current.result.elapsed_ms:>7.1f} ms"))
        inspected = self.inspected_path(current)
        if inspected:
            r, c = self.maze.coords(self.inspect_cell)
            self.inspector.configure(text=f"Row {r + 1}, column {c + 1} · {len(inspected) - 1:,} moves from A")
        elif self.compare.get():
            self.inspector.configure(text="")
        else:
            self.inspector.configure(text="Click a visited cell to inspect its route.")

    def inspected_path(self, replay):
        return replay.inspect(self.inspect_cell) if self.inspect_cell is not None else ()

    def shortcut(self, event, action):
        if isinstance(event.widget, (ttk.Combobox, ttk.Scale, tk.Button, tk.Checkbutton, tk.Menubutton)):
            return None
        action()
        return "break"

    def escape(self):
        if self.edit_cells is not None:
            self.end_edit(False)
        else:
            self.inspect_cell = None
            self.sync()
            self.render()

    def click(self, event):
        self.canvas.focus_set()
        if self.view is None:
            for algorithm, viewport in self.comparison_views.items():
                cell = viewport.cell_at(event.x, event.y, self.maze.width)
                if cell is not None:
                    self.algorithm.set(algorithm)
                    self.inspect_cell = self.visible_cell(viewport, cell, self.focused_replay())
                    self.sync()
                    self.render()
                    break
            return
        cell = self.view.cell_at(event.x, event.y, self.maze.width)
        if self.edit_cells is not None:
            if cell is not None and self.view.sample == 1:
                self.drag_cell = cell
                self.edit(cell)
            elif cell is not None:
                self.center = self.maze.coords(cell)
                self.change_zoom(1)
        else:
            self.inspect_cell = self.visible_cell(self.view, cell, self.focused_replay())
            self.sync()
            self.render()

    def visible_cell(self, viewport, cell, replay):
        if cell is None:
            return None
        row, column = self.maze.coords(cell)
        for y in range(row, min(self.maze.height, row + viewport.sample)):
            for x in range(column, min(self.maze.width, column + viewport.sample)):
                candidate = y * self.maze.width + x
                if candidate in replay.visited:
                    return candidate
        return None

    def drag(self, event):
        if (self.edit_cells is None or self.tool.get() not in {"Wall", "Corridor"}
                or self.view is None or self.view.sample != 1):
            return
        cell = self.view.cell_at(event.x, event.y, self.maze.width)
        if cell is None:
            self.drag_cell = None
            return
        previous = self.drag_cell
        self.drag_cell = cell
        if previous is None:
            self.edit(cell)
            return
        r1, c1 = self.maze.coords(previous)
        r2, c2 = self.maze.coords(cell)
        steps = max(abs(r2 - r1), abs(c2 - c1), 1)
        for i in range(1, steps + 1):
            r = round(r1 + (r2 - r1) * i / steps)
            c = round(c1 + (c2 - c1) * i / steps)
            self.edit(r * self.maze.width + c)

    def change_zoom(self, direction):
        if self.compare.get() and self.edit_cells is None:
            return
        self.zoom = min(8, max(1, self.zoom + direction)) if direction else 1
        if self.zoom == 1:
            self.center = None
        self.render()

    def wheel(self, event):
        if event.delta:
            self.change_zoom(1 if event.delta > 0 else -1)

    def start_pan(self, event):
        if self.view is not None:
            self.drag_origin = (event.x, event.y, self.view.row + self.view.rows // 2,
                                self.view.column + self.view.columns // 2, self.view.scale)

    def pan(self, event):
        if self.view is None or self.drag_origin is None:
            return
        x, y, row, col, step = self.drag_origin
        self.center = (row - round((event.y - y) / step), col - round((event.x - x) / step))
        self.render_soon()

    def render_soon(self):
        if self.paint_timer is None:
            self.paint_timer = self.root.after(18, self.render)

    def overlay(self, replay, show_inspect):
        if self.heat.get():
            if self.heat_overlay is None:
                depths = distances(self.maze)
                interval = max(depths.values()) + 1
                self.heat_overlay = {
                    cell: HEAT[distance * len(HEAT) // interval] for cell, distance in depths.items()
                }
            colors = self.heat_overlay.copy()
        else:
            colors = {cell: VISITED for cell in replay.visited}
        colors.update(dict.fromkeys(replay.frontier, FRONTIER))
        colors.update(dict.fromkeys(replay.visible_path, AMBER))
        if show_inspect:
            colors.update(dict.fromkeys(self.inspected_path(replay), INSPECT))
        colors[self.maze.start] = START
        colors[self.maze.goal] = GOAL
        return colors

    def draw_map(self, x, y, width, height, *, replay=None, zoom=1, fit_only=False, show_inspect=True):
        width, height = max(1, width), max(1, height)
        maze = self.maze
        fit = min(width // maze.width, height // maze.height)
        sample = 1
        if not fit and (fit_only or zoom == 1):
            sample = max((maze.width + width - 1) // width, (maze.height + height - 1) // height)
        scale = min(width, height, max(1, fit) * zoom)
        viewport = Viewport(maze, x, y, width, height, scale, None if fit_only else self.center, sample)
        colors = self.overlay(replay, show_inspect) if replay is not None else {}
        cells = self.edit_cells if self.edit_cells is not None else maze.cells
        image = viewport.raster(self.root, maze, cells, colors)
        self.images.append(image)
        self.canvas.create_rectangle(viewport.x - 1, viewport.y - 1,
                                     viewport.x + image.width(), viewport.y + image.height(), outline=EDGE)
        self.canvas.create_image(viewport.x, viewport.y, anchor="nw", image=image)
        endpoints = (self.edit_start, self.edit_goal) if self.edit_cells is not None else (maze.start, maze.goal)
        for label, cell in zip(("A", "B"), endpoints):
            point = viewport.pixel(maze, cell)
            if point is None:
                continue
            px, py = point
            scale = viewport.scale
            if scale >= 13:
                self.canvas.create_text(px + scale / 2, py + scale / 2, text=label,
                                        font=(MONO, min(12, max(8, scale - 7)), "bold"), fill=BG)
            elif scale < 5 and fit_only is False:
                self.canvas.create_oval(px - 2, py - 2, px + scale + 2, py + scale + 2,
                                        outline=START if label == "A" else GOAL)
        return viewport

    def render(self):
        if self.paint_timer is not None:
            self.root.after_cancel(self.paint_timer)
            self.paint_timer = None
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if not hasattr(self, "maze") or min(width, height) < 40:
            return
        self.heat_legend.configure(text="Distance from A: near → far"
                                   if self.heat.get() and self.edit_cells is None else "")
        self.canvas.delete("all")
        self.images = []
        self.view = None
        self.comparison_views = {}
        if self.compare.get() and self.edit_cells is None:
            strip = (width - 30) // 3
            band = min(height - 20, max(174, int((strip - 22) * self.maze.height / self.maze.width) + 82))
            top = (height - band) // 2
            for i, (algorithm, replay) in enumerate(self.replays.items()):
                x = 9 + i * strip
                active = algorithm == self.algorithm.get()
                self.canvas.create_rectangle(x, top, x + strip - 8, top + band,
                                             fill=PANEL, outline=MINT if active else EDGE)
                self.canvas.create_text(x + 10, top + 18, anchor="w", text=algorithm,
                                        font=(MONO, 13, "bold"), fill=MINT if active else TEXT)
                self.comparison_views[algorithm] = self.draw_map(
                    x + 7, top + 34, strip - 22, band - 67, replay=replay, fit_only=True, show_inspect=active,
                )
                self.canvas.create_text(x + 10, top + band - 14, anchor="w",
                                        text=f"{len(replay.visited):,} visited", font=(MONO, 9), fill=MUTED)
            self.zoom_text.configure(text="Compare")
        else:
            replay = self.focused_replay() if self.edit_cells is None else None
            self.view = self.draw_map(14, 13, width - 28, height - 26, replay=replay, zoom=self.zoom)
            self.zoom_text.configure(text=f"{self.zoom}×")

    def close(self):
        self.pause()
        if self.paint_timer is not None:
            self.root.after_cancel(self.paint_timer)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("maze", nargs="?", type=Path, default=bundled_path())
    args = parser.parse_args()
    root = tk.Tk()
    try:
        Trace(root, args.maze)
    except (OSError, UnicodeError, ValueError) as error:
        root.destroy()
        parser.exit(1, f"Unable to open maze: {error}\n")
    root.mainloop()


if __name__ == "__main__":
    main()

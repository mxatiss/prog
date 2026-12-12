"""Open an animated, genuinely learning Snake policy."""

import tkinter as tk
from collections import deque
from tkinter import ttk

from train import CONFIGS, CUSTOM, MAPS, Learner
from snake_env import SEED, SnakeEnv

BG = "#142028"
PANEL = "#21323b"
FG = "#eaf6ef"
MINT = "#9ce3b8"


class Window:
    def __init__(self, root):
        self.root = root
        root.title("Circuit Q | Čūska, kas mācās")
        root.geometry("1000x685")
        root.minsize(790, 560)
        root.configure(bg=BG)
        self.map = tk.StringVar(value="karte_1")
        self.speed = tk.IntVar(value=9)
        self.paused = False
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=22, pady=14)
        tk.Label(header, text="Čūska, kas mācās", bg=BG, fg=FG, font=("Georgia", 28)).pack(side="left")
        tk.Button(header, text="Jauns treniņš", command=self.reset).pack(side="right", padx=(7, 0))
        self.pause_button = tk.Button(header, text="Pauze", command=self.toggle)
        self.pause_button.pack(side="right", padx=7)
        select = ttk.Combobox(header, textvariable=self.map, values=(*MAPS, "sava karte"), state="readonly", width=12)
        select.pack(side="right")
        select.bind("<<ComboboxSelected>>", lambda _: self.reset())
        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=22, pady=(0, 20))
        self.board = tk.Canvas(body, bg="#0f171c", highlightthickness=0)
        self.board.pack(side="left", fill="both", expand=True, padx=(0, 12))
        panel = tk.Frame(body, bg=PANEL, width=260)
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        tk.Label(panel, text="Treniņa rezultāti", fg=MINT, bg=PANEL, font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=(14, 4))
        self.stats = tk.Label(panel, fg=FG, bg=PANEL, justify="left", font=("Consolas", 11))
        self.stats.pack(anchor="w", padx=12, pady=9)
        self.chart = tk.Canvas(panel, width=232, height=143, bg="#18262d", highlightthickness=0)
        self.chart.pack(padx=12, pady=8)
        tk.Label(panel, text="Āboli · pēdējo spēļu vidējais", bg=PANEL, fg=FG).pack()
        tk.Scale(panel, from_=1, to=10, orient="horizontal", variable=self.speed,
                 label="Treniņa ātrums", bg=PANEL, fg=FG, highlightthickness=0).pack(fill="x", padx=12, pady=12)
        self.reset()
        self.tick()

    def reset(self):
        _, mode, _, alpha, gamma, minimum, shaping = CONFIGS[-1]
        self.model = Learner(mode, alpha, gamma, minimum, shaping, 1000)
        self.scores = deque(maxlen=150)
        self.best = 0
        self.new_episode()
        self.draw()

    def new_episode(self):
        selected = self.map.get()
        self.env = SnakeEnv(CUSTOM if selected == "sava karte" else selected, SEED * 1000 + self.model.count)

    def toggle(self):
        self.paused = not self.paused
        self.pause_button.configure(text="Turpināt" if self.paused else "Pauze")

    def tick(self):
        speed = self.speed.get()
        if not self.paused:
            steps = 1 if speed <= 4 else (speed - 4) ** 3
            for _ in range(steps):
                before = self.env.view()
                action = self.model.action(before, True)
                after, reward, done = self.env.step(action)
                self.model.update(before, action, after, reward, done)
                if done:
                    self.scores.append(self.env.score)
                    self.best = max(self.best, self.env.score)
                    self.model.count += 1
                    self.new_episode()
        self.draw()
        self.root.after(max(20, 260 // speed) if speed < 5 else 22, self.tick)

    def draw(self):
        self.board.delete("all")
        env = self.env
        w, h = self.board.winfo_width(), self.board.winfo_height()
        size = max(1, min((w - 30) // env.width, (h - 30) // env.height))
        x0, y0 = (w - size * env.width) // 2, (h - size * env.height) // 2
        for row in range(env.height):
            for col in range(env.width):
                x, y = x0 + col * size, y0 + row * size
                cell = row, col
                fill = "#34424d" if cell in env.walls else "#20303a" if (row + col) % 2 else "#233640"
                self.board.create_rectangle(x, y, x + size, y + size, fill=fill, width=0)
        for index, (row, col) in enumerate(env.snake):
            x, y = x0 + col * size, y0 + row * size
            self.board.create_rectangle(x+2, y+2, x+size-2, y+size-2, fill=MINT if index == 0 else "#63a893", width=0)
        if env.food:
            row, col = env.food
            x, y = x0 + col * size, y0 + row * size
            self.board.create_oval(x+3, y+3, x+size-3, y+size-3, fill="#ec9879", width=0)
        self.stats.configure(text=f"Spēle    {self.model.count + 1:>5}\nĀboli    {env.score:>5}\nRekords  {self.best:>5}\nε        {self.model.epsilon:>5.2f}")
        self.chart.delete("all")
        scores = list(self.scores)
        scale = max(scores, default=1) or 1
        for index, score in enumerate(scores):
            x = 5 + index * 220 / 149
            self.chart.create_line(x, 135, x, 135 - 125 * score / scale, fill="#4a726d")
        if len(scores) >= 2:
            points = []
            for index in range(len(scores)):
                sample = scores[max(0, index - 19):index + 1]
                points.extend((5 + index * 220 / 149, 135 - 125 * sum(sample) / len(sample) / scale))
            self.chart.create_line(*points, fill=MINT, width=2)


if __name__ == "__main__":
    root = tk.Tk()
    Window(root)
    root.mainloop()

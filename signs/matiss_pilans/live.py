"""Show a short GTSRB training run as it learns."""

import queue
import threading
import tkinter as tk

import numpy as np
from PIL import Image, ImageTk
import torch

from common import CLASS_NAMES, get_gtsrb_data, prepare, probabilities, split_train_val, tensors, train_model

BG = "#142329"
PANEL = "#223640"
TEXT = "#eef5f2"
MINT = "#98e3be"


def train(updates):
    try:
        torch.set_num_threads(3)
        device = prepare()
        all_train, _ = get_gtsrb_data()
        train, val = split_train_val(all_train)
        fit = tensors(train.iloc[::8], True)
        validation = tensors(val, True)
        indices = np.random.default_rng(42).choice(len(val), 9, replace=False)
        images, labels = validation.tensors
        images, labels = images[indices], labels[indices]
        updates.put(("images", (images, labels)))
        config = dict(bn=True, deep=False, aug=False)

        def epoch_report(values, model):
            updates.put(("epoch", (values, probabilities(model, images, device))))

        train_model(fit, validation, config, 4, device, epoch_report)
        updates.put(("status", "Demonstrācijas treniņš pabeigts"))
    except Exception as error:
        updates.put(("status", f"Treniņu nevarēja pabeigt: {error}"))


class Dashboard:
    def __init__(self, root):
        self.root = root
        root.title("Ceļa zīmju klasifikators")
        root.geometry("1000x675")
        root.minsize(800, 550)
        root.configure(bg=BG)
        self.updates = queue.Queue()
        self.history = []
        self.photos = []
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=22, pady=14)
        tk.Label(header, text="Ceļa zīmju atpazīšana", bg=BG, fg=TEXT, font=("Georgia", 28)).pack(anchor="w")
        self.status = tk.Label(header, text="Sagatavo GTSRB datus…", bg=BG, fg=MINT, font=("Segoe UI", 11))
        self.status.pack(anchor="w", pady=4)
        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=22, pady=(0, 20))
        left = tk.Frame(body, bg=PANEL)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        self.plots = []
        for title in ("Treniņa un validācijas zudums", "Validācijas precizitāte"):
            tk.Label(left, text=title, bg=PANEL, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=8)
            canvas = tk.Canvas(left, height=155, bg="#17262e", highlightthickness=0)
            canvas.pack(fill="both", expand=True, padx=12, pady=(0, 10))
            self.plots.append(canvas)
        grid = tk.Frame(body, bg=BG)
        grid.pack(side="right", fill="y")
        self.tiles = []
        for index in range(9):
            tile = tk.Frame(grid, bg=PANEL, highlightthickness=2, highlightbackground=PANEL)
            tile.grid(row=index // 3, column=index % 3, padx=3, pady=3, sticky="nsew")
            pic = tk.Label(tile, bg=PANEL)
            pic.pack(padx=10, pady=(7, 0))
            caption = tk.Label(tile, bg=PANEL, fg=TEXT, text="Gaidu treniņu", wraplength=104, width=15, height=3,
                               font=("Segoe UI", 9))
            caption.pack()
            self.tiles.append((tile, pic, caption))
        threading.Thread(target=train, args=(self.updates,), daemon=True).start()
        self.poll()

    def poll(self):
        while not self.updates.empty():
            kind, value = self.updates.get_nowait()
            if kind == "images":
                images, self.labels = value
                self.photos = [ImageTk.PhotoImage(Image.fromarray(img.permute(1, 2, 0).numpy()).resize((70, 70)))
                               for img in images]
                for (_, pic, _), photo in zip(self.tiles, self.photos):
                    pic.configure(image=photo)
                self.status.configure(text="Trenē CNN · demonstrācijā izmanto katru astoto attēlu")
            elif kind == "epoch":
                values, probabilities = value
                self.history.append(values)
                self.status.configure(text=f'Epoha {values["epoch"]} / 4 · validācija {values["val_accuracy"]:.1%}')
                for (tile, _, caption), expected, row in zip(self.tiles, self.labels, probabilities):
                    guess = int(row.argmax())
                    tile.configure(highlightbackground="#54a67c" if guess == int(expected) else "#d6666e")
                    caption.configure(text=f"{CLASS_NAMES[guess]}\n{row[guess]:.1%}")
            else:
                self.status.configure(text=value)
        if self.history:
            self.graph(self.plots[0], ("loss", "val_loss"), max(1, max(row[k] for row in self.history for k in ("loss", "val_loss"))))
            self.graph(self.plots[1], ("val_accuracy",), 1)
        self.root.after(125, self.poll)

    def graph(self, canvas, keys, max_value):
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        for level in (.25, .5, .75, 1):
            y = height - 19 - (height - 32) * level
            canvas.create_line(31, y, width - 18, y, fill="#344751")
            canvas.create_text(16, y, text=f"{max_value * level:.1f}", fill="#b9c9cb")
        for key, color in zip(keys, (MINT, "#efb188")):
            points = []
            for index, row in enumerate(self.history):
                x = 33 + index * (width - 51) / 3
                y = height - 19 - (height - 32) * row[key] / max_value
                points.extend((x, y))
                canvas.create_oval(x-3, y-3, x+3, y+3, fill=color, outline="")
            if len(points) > 2:
                canvas.create_line(*points, fill=color, width=2)
        if len(keys) == 2:
            canvas.create_text(37, height - 8, fill=MINT, text="Treniņš", anchor="w")
            canvas.create_text(100, height - 8, fill="#efb188", text="Validācija", anchor="w")


if __name__ == "__main__":
    root = tk.Tk()
    Dashboard(root)
    root.mainloop()

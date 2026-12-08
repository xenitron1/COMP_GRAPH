import tkinter as tk
from tkinter import ttk


def lerp(a, b, t):
    return tuple((1 - t) * x + t * y for x, y in zip(a, b))


def de_casteljau_levels(points, t):
    levels = [list(points)]
    while len(levels[-1]) > 1:
        previous = levels[-1]
        levels.append([lerp(previous[i], previous[i + 1], t) for i in range(len(previous) - 1)])
    return levels


def bezier_point(points, t):
    return de_casteljau_levels(points, t)[-1][0]


def piecewise_segments(points, degree):
    return [points[i:i + degree + 1] for i in range(0, len(points) - degree, degree)]


class CurveEditor(ttk.Frame):
    COLORS = ("#9e9e9e", "#ff9800", "#8e24aa", "#00897b")

    def __init__(self, parent):
        super().__init__(parent, padding=7)
        self.points = [(80, 430), (230, 90), (390, 410), (540, 120), (700, 420)]
        self.drag_index = None
        self.level_to_show = 1
        self.build_ui()
        self.draw()

    @property
    def degree(self):
        return 2 if self.method.get().startswith("Квадратичная") else 3

    def build_ui(self):
        panel = ttk.Frame(self, width=285)
        panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        panel.pack_propagate(False)
        view = ttk.Frame(self)
        view.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(panel, text="Тип кривой", font=("Arial", 10, "bold")).pack(anchor="w")
        self.method = ttk.Combobox(panel, state="readonly", values=("Квадратичная Безье", "Кубическая Безье"))
        self.method.set("Квадратичная Безье")
        self.method.pack(fill=tk.X, pady=(3, 8))
        self.method.bind("<<ComboboxSelected>>", self.method_changed)

        row = ttk.Frame(panel)
        row.pack(fill=tk.X)
        ttk.Label(row, text="Разбиений:").pack(side=tk.LEFT)
        self.divisions = tk.IntVar(value=40)
        spin = ttk.Spinbox(row, from_=1, to=200, textvariable=self.divisions, width=7, command=self.draw)
        spin.pack(side=tk.LEFT, padx=5)
        spin.bind("<Return>", self.draw)
        spin.bind("<FocusOut>", self.draw)

        ttk.Label(panel, text="Параметр разбиения t", font=("Arial", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.t_value = tk.DoubleVar(value=0.5)
        self.t_scale = ttk.Scale(panel, from_=0.0, to=1.0, variable=self.t_value, command=lambda _value: self.draw())
        self.t_scale.pack(fill=tk.X)
        self.t_label = ttk.Label(panel, text="t = 0.50")
        self.t_label.pack(anchor="e")

        steps = ttk.LabelFrame(panel, text="Поэтапное построение", padding=6)
        steps.pack(fill=tk.X, pady=8)
        ttk.Button(steps, text="Следующий этап", command=self.next_level).pack(fill=tk.X)
        ttk.Button(steps, text="Сначала", command=self.reset_level).pack(fill=tk.X, pady=(4, 0))
        self.level_label = ttk.Label(steps, text="Этап 1")
        self.level_label.pack(pady=(5, 0))

        display = ttk.LabelFrame(panel, text="Отображение", padding=6)
        display.pack(fill=tk.X)
        self.show_control = tk.BooleanVar(value=True)
        self.show_refined = tk.BooleanVar(value=True)
        ttk.Checkbutton(display, text="Исходный полигон", variable=self.show_control, command=self.draw).pack(anchor="w")
        ttk.Checkbutton(display, text="Уточнённые вершины", variable=self.show_refined, command=self.draw).pack(anchor="w")

        ttk.Button(panel, text="Удалить последнюю точку", command=self.delete_last).pack(fill=tk.X, pady=(9, 3))
        ttk.Button(panel, text="Очистить", command=self.clear).pack(fill=tk.X, pady=3)
        ttk.Button(panel, text="Вернуть пример", command=self.example).pack(fill=tk.X, pady=3)
        ttk.Label(panel, text="Щелчок добавляет вершину.\nВершины можно перетаскивать.\nУ соседних сегментов общий конец.", foreground="#555", justify=tk.LEFT).pack(anchor="w", pady=12)

        self.canvas = tk.Canvas(view, bg="white", highlightthickness=1, highlightbackground="#888")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Button-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.status = ttk.Label(view, padding=(2, 5))
        self.status.pack(fill=tk.X)

    def method_changed(self, _event=None):
        self.level_to_show = 1
        self.draw()

    def on_press(self, event):
        for index, (x, y) in enumerate(self.points):
            if (x - event.x) ** 2 + (y - event.y) ** 2 <= 100:
                self.drag_index = index
                return
        self.points.append((event.x, event.y))
        self.draw()

    def on_drag(self, event):
        if self.drag_index is not None:
            self.points[self.drag_index] = (event.x, event.y)
            self.draw()

    def on_release(self, _event):
        self.drag_index = None

    def next_level(self):
        self.level_to_show = (self.level_to_show + 1) % (self.degree + 1)
        self.draw()

    def reset_level(self):
        self.level_to_show = 0
        self.draw()

    def delete_last(self):
        if self.points:
            self.points.pop()
            self.draw()

    def clear(self):
        self.points.clear()
        self.draw()

    def example(self):
        if self.degree == 2:
            self.points = [(80, 430), (230, 90), (390, 410), (540, 120), (700, 420)]
        else:
            self.points = [(70, 430), (210, 50), (360, 70), (460, 360), (535, 475), (630, 240), (700, 100)]
        self.draw()

    def draw(self, _event=None):
        try:
            divisions = self.divisions.get()
        except tk.TclError:
            return
        if not 1 <= divisions <= 200:
            self.status.configure(text="Введите число разбиений от 1 до 200.")
            return
        self.canvas.delete("all")
        degree = self.degree
        t = self.t_value.get()
        self.t_label.configure(text=f"t = {t:.2f}")
        self.level_to_show = min(self.level_to_show, degree)
        self.level_label.configure(text=f"Этап {self.level_to_show} из {degree}")
        segments = piecewise_segments(self.points, degree)

        if self.show_control.get() and len(self.points) > 1:
            self.canvas.create_line(*[coordinate for point in self.points for coordinate in point], fill="#9e9e9e", width=2, dash=(6, 4))

        for segment in segments:
            levels = de_casteljau_levels(segment, t)
            left = [level[0] for level in levels]
            right = [level[-1] for level in reversed(levels)]
            for polygon in (left, right):
                curve = [bezier_point(polygon, i / divisions) for i in range(divisions + 1)]
                self.canvas.create_line(*[coordinate for point in curve for coordinate in point], fill="#1565c0", width=3)
                if self.show_refined.get() and self.level_to_show == degree:
                    self.canvas.create_line(*[coordinate for point in polygon for coordinate in point], fill="#00897b", dash=(4, 3))
            if self.show_refined.get():
                for level_index in range(1, min(self.level_to_show, len(levels) - 1) + 1):
                    level = levels[level_index]
                    color = self.COLORS[level_index]
                    if len(level) > 1:
                        self.canvas.create_line(*[coordinate for point in level for coordinate in point], fill=color, width=2)
                    for x, y in level:
                        self.canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=color, outline="white", width=1)
                if self.level_to_show == degree:
                    x, y = levels[-1][0]
                    self.canvas.create_oval(x - 7, y - 7, x + 7, y + 7, fill="#d32f2f", outline="white", width=2)
                    self.canvas.create_text(x + 9, y - 8, text="B(t)", fill="#d32f2f", anchor="sw", font=("Arial", 10, "bold"))

        if self.show_control.get():
            for index, (x, y) in enumerate(self.points):
                self.canvas.create_oval(x - 7, y - 7, x + 7, y + 7, fill="#263238", outline="white", width=2)
                self.canvas.create_text(x + 9, y - 8, text=f"P{index}", anchor="sw", fill="#263238", font=("Arial", 9, "bold"))
        incomplete = max(0, (len(self.points) - 1) % degree) if self.points else 0
        self.status.configure(text=f"Точек: {len(self.points)}. Полных сегментов: {len(segments)}. Точек после последнего стыка: {incomplete}.")


def main():
    root = tk.Tk()
    root.title("ЛР № 10 · Вариант 12 · Кривые Безье")
    root.geometry("1100x600")
    root.minsize(1000, 575)
    CurveEditor(root).pack(fill=tk.BOTH, expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()

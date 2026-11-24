import argparse
import math
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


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


def bernstein(n, i, t):
    return math.comb(n, i) * (t ** i) * ((1 - t) ** (n - i))


def bezier_surface_point(grid, u, v):
    rows, cols = len(grid), len(grid[0])
    result = [0.0, 0.0, 0.0]
    for i in range(rows):
        bu = bernstein(rows - 1, i, u)
        for j in range(cols):
            weight = bu * bernstein(cols - 1, j, v)
            for axis in range(3):
                result[axis] += grid[i][j][axis] * weight
    return tuple(result)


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
        ttk.Spinbox(row, from_=4, to=200, textvariable=self.divisions, width=7, command=self.draw).pack(side=tk.LEFT, padx=5)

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
        ttk.Label(panel, text="Добавление: щелчок по холсту.\nПеремещение: перетащить точку.\nСегменты используют общие концы.", foreground="#555", justify=tk.LEFT).pack(anchor="w", pady=12)

        self.canvas = tk.Canvas(view, bg="white", highlightthickness=1, highlightbackground="#888")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Button-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.status = ttk.Label(view, padding=(2, 5))
        self.status.pack(fill=tk.X)

    def method_changed(self, _event=None):
        self.level_to_show = 1
        if self.degree == 3 and len(self.points) < 4:
            self.points = [(80, 430), (240, 70), (460, 70), (680, 430)]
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
        self.level_to_show = self.level_to_show + 1 if self.level_to_show < self.degree else 1
        self.draw()

    def reset_level(self):
        self.level_to_show = 1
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
            self.points = [(70, 430), (210, 50), (410, 70), (520, 360), (610, 500), (710, 240), (790, 100)]
        self.draw()

    def draw(self):
        self.canvas.delete("all")
        degree = self.degree
        t = self.t_value.get()
        self.t_label.configure(text=f"t = {t:.2f}")
        self.level_to_show = min(self.level_to_show, degree)
        self.level_label.configure(text=f"Этап {self.level_to_show} из {degree}")
        segments = piecewise_segments(self.points, degree)

        if self.show_control.get() and len(self.points) > 1:
            self.canvas.create_line(*[coordinate for point in self.points for coordinate in point], fill="#9e9e9e", width=2, dash=(6, 4))

        divisions = max(4, int(self.divisions.get()))
        for segment_index, segment in enumerate(segments):
            curve = [bezier_point(segment, i / divisions) for i in range(divisions + 1)]
            self.canvas.create_line(*[coordinate for point in curve for coordinate in point], fill="#1565c0", width=4, smooth=True)
            if segment_index == 0 and self.show_refined.get():
                levels = de_casteljau_levels(segment, t)
                for level_index in range(1, min(self.level_to_show, len(levels) - 1) + 1):
                    level = levels[level_index]
                    color = self.COLORS[level_index]
                    if len(level) > 1:
                        self.canvas.create_line(*[coordinate for point in level for coordinate in point], fill=color, width=2)
                    for x, y in level:
                        self.canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=color, outline="white", width=1)
                final = levels[-1][0]
                self.canvas.create_oval(final[0] - 7, final[1] - 7, final[0] + 7, final[1] + 7, fill="#d32f2f", outline="white", width=2)
                self.canvas.create_text(final[0] + 9, final[1] - 8, text="B(t)", fill="#d32f2f", anchor="sw", font=("Arial", 10, "bold"))

        for index, (x, y) in enumerate(self.points):
            self.canvas.create_oval(x - 7, y - 7, x + 7, y + 7, fill="#263238", outline="white", width=2)
            self.canvas.create_text(x + 9, y - 8, text=f"P{index}", anchor="sw", fill="#263238", font=("Arial", 9, "bold"))
        incomplete = max(0, (len(self.points) - 1) % degree) if self.points else 0
        self.status.configure(text=f"Контрольных точек: {len(self.points)}. Полных сегментов: {len(segments)}. Незавершённых шагов: {incomplete}.")


class SurfaceEditor(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=7)
        self.grid = []
        self.build_ui()
        self.fill_example("Купол")

    def build_ui(self):
        panel = ttk.Frame(self, width=305)
        panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        panel.pack_propagate(False)
        view = ttk.Frame(self)
        view.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        dims = ttk.LabelFrame(panel, text="Массив контрольных вершин", padding=6)
        dims.pack(fill=tk.X)
        self.rows = tk.IntVar(value=4)
        self.cols = tk.IntVar(value=4)
        ttk.Label(dims, text="Строк:").grid(row=0, column=0)
        ttk.Spinbox(dims, from_=2, to=7, textvariable=self.rows, width=5).grid(row=0, column=1, padx=3)
        ttk.Label(dims, text="Столбцов:").grid(row=0, column=2)
        ttk.Spinbox(dims, from_=2, to=7, textvariable=self.cols, width=5).grid(row=0, column=3, padx=3)
        ttk.Label(panel, text="Высоты Z (строки через перевод строки):").pack(anchor="w", pady=(8, 2))
        self.z_text = tk.Text(panel, height=8, width=30, font=("Consolas", 9))
        self.z_text.pack(fill=tk.X)
        ttk.Button(panel, text="Применить массив", command=self.apply_grid).pack(fill=tk.X, pady=5)
        examples = ttk.Frame(panel)
        examples.pack(fill=tk.X)
        ttk.Button(examples, text="Купол", command=lambda: self.fill_example("Купол")).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(examples, text="Седло", command=lambda: self.fill_example("Седло")).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        settings = ttk.LabelFrame(panel, text="Параметры построения", padding=6)
        settings.pack(fill=tk.X, pady=8)
        self.divisions = tk.IntVar(value=12)
        ttk.Label(settings, text="Разбиений u, v:").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(settings, from_=3, to=35, textvariable=self.divisions, width=6, command=self.draw).grid(row=0, column=1)
        self.show_control = tk.BooleanVar(value=True)
        self.show_surface = tk.BooleanVar(value=True)
        ttk.Checkbutton(settings, text="Исходный контрольный полигон", variable=self.show_control, command=self.draw).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(settings, text="Уточнённая сетка поверхности", variable=self.show_surface, command=self.draw).grid(row=2, column=0, columnspan=2, sticky="w")

        ttk.Label(panel, text="Поворот вокруг вертикальной оси").pack(anchor="w")
        self.yaw = tk.DoubleVar(value=-35)
        ttk.Scale(panel, from_=-180, to=180, variable=self.yaw, command=lambda _v: self.draw()).pack(fill=tk.X)
        ttk.Label(panel, text="Наклон").pack(anchor="w")
        self.pitch = tk.DoubleVar(value=55)
        ttk.Scale(panel, from_=10, to=85, variable=self.pitch, command=lambda _v: self.draw()).pack(fill=tk.X)
        ttk.Label(panel, text="Поверхность вычисляется как двойная\nсумма полиномов Бернштейна.", foreground="#555", justify=tk.LEFT).pack(anchor="w", pady=12)

        self.canvas = tk.Canvas(view, bg="white", highlightthickness=1, highlightbackground="#888")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.status = ttk.Label(view, padding=(2, 5))
        self.status.pack(fill=tk.X)

    def fill_example(self, kind):
        rows, cols = self.rows.get(), self.cols.get()
        values = []
        for i in range(rows):
            u = -1 + 2 * i / (rows - 1)
            row = []
            for j in range(cols):
                v = -1 + 2 * j / (cols - 1)
                z = 1.25 * (1 - u * u) * (1 - v * v) if kind == "Купол" else 0.8 * (u * u - v * v)
                row.append(z)
            values.append(row)
        self.z_text.delete("1.0", tk.END)
        self.z_text.insert("1.0", "\n".join(" ".join(f"{z:.2f}" for z in row) for row in values))
        self.apply_grid()

    def apply_grid(self):
        try:
            rows, cols = self.rows.get(), self.cols.get()
            values = [[float(value.replace(",", ".")) for value in line.split()] for line in self.z_text.get("1.0", tk.END).strip().splitlines()]
            if len(values) != rows or any(len(row) != cols for row in values):
                raise ValueError(f"Требуется {rows} строк по {cols} чисел")
            self.grid = []
            for i, row in enumerate(values):
                x = -1 + 2 * i / (rows - 1)
                self.grid.append([])
                for j, z in enumerate(row):
                    y = -1 + 2 * j / (cols - 1)
                    self.grid[-1].append((x, y, z))
            self.draw()
        except ValueError as error:
            messagebox.showerror("Неверный массив", str(error))

    def project(self, point):
        x, y, z = point
        yaw = math.radians(self.yaw.get())
        pitch = math.radians(self.pitch.get())
        x1 = x * math.cos(yaw) - y * math.sin(yaw)
        y1 = x * math.sin(yaw) + y * math.cos(yaw)
        y2 = y1 * math.cos(pitch) - z * math.sin(pitch)
        return 410 + 245 * x1, 300 + 190 * y2

    def draw_polyline(self, points, **options):
        projected = [self.project(point) for point in points]
        self.canvas.create_line(*[value for point in projected for value in point], **options)

    def draw(self):
        if not self.grid:
            return
        self.canvas.delete("all")
        divisions = max(3, int(self.divisions.get()))
        if self.show_surface.get():
            for i in range(divisions + 1):
                u = i / divisions
                self.draw_polyline([bezier_surface_point(self.grid, u, j / divisions) for j in range(divisions + 1)], fill="#1976d2", width=2)
            for j in range(divisions + 1):
                v = j / divisions
                self.draw_polyline([bezier_surface_point(self.grid, i / divisions, v) for i in range(divisions + 1)], fill="#42a5f5", width=2)
        if self.show_control.get():
            for row in self.grid:
                self.draw_polyline(row, fill="#777", width=2, dash=(5, 4))
            for j in range(len(self.grid[0])):
                self.draw_polyline([row[j] for row in self.grid], fill="#777", width=2, dash=(5, 4))
            for i, row in enumerate(self.grid):
                for j, point in enumerate(row):
                    x, y = self.project(point)
                    self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#d32f2f", outline="white")
                    self.canvas.create_text(x + 5, y - 4, text=f"P{i},{j}", anchor="sw", fill="#555", font=("Arial", 7))
        self.status.configure(text=f"Массив {len(self.grid)} × {len(self.grid[0])}; разбиений: {divisions}; рассчитано {(divisions + 1) ** 2} вершин поверхности.")


class Lab10App:
    def __init__(self, root):
        root.title("Лабораторная работа № 10 - вариант 12 - Кривые и поверхности Безье")
        root.geometry("1100x620")
        root.minsize(980, 580)
        self.notebook = ttk.Notebook(root)
        self.curves = CurveEditor(self.notebook)
        self.surface = SurfaceEditor(self.notebook)
        self.notebook.add(self.curves, text="Кривые Безье")
        self.notebook.add(self.surface, text="Поверхность Безье")
        self.notebook.pack(fill=tk.BOTH, expand=True)


def save_screenshot(root, path):
    from PIL import ImageGrab
    root.update()
    screen = ImageGrab.grab()
    sx = screen.width / root.winfo_screenwidth()
    sy = screen.height / root.winfo_screenheight()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    box = (round(x * sx), round(y * sy), round((x + root.winfo_width()) * sx), round((y + root.winfo_height()) * sy))
    screen.crop(box).save(path)


def main():
    parser = argparse.ArgumentParser(description="ЛР10, вариант 12: кривые и поверхность Безье")
    parser.add_argument("--screenshot", help="сохранить снимок окна")
    parser.add_argument("--tab", choices=("curves", "surface"), default="curves")
    parser.add_argument("--curve", choices=("quadratic", "cubic"), default="quadratic")
    args = parser.parse_args()
    root = tk.Tk()
    app = Lab10App(root)
    if args.tab == "surface":
        app.notebook.select(app.surface)
    elif args.curve == "cubic":
        app.curves.method.set("Кубическая Безье")
        app.curves.method_changed()
        app.curves.example()
    if args.screenshot:
        root.geometry("1100x600+0+0")
        root.attributes("-topmost", True)
        root.lift()
        root.focus_force()
        root.after(1000, lambda: (save_screenshot(root, args.screenshot), root.destroy()))
    root.mainloop()


if __name__ == "__main__":
    main()

import math
import tkinter as tk
from tkinter import messagebox, ttk

from obj_export import save_obj_dialog


def parse_grid(text):
    grid = []
    for line in text.splitlines():
        if not line.strip():
            continue
        row = []
        for field in line.split(";"):
            point = tuple(float(value.replace(",", ".")) for value in field.split())
            if len(point) != 3 or not all(math.isfinite(value) for value in point):
                raise ValueError("Для каждой вершины нужны три конечных числа: X Y Z.")
            if any(abs(value) > 1e9 for value in point):
                raise ValueError("Модуль каждой координаты должен быть не больше 10⁹.")
            row.append(point)
        grid.append(row)
    if len(grid) < 2 or len(grid[0]) < 2 or any(len(row) != len(grid[0]) for row in grid):
        raise ValueError("Введите прямоугольную сетку, не менее 2 строк и 2 столбцов.")
    if max(len(grid), len(grid[0])) > 50:
        raise ValueError("Допускается до 50 строк и 50 столбцов.")
    return grid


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
        ttk.Label(dims, text="Вершина: X Y Z\nВершины через «;», строки с новой строки.").pack(anchor="w")
        self.grid_text = tk.Text(panel, height=7, width=30, wrap="word", font=("Consolas", 9))
        self.grid_text.pack(fill=tk.X, pady=(5, 0))
        ttk.Button(panel, text="Применить массив", command=self.apply_grid).pack(fill=tk.X, pady=5)
        examples = ttk.Frame(panel)
        examples.pack(fill=tk.X)
        ttk.Button(examples, text="Купол", command=lambda: self.fill_example("Купол")).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(examples, text="Седло", command=lambda: self.fill_example("Седло")).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        settings = ttk.LabelFrame(panel, text="Параметры построения", padding=6)
        settings.pack(fill=tk.X, pady=8)
        self.divisions = tk.StringVar(value="12")
        ttk.Label(settings, text="Разбиений u, v:").grid(row=0, column=0, sticky="w")
        spin = ttk.Spinbox(settings, from_=1, to=35, textvariable=self.divisions, width=6, command=self.draw)
        spin.grid(row=0, column=1)
        spin.bind("<Return>", self.draw)
        spin.bind("<FocusOut>", self.draw)
        self.show_control = tk.BooleanVar(value=True)
        self.show_surface = tk.BooleanVar(value=True)
        self.show_vertices = tk.BooleanVar(value=True)
        ttk.Checkbutton(settings, text="Исходный контрольный полигон", variable=self.show_control, command=self.draw).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(settings, text="Уточнённая сетка поверхности", variable=self.show_surface, command=self.draw).grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(settings, text="Вершины уточнённой сетки", variable=self.show_vertices, command=self.draw).grid(row=3, column=0, columnspan=2, sticky="w")

        ttk.Label(panel, text="Поворот вокруг вертикальной оси").pack(anchor="w")
        self.yaw = tk.DoubleVar(value=-35)
        ttk.Scale(panel, from_=-180, to=180, variable=self.yaw, command=lambda _v: self.draw()).pack(fill=tk.X)
        ttk.Label(panel, text="Наклон").pack(anchor="w")
        self.pitch = tk.DoubleVar(value=55)
        ttk.Scale(panel, from_=10, to=85, variable=self.pitch, command=lambda _v: self.draw()).pack(fill=tk.X)
        ttk.Button(panel, text="Сохранить поверхность в OBJ…",
                   command=self.save_obj).pack(fill=tk.X, pady=(9, 0))
        self.canvas = tk.Canvas(view, bg="white", highlightthickness=1, highlightbackground="#888")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self.draw)
        self.status = ttk.Label(view, padding=(2, 5))
        self.status.pack(fill=tk.X)

    def fill_example(self, kind):
        values = []
        for u in (-1, -0.33, 0.33, 1):
            row = []
            for v in (-1, -0.33, 0.33, 1):
                z = 1.25 * (1 - u * u) * (1 - v * v) if kind == "Купол" else 0.8 * (u * u - v * v)
                row.append(f"{u:g} {v:g} {z:.2f}")
            values.append("; ".join(row))
        self.grid_text.delete("1.0", tk.END)
        self.grid_text.insert("1.0", "\n".join(values))
        self.apply_grid()

    def apply_grid(self):
        try:
            grid = parse_grid(self.grid_text.get("1.0", tk.END))
        except ValueError as error:
            messagebox.showerror("Неверная сетка", str(error))
            return
        self.grid = grid
        self.mesh_divisions = None
        self.draw()

    def project(self, point):
        x, y, z = point
        yaw = math.radians(self.yaw.get())
        pitch = math.radians(self.pitch.get())
        x1 = x * math.cos(yaw) - y * math.sin(yaw)
        y1 = x * math.sin(yaw) + y * math.cos(yaw)
        y2 = y1 * math.cos(pitch) - z * math.sin(pitch)
        return x1, y2

    def sample_mesh(self, divisions):
        if self.mesh_divisions != divisions:
            params = [step / divisions for step in range(divisions + 1)]
            self.mesh = [[bezier_surface_point(self.grid, u, v) for v in params] for u in params]
            self.mesh_divisions = divisions
        return self.mesh

    def read_divisions(self):
        try:
            divisions = int(self.divisions.get())
        except ValueError as error:
            raise ValueError("Введите целое число разбиений от 1 до 35.") from error
        if not 1 <= divisions <= 35:
            raise ValueError("Введите целое число разбиений от 1 до 35.")
        return divisions

    def save_obj(self):
        try:
            divisions = self.read_divisions()
        except ValueError as error:
            messagebox.showerror("Разбиения", str(error), parent=self)
            return
        mesh = self.sample_mesh(divisions)
        width = divisions + 1
        vertices = [point for row in mesh for point in row]
        faces = []
        for i in range(divisions):
            for j in range(divisions):
                a = i * width + j
                faces.append((a, a + width, a + width + 1, a + 1))
        save_obj_dialog(self, "bezier_surface.obj", [("BezierSurface", vertices, faces)])

    def draw(self, _event=None):
        if not self.grid:
            return
        try:
            divisions = self.read_divisions()
        except ValueError as error:
            self.status.configure(text=str(error))
            return
        self.canvas.delete("all")
        controls = [[self.project(point) for point in row] for row in self.grid]
        xs, ys = zip(*(point for row in controls for point in row))
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        scale = min(max(1, width - 72) / max(max(xs) - min(xs), 1e-12),
                    max(1, height - 72) / max(max(ys) - min(ys), 1e-12))
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

        def screen(point):
            x, y = point
            return width / 2 + scale * (x - cx), height / 2 + scale * (y - cy)

        def wire(grid, **options):
            for line in [*grid, *zip(*grid)]:
                coordinates = [value for point in line for value in point]
                self.canvas.create_line(*coordinates, **options)

        if self.show_surface.get():
            mesh = self.sample_mesh(divisions)
            projected = [[screen(self.project(point)) for point in row] for row in mesh]
            wire(projected, fill="#1976d2", width=1.5)
            if self.show_vertices.get():
                for row in projected:
                    for x, y in row:
                        self.canvas.create_oval(x - 2, y - 2, x + 2, y + 2, fill="#1565c0", outline="")
        if self.show_control.get():
            projected = [[screen(point) for point in row] for row in controls]
            wire(projected, fill="#777", width=2, dash=(5, 4))
            for i, row in enumerate(projected):
                for j, point in enumerate(row):
                    x, y = point
                    self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#d32f2f", outline="white")
                    self.canvas.create_text(x + 5, y - 4, text=f"P{i},{j}", anchor="sw", fill="#555", font=("Arial", 7))
        self.status.configure(text=f"Массив {len(self.grid)} × {len(self.grid[0])}; разбиений: {divisions}; рассчитано {(divisions + 1) ** 2} вершин поверхности.")


def main():
    root = tk.Tk()
    root.title("ЛР № 12 · Вариант 12 · Поверхность Безье")
    root.geometry("1100x600")
    root.minsize(1000, 575)
    SurfaceEditor(root).pack(fill=tk.BOTH, expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()

import math
import tkinter as tk
from itertools import combinations, product
from tkinter import ttk

from obj_export import outward_faces, save_obj_dialog


ORTHOGONAL = "Ортогональная"
CENTRAL = "Центральная"
DEFAULT_VIEW = (32, -22, 4)
# Индексы соответствуют порядку вершин в make_models().
OBJ_MODELS = (
    ("Cube", (
        (0, 1, 3, 2), (0, 1, 5, 4), (0, 2, 6, 4),
        (1, 3, 7, 5), (2, 3, 7, 6), (4, 5, 7, 6),
    )),
    ("Dodecahedron", (
        (0, 10, 16, 1, 9), (0, 10, 2, 14, 8), (0, 9, 15, 4, 8),
        (1, 16, 3, 17, 11), (1, 11, 5, 15, 9), (2, 12, 3, 16, 10),
        (2, 14, 6, 18, 12), (3, 17, 7, 18, 12), (4, 15, 5, 19, 13),
        (4, 13, 6, 14, 8), (5, 19, 7, 17, 11), (6, 18, 7, 19, 13),
    )),
)


def make_models():
    cube = list(product((-1, 1), repeat=3))
    phi = (1 + math.sqrt(5)) / 2
    dodecahedron = cube.copy()
    for a, b in product((-1, 1), repeat=2):
        dodecahedron.extend([
            (0, a / phi, b * phi),
            (a / phi, b * phi, 0),
            (b * phi, 0, a / phi),
        ])
    return {"Гексаэдр (куб)": cube, "Додекаэдр": dodecahedron}


def build_edges(vertices):
    pairs = [(i, j, math.dist(vertices[i], vertices[j]))
             for i, j in combinations(range(len(vertices)), 2)]
    edge_length = min(distance for _, _, distance in pairs)
    return [(i, j) for i, j, distance in pairs
            if math.isclose(distance, edge_length, rel_tol=1e-9)]


def rotate(point, yaw, pitch):
    """Поворот вокруг Y, затем вокруг X; углы заданы в радианах."""
    x, y, z = point
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    x1, z1 = x * cy + z * sy, -x * sy + z * cy
    return x1, y * cp - z1 * sp, y * sp + z1 * cp


def project(point, mode, distance):
    x, y, z = point
    if mode == CENTRAL:
        # Камера в (0, 0, -distance), плоскость проекции на d = 2.
        depth = z + distance
        return 2 * x / depth, 2 * y / depth
    return x, y


class ProjectionApp:
    def __init__(self, root):
        root.title("ЛР № 11 · Вариант 2 · Проективные преобразования · Экспорт OBJ")
        root.geometry("1000x570")
        root.minsize(680, 440)
        self.mode = tk.StringVar(value=ORTHOGONAL)
        self.yaw, self.pitch, self.distance = (
            tk.DoubleVar(value=value) for value in DEFAULT_VIEW
        )
        self.models = []

        header = ttk.Frame(root, padding=(12, 8))
        header.pack(fill="x")
        ttk.Label(header, text="Проекция:").pack(side="left")
        selector = ttk.Combobox(
            header, textvariable=self.mode, values=(ORTHOGONAL, CENTRAL),
            state="readonly", width=18,
        )
        selector.pack(side="left", padx=8)
        selector.bind("<<ComboboxSelected>>", self.redraw)
        ttk.Button(header, text="Сбросить ракурс", command=self.reset).pack(side="right")
        export = ttk.Menubutton(header, text="Сохранить OBJ…")
        menu = tk.Menu(export, tearoff=False)
        menu.add_command(label="Оба тела", command=lambda: self.save_obj((0, 1)))
        menu.add_command(label="Гексаэдр (куб)", command=lambda: self.save_obj((0,)))
        menu.add_command(label="Додекаэдр", command=lambda: self.save_obj((1,)))
        export.configure(menu=menu)
        export.pack(side="right", padx=8)

        controls = ttk.Frame(root, padding=(12, 0, 12, 8))
        controls.pack(fill="x")
        self.values = []
        for column, (title, var, low, high) in enumerate((
            ("Поворот Y", self.yaw, -180, 180),
            ("Поворот X", self.pitch, -180, 180),
            ("Расстояние до камеры", self.distance, 3, 8),
        )):
            controls.columnconfigure(column, weight=1)
            group = ttk.Frame(controls, padding=(0, 0, 8, 0))
            group.grid(row=0, column=column, sticky="ew")
            label = ttk.Label(group, text=title)
            label.pack(anchor="w")
            slider = ttk.Scale(group, variable=var, from_=low, to=high, command=self.redraw)
            slider.pack(fill="x")
            self.values.append((title, var, label, slider))

        panes = ttk.Frame(root, padding=(8, 0, 8, 8))
        panes.pack(fill="both", expand=True)
        panes.rowconfigure(0, weight=1)
        for column, (name, vertices) in enumerate(make_models().items()):
            panes.columnconfigure(column, weight=1, uniform="models")
            edges = build_edges(vertices)
            frame = ttk.LabelFrame(panes, text=name, padding=6)
            frame.grid(row=0, column=column, sticky="nsew", padx=4)
            ttk.Label(frame, text=f"Вершины: {len(vertices)}   Рёбра: {len(edges)}").pack(anchor="w")
            canvas = tk.Canvas(frame, background="#f5f8fc", highlightthickness=0)
            canvas.pack(fill="both", expand=True, pady=(5, 0))
            self.models.append((canvas, vertices, edges))
            canvas.bind("<Configure>", self.redraw)
        self.redraw()

    def reset(self):
        for variable, value in zip((self.yaw, self.pitch, self.distance), DEFAULT_VIEW):
            variable.set(value)
        self.redraw()

    def save_obj(self, indices):
        yaw, pitch = map(math.radians, (self.yaw.get(), self.pitch.get()))
        objects = []
        for index in indices:
            _, vertices, _ = self.models[index]
            name, faces = OBJ_MODELS[index]
            offset = (-2.2, 2.2)[index] if len(indices) == 2 else 0
            rotated = [rotate(point, yaw, pitch) for point in vertices]
            points = [(x + offset, y, z) for x, y, z in rotated]
            objects.append((name, points, outward_faces(points, faces)))
        filename = objects[0][0] if len(objects) == 1 else "platonic_solids"
        save_obj_dialog(self.models[0][0].winfo_toplevel(), filename + ".obj", objects)

    def redraw(self, _event=None):
        mode = self.mode.get()
        yaw, pitch = map(math.radians, (self.yaw.get(), self.pitch.get()))
        distance = self.distance.get()
        for index, (title, variable, label, slider) in enumerate(self.values):
            suffix = f"{variable.get():.1f}" if index == 2 else f"{variable.get():.0f}°"
            label.configure(text=f"{title}: {suffix}")
            if index == 2:
                slider.configure(state="normal" if mode == CENTRAL else "disabled")
        for canvas, vertices, edges in self.models:
            canvas.delete("all")
            width, height = canvas.winfo_width(), canvas.winfo_height()
            scale = min(width, height) * (0.32 if mode == CENTRAL else 0.24)
            points = [project(rotate(p, yaw, pitch), mode, distance) for p in vertices]
            screen = [(width / 2 + scale * x, height / 2 - scale * y)
                      for x, y in points]
            for i, j in edges:
                canvas.create_line(*screen[i], *screen[j], fill="#204b78", width=2)
            for x, y in screen:
                canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#bc4f29", outline="")


if __name__ == "__main__":
    root = tk.Tk()
    app = ProjectionApp(root)
    root.mainloop()

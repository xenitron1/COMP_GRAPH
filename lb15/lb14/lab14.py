import math
import tkinter as tk
from tkinter import messagebox, ttk

from geometry import Body, EPS, METHODS, MODELS, centroid, clip_near, cross, dot, parse_xyz, sub, unit
from obj_export import outward_faces, save_obj_dialog


DEFAULT_EYE = (4, 3, 5)
AXIS_COLORS = ("#bd3737", "#207859", "#315dae")
FACE_COLORS = ("#72b1e6", "#a6cdf0", "#689bcc", "#95cef2", "#4b8abb", "#84bde5")


class Camera:
    def __init__(self, eye, width, height, zoom):
        self.eye = eye
        distance = math.hypot(*eye)
        self.forward = unit(tuple(-x for x in eye)) if distance > EPS else (0, 0, -1)
        up = (0, 0, 1) if abs(self.forward[1]) > .98 else (0, 1, 0)
        self.right = unit(cross(self.forward, up))
        self.up = cross(self.right, self.forward)
        self.center = (width / 2, height / 2)
        self.focal = min(width, height) * .31 * max(1.0, distance) * zoom
        self.near = max(.035, distance * 1e-8)

    def view(self, point):
        relative = sub(point, self.eye)
        return dot(relative, self.right), dot(relative, self.up), dot(relative, self.forward)

    def screen(self, point):
        x, y, depth = point
        return self.center[0] + self.focal * x / depth, self.center[1] - self.focal * y / depth


class RobertsApp:
    def __init__(self, root):
        self.root = root
        root.title("ЛР № 14 · Вариант 2 · Первый этап алгоритма Робертса")
        root.geometry("1030x610")
        root.minsize(910, 570)
        self.eye = DEFAULT_EYE
        self.zoom = tk.DoubleVar(value=1)
        self.show_all = tk.BooleanVar(value=False)
        self.show_grid = tk.BooleanVar(value=True)
        self.body = None

        main = ttk.Frame(root, padding=8)
        main.pack(fill="both", expand=True)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)
        panel = ttk.Frame(main, padding=(0, 0, 8, 0))
        panel.grid(row=0, column=0, sticky="ns")
        scene = ttk.Frame(main)
        scene.grid(row=0, column=1, sticky="nsew")
        self.build_controls(panel)
        self.build_scene(scene)
        self.load_example()

    def build_controls(self, panel):
        ttk.Label(panel, text="Модель варианта 2").pack(anchor="w")
        self.model = ttk.Combobox(panel, values=tuple(MODELS), state="readonly", width=33)
        self.model.current(0)
        self.model.pack(fill="x", pady=(2, 4))
        self.model.bind("<<ComboboxSelected>>", self.load_example)
        ttk.Button(panel, text="Восстановить пример", command=self.load_example).pack(fill="x")
        ttk.Label(panel, text="Вершины тела: X Y Z (одна строка на точку)").pack(anchor="w", pady=(9, 3))
        editor = ttk.Frame(panel)
        editor.pack(fill="x")
        self.vertices = tk.Text(editor, height=8, width=31, wrap="none", font=("Consolas", 10))
        scrollbar = ttk.Scrollbar(editor, command=self.vertices.yview)
        self.vertices.configure(yscrollcommand=scrollbar.set)
        self.vertices.pack(side="left", fill="x", expand=True)
        scrollbar.pack(side="right", fill="y")
        ttk.Button(panel, text="Построить тело по вершинам", command=self.apply_vertices).pack(fill="x", pady=(4, 9))

        ttk.Label(panel, text="Точка наблюдения E: X Y Z").pack(anchor="w")
        self.eye_entry = ttk.Entry(panel)
        self.eye_entry.insert(0, "4 3 5")
        self.eye_entry.pack(fill="x", pady=3)
        self.eye_entry.bind("<Return>", self.apply_eye)
        eye_buttons = ttk.Frame(panel)
        eye_buttons.pack(fill="x")
        ttk.Button(eye_buttons, text="Применить E", command=self.apply_eye).pack(side="left", fill="x", expand=True)
        ttk.Button(eye_buttons, text="Вид с другой стороны", command=self.reverse_eye).pack(side="right", padx=(4, 0))

        ttk.Label(panel, text="Коэффициенты плоскостей").pack(anchor="w", pady=(9, 3))
        self.method = ttk.Combobox(panel, values=METHODS, state="readonly")
        self.method.current(0)
        self.method.pack(fill="x")
        self.method.bind("<<ComboboxSelected>>", self.update_results)

        self.zoom_label = ttk.Label(panel)
        self.zoom_label.pack(anchor="w", pady=(9, 0))
        ttk.Scale(panel, from_=.35, to=2.2, variable=self.zoom, command=self.draw).pack(fill="x")
        ttk.Checkbutton(panel, text="Масштабная сетка XY", variable=self.show_grid,
                        command=self.draw).pack(anchor="w", pady=(6, 0))
        ttk.Checkbutton(panel, text="Исходный каркас (все рёбра)", variable=self.show_all,
                        command=self.draw).pack(anchor="w")
        ttk.Button(panel, text="Сохранить тело в OBJ…", command=self.save_obj).pack(fill="x", pady=(8, 0))

    def build_scene(self, scene):
        self.canvas = tk.Canvas(scene, bg="#f8fbff", highlightthickness=1,
                                highlightbackground="#aebbc9")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.draw)
        ttk.Label(scene, text="Матрица тела V: каждый столбец плоскости показан строкой таблицы").pack(anchor="w", pady=(5, 2))
        matrix = ttk.Frame(scene)
        matrix.pack(fill="x")
        columns = ("face", "a", "b", "c", "d", "f", "status")
        self.table = ttk.Treeview(matrix, columns=columns, show="headings", height=6, selectmode="browse")
        for column, title, width in zip(columns, ("Грань", "a", "b", "c", "d", "F(E)", "Положение"),
                                        (57, 64, 64, 64, 70, 80, 120)):
            self.table.heading(column, text=title)
            self.table.column(column, width=width, minwidth=48, anchor="center")
        self.table.tag_configure("front", background="#e0f0ff")
        scroll = ttk.Scrollbar(matrix, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="x", expand=True)
        scroll.pack(side="right", fill="y")
        self.table.bind("<<TreeviewSelect>>", self.draw)
        self.status = ttk.Label(scene)
        self.status.pack(anchor="w", pady=(4, 0))

    def load_example(self, _event=None):
        points = MODELS[self.model.get()]
        self.vertices.delete("1.0", "end")
        self.vertices.insert("1.0", "\n".join(" ".join(f"{v:g}" for v in p) for p in points))
        self.apply_vertices()

    def apply_vertices(self):
        try:
            vertices = []
            for number, line in enumerate(self.vertices.get("1.0", "end").splitlines(), 1):
                if line.strip():
                    try:
                        vertices.append(parse_xyz(line))
                    except ValueError as error:
                        raise ValueError(f"Строка {number}: {error}") from error
            body = Body(vertices)
        except ValueError as error:
            messagebox.showerror("Проверьте вершины", str(error), parent=self.root)
            return
        self.body = body
        self.update_results()

    def apply_eye(self, _event=None):
        try:
            self.eye = parse_xyz(self.eye_entry.get())
        except ValueError as error:
            messagebox.showerror("Точка наблюдения", str(error), parent=self.root)
            return
        self.update_results()

    def reverse_eye(self):
        center = self.body.center
        eye = tuple(2 * c - e for c, e in zip(center, self.eye))
        self.eye_entry.delete(0, "end")
        self.eye_entry.insert(0, " ".join(f"{x:.12g}" for x in eye))
        self.apply_eye()

    def update_results(self, _event=None):
        method = self.method.current()
        self.values = self.body.visibility(self.eye, method)
        self.front = {i for i, value in enumerate(self.values) if value < -EPS}
        self.table.delete(*self.table.get_children())
        for i, plane in enumerate(self.body.planes[method]):
            value = self.values[i]
            state = "Лицевая" if i in self.front else "Нелицевая" if value > EPS else "Касательная"
            numbers = (*self.body.world_plane(plane), value * self.body.radius)
            self.table.insert("", "end", iid=str(i),
                              values=(f"Г{i + 1}", *(f"{v:.5g}" for v in numbers), state),
                              tags=("front",) if i in self.front else ())
        counts = (len(self.body.points), len(self.body.edge_faces), len(self.body.faces))
        note = f"Точек: {counts[0]} · рёбер: {counts[1]} · граней: {counts[2]} · лицевых: {len(self.front)}"
        self.status.configure(text=f"{note} · Δ методов: {self.body.max_error:.1e}")
        self.draw()

    def save_obj(self):
        indices = sorted({i for face in self.body.faces for i in face})
        remap = {old: new for new, old in enumerate(indices)}
        vertices = [self.body.vertices[i] for i in indices]
        faces = [tuple(remap[i] for i in face) for face in self.body.faces]
        save_obj_dialog(self.root, "roberts_body.obj",
                        [("RobertsBody", vertices, outward_faces(vertices, faces))])

    def draw_grid(self, camera):
        center = self.body.center
        radius = self.body.radius
        power = math.floor(math.log10(radius / 3))
        step = 10 ** power
        step = next(step * m for m in (1, 2, 5, 10) if step * m >= radius / 3)
        limits = [(round(c / step) - 5, round(c / step) + 5) for c in center]
        x0, x1 = (i * step for i in limits[0])
        y0, y1 = (i * step for i in limits[1])

        def segment(a, b, color, width=1, label=None):
            view = clip_near([camera.view(self.body.local(p)) for p in (a, b)], camera.near, False)
            if len(view) == 2:
                start, end = [camera.screen(p) for p in view]
                self.canvas.create_line(*start, *end, fill=color, width=width, arrow="last" if label else "none")
                if label:
                    self.canvas.create_text(*end, text=label, anchor="sw", fill=color, font=("Arial", 10, "bold"))

        if self.show_grid.get():
            for i in range(limits[0][0], limits[0][1] + 1):
                segment((i * step, y0, 0), (i * step, y1, 0), "#d8e2ec")
            for i in range(limits[1][0], limits[1][1] + 1):
                segment((x0, i * step, 0), (x1, i * step, 0), "#d8e2ec")
        for axis, (label, color) in enumerate(zip("XYZ", AXIS_COLORS)):
            start = [0.0, 0.0, 0.0]
            end = start.copy()
            start[axis] = center[axis] - 1.3 * radius
            end[axis] = center[axis] + 1.3 * radius
            segment(start, end, color, 2, label)
        if self.show_grid.get():
            self.canvas.create_text(12, 12, text=f"Сетка XY (Z = 0), шаг {step:g}",
                                    anchor="nw", fill="#435c74")

    def draw(self, _event=None):
        if self.body is None:
            return
        zoom = self.zoom.get()
        self.zoom_label.configure(text=f"Масштаб сцены: {zoom:.2f}×")
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        camera = Camera(self.body.local(self.eye), width, height, zoom)
        self.canvas.delete("all")
        self.draw_grid(camera)
        view = [camera.view(point) for point in self.body.points]
        selected = self.table.selection()
        chosen = int(selected[0]) if selected else None
        wireframe = self.show_all.get()

        if not wireframe:
            for index in sorted(self.front):
                polygon = clip_near([view[i] for i in self.body.faces[index]], camera.near)
                if len(polygon) >= 3:
                    xy = [camera.screen(p) for p in polygon]
                    fill = "#ffc46c" if index == chosen else FACE_COLORS[index % len(FACE_COLORS)]
                    self.canvas.create_polygon(*xy, fill=fill)
                    self.canvas.create_text(*centroid(xy), text=f"Г{index + 1}", fill="#18334e")

        for (i, j), adjacent in self.body.edge_faces.items():
            visible = any(index in self.front for index in adjacent)
            if not (visible or wireframe):
                continue
            segment = clip_near([view[i], view[j]], camera.near, closed=False)
            if len(segment) == 2:
                color = "#bc600d" if chosen in adjacent else "#193b64" if visible else "#8a98ab"
                self.canvas.create_line(*(camera.screen(p) for p in segment), fill=color,
                                        width=2 if visible else 1, dash=() if visible else (4, 4))
        if not self.front:
            self.canvas.create_text(width / 2, height - 24, text="Нет лицевых граней: E внутри тела или на его границе.",
                                    fill="#603712")


if __name__ == "__main__":
    root = tk.Tk()
    RobertsApp(root)
    root.mainloop()

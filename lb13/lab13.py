import math
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageTk


SIZE = (430, 360)
SUBJECT = [(40, 35), (375, 35), (375, 310), (280, 310),
           (280, 105), (140, 105), (140, 310), (40, 310)]
WINDOW = [(65, 138), (330, 122), (405, 220), (330, 283), (70, 289), (25, 218)]
DEFAULT_COLOR = "#56c6a9"
EPS = 1e-8


def edges(points):
    return zip(points, points[1:] + points[:1])


def side(a, b, point):
    return ((b[0] - a[0]) * (point[1] - a[1])
            - (b[1] - a[1]) * (point[0] - a[0]))


def parse_points(text):
    points = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            x, y = map(float, line.replace(",", ".").split())
        except ValueError as error:
            raise ValueError(f"Строка {number}: нужны две координаты X Y через пробел.") from error
        if not all(math.isfinite(v) and abs(v) <= 1e6 for v in (x, y)):
            raise ValueError(f"Строка {number}: координаты должны быть в пределах ±1 000 000.")
        if not points or points[-1] != (x, y):
            points.append((x, y))
    if len(points) > 1 and points[-1] == points[0]:
        points.pop()
    return points


def window_orientation(window):
    if len(set(window)) != len(window):
        raise ValueError("Вершины окна не должны повторяться.")
    orientation = 0
    for a, b in edges(window):
        for point in window:
            value = side(a, b, point)
            if value != 0:
                sign = 1 if value > 0 else -1
                if orientation and sign != orientation:
                    raise ValueError("Окно должно быть выпуклым; вводите вершины по контуру.")
                orientation = sign
    if not orientation:
        raise ValueError("Отсекающее окно должно иметь ненулевую площадь.")
    return orientation


def clip_polygon(subject, window):
    orientation = window_orientation(window)
    result = subject
    for a, b in edges(window):
        if not result:
            break
        output = []
        previous = result[-1]
        old = orientation * side(a, b, previous)
        for current in result:
            new = orientation * side(a, b, current)
            if (old >= 0) != (new >= 0):
                t = old / (old - new)
                x = previous[0] + t * (current[0] - previous[0])
                y = previous[1] + t * (current[1] - previous[1])
                output.append((x, y))
            if new >= 0:
                output.append(current)
            previous, old = current, new
        result = output
    return result


def scan_spans(points, size):
    """Возвращает полуоткрытые интервалы пикселей (y, start, stop)."""
    if len(points) < 3:
        return
    width, height = size
    links = [(a, b) if a[1] < b[1] else (b, a)
             for a, b in edges(points) if a[1] != b[1]]
    for y in range(height):
        scan_y = y + 0.5
        crossings = []
        for (x1, y1), (x2, y2) in links:
            if y1 <= scan_y < y2:
                x = x1 + (scan_y - y1) / (y2 - y1) * (x2 - x1)
                crossings.append(x)
        crossings.sort()
        for left, right in zip(crossings[::2], crossings[1::2]):
            if right - left <= EPS:
                continue
            start = max(0, math.ceil(round(left - 0.5, 8)))
            stop = min(width, math.ceil(round(right - 0.5, 8)))
            if start < stop:
                yield y, start, stop


def rasterize(points, color, size=SIZE):
    mask = Image.new("L", size)
    count = 0
    for y, start, stop in scan_spans(points, size):
        mask.paste(255, (start, y, stop, y + 1))
        count += stop - start
    padded = ImageOps.expand(mask, border=1)
    interior = padded.filter(ImageFilter.MinFilter(3)).crop((1, 1, size[0] + 1, size[1] + 1))
    outline = ImageChops.subtract(mask, interior)
    result = Image.new("RGB", size, "white")
    result.paste(color, (0, 0), mask)
    result.paste("#173c42", (0, 0), outline)
    return result, count


class PolygonApp:
    def __init__(self, root):
        self.root = root
        self.color = DEFAULT_COLOR
        self.active = tk.StringVar(value="subject")
        self.inputs = {}
        self.result = None
        root.title("ЛР № 13 — Отсечение и закрашивание многоугольников")
        root.resizable(False, False)

        main = ttk.Frame(root, padding=8)
        main.pack(fill="both", expand=True)
        controls = ttk.Frame(main)
        controls.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 7))
        ttk.Button(controls, text="Отсечь и залить", command=self.render).pack(side="left")
        ttk.Button(controls, text="Цвет заливки…", command=self.choose_color).pack(side="left", padx=5)
        self.swatch = tk.Label(controls, width=9, bg=self.color, text=self.color)
        self.swatch.pack(side="left")
        ttk.Button(controls, text="Сохранить PNG…", command=self.save).pack(side="right")
        ttk.Button(controls, text="Загрузить пример", command=self.example).pack(side="right", padx=5)

        title_input = ttk.LabelFrame(main, text="Исходный контур и выпуклое окно", padding=5)
        title_input.grid(row=1, column=0, padx=(0, 4))
        title_output = ttk.LabelFrame(main, text="Результат отсечения на растре 430 × 360", padding=5)
        title_output.grid(row=1, column=1, padx=(4, 0))
        self.preview = tk.Label(title_input, borderwidth=0, highlightthickness=0)
        self.preview.pack()
        self.preview.bind("<Button-1>", self.add_vertex)
        self.output = tk.Label(title_output, borderwidth=0, highlightthickness=0)
        self.output.pack()

        for column, (key, title) in enumerate((
            ("subject", "Многоугольник (серый)"), ("window", "Окно (синее)"),
        )):
            block = ttk.Frame(main)
            block.grid(row=2, column=column, sticky="ew", padx=5, pady=(6, 0))
            ttk.Radiobutton(block, text=title, variable=self.active, value=key).pack(anchor="w")
            text = tk.Text(block, height=5, width=22, wrap="none", font=("Consolas", 10))
            scrollbar = ttk.Scrollbar(block, command=text.yview)
            scrollbar.pack(side="right", fill="y")
            text.configure(yscrollcommand=scrollbar.set)
            text.pack(fill="x")
            text.bind("<<Modified>>", self.on_edit)
            self.inputs[key] = text

        hint = "Одна вершина на строку: X Y. Щелчок слева добавляет вершину выбранного контура."
        ttk.Label(main, text=hint).grid(row=3, column=0, columnspan=2, sticky="w", pady=(5, 0))
        self.status = ttk.Label(main)
        self.status.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.example()

    def read_points(self, key):
        return parse_points(self.inputs[key].get("1.0", "end-1c"))

    def example(self):
        for key, points in (("subject", SUBJECT), ("window", WINDOW)):
            text = self.inputs[key]
            text.delete("1.0", "end")
            text.insert("1.0", "\n".join(f"{x} {y}" for x, y in points))
        self.render()

    def add_vertex(self, event):
        text = self.inputs[self.active.get()]
        if text.get("1.0", "end-1c").strip():
            text.insert("end", "\n")
        text.insert("end", f"{event.x} {event.y}")
        text.see("end")

    def on_edit(self, event):
        if not event.widget.edit_modified():
            return
        event.widget.edit_modified(False)
        self.draw_preview()
        if self.result is not None and self.result_inputs != self.current_inputs():
            self.result = None
            self.show_image(self.output, Image.new("RGB", SIZE, "white"))
            self.status.configure(text="Координаты изменены. Нажмите «Отсечь и залить».")

    def current_inputs(self):
        return tuple(text.get("1.0", "end-1c") for text in self.inputs.values())

    def draw_preview(self):
        image = Image.new("RGB", SIZE, "#f5f8fc")
        draw = ImageDraw.Draw(image)
        for key, color in (("subject", "#546174"), ("window", "#225fbd")):
            try:
                points = self.read_points(key)
            except ValueError:
                continue
            if len(points) >= 2:
                path = points + points[:1] if len(points) >= 3 else points
                draw.line(path, fill=color, width=2)
            for x, y in points:
                draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=color)
        self.show_image(self.preview, image)

    @staticmethod
    def show_image(label, image):
        label.photo = ImageTk.PhotoImage(image)
        label.configure(image=label.photo)

    def render(self):
        try:
            subject = self.read_points("subject")
            window = self.read_points("window")
            if len(subject) < 3 or len(window) < 3:
                raise ValueError("В каждом контуре должно быть не менее трёх вершин.")
            if not any(side(subject[0], subject[1], p) for p in subject[2:]):
                raise ValueError("Вершины исходного многоугольника лежат на одной прямой.")
            clipped = clip_polygon(subject, window)
        except ValueError as error:
            messagebox.showerror("Проверьте координаты", str(error), parent=self.root)
            return
        self.result, count = rasterize(clipped, self.color)
        self.result_inputs = self.current_inputs()
        self.draw_preview()
        self.show_image(self.output, self.result)
        text = (f"Пикселей в области: {count:,}; цвет заливки {self.color}."
                if count else "На растре нет пикселей внутри пересечения.")
        self.status.configure(text=text.replace(",", " "))

    def choose_color(self):
        _, selected = colorchooser.askcolor(self.color, parent=self.root, title="Цвет заливки")
        if not selected:
            return
        self.color = selected
        red, green, blue = (int(selected[i:i + 2], 16) for i in (1, 3, 5))
        foreground = "white" if 0.299 * red + 0.587 * green + 0.114 * blue < 128 else "black"
        self.swatch.configure(bg=selected, fg=foreground, text=selected)
        if self.result is not None and self.result_inputs == self.current_inputs():
            self.render()

    def save(self):
        if self.result is None or self.result_inputs != self.current_inputs():
            messagebox.showinfo("Нет готового растра", "Сначала выполните отсечение.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".png", filetypes=[("PNG", "*.png")],
        )
        if path:
            try:
                self.result.save(path, format="PNG")
            except OSError as error:
                messagebox.showerror("Не удалось сохранить файл", str(error), parent=self.root)


if __name__ == "__main__":
    root = tk.Tk()
    PolygonApp(root)
    root.mainloop()

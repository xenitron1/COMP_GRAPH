import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from tkinter import filedialog, messagebox


def outward_faces(vertices, faces):
    """Ориентирует грани замкнутого выпуклого тела наружу."""
    center = tuple(sum(axis) / len(vertices) for axis in zip(*vertices))
    for face in faces:
        a, b, c = (vertices[i] for i in face[:3])
        x, y, z = (end - start for start, end in zip(a, b))
        u, v, w = (end - start for start, end in zip(a, c))
        normal = (y * w - z * v, z * u - x * w, x * v - y * u)
        toward_center = sum(n * (middle - start) for n, middle, start in zip(normal, center, a))
        yield face[::-1] if toward_center > 0 else face


def write_obj(path, objects):
    """Записывает модели (имя, вершины, грани с индексами от 0) в OBJ."""
    path = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            output.write("# Wavefront OBJ\n")
            offset = 1
            for name, vertices, faces in objects:
                output.write(f"\no {name}\n")
                for x, y, z in vertices:
                    output.write(f"v {x:.17g} {y:.17g} {z:.17g}\n")
                for face in faces:
                    output.write("f " + " ".join(str(i + offset) for i in face) + "\n")
                offset += len(vertices)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def save_obj_dialog(parent, filename, objects):
    path = filedialog.asksaveasfilename(
        parent=parent, title="Сохранить 3D-модель", initialfile=filename,
        defaultextension=".obj", filetypes=[("Wavefront OBJ", "*.obj")],
    )
    if path:
        try:
            write_obj(path, objects)
        except OSError as error:
            messagebox.showerror("Не удалось сохранить OBJ", str(error), parent=parent)
        else:
            messagebox.showinfo("OBJ сохранён", path, parent=parent)

import math
from itertools import combinations


EPS = 1e-8
METHODS = ("Система с d = 1", "По нормали", "Метод Ньюэла")
MODELS = {
    "Параллелепипед": [
        (x + .28 * z, y + .17 * z, z)
        for z in (-.6, .6) for x in (-1.25, 1.25) for y in (-.8, .8)
    ],
    "Треугольная призма": [
        (x, y, z) for z in (-.85, .85)
        for x, y in ((-1.15, -.7), (1.15, -.7), (.1, 1.05))
    ],
    "Произвольное выпуклое тело": [
        (-1.25, 0, 0), (1.1, 0, 0), (0, -1, 0), (0, .85, 0),
        (.17, -.08, 1.15), (-.28, .12, -.77),
    ],
}


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def unit(v):
    length = math.hypot(*v)
    return tuple(x / length for x in v)


def centroid(points):
    return tuple(math.fsum(coordinates) / len(points) for coordinates in zip(*points))


def parse_xyz(text):
    values = tuple(float(part.replace(",", ".")) for part in text.split())
    if len(values) != 3 or not all(math.isfinite(x) and abs(x) <= 1e6 for x in values):
        raise ValueError("Введите три конечных координаты X Y Z (модуль не больше 10⁶).")
    return values


def planar_hull(indices, points, normal):
    origin = points[indices[0]]
    u = unit(sub(points[indices[1]], origin))
    v = cross(normal, u)
    coords = sorted((dot(sub(points[i], origin), u),
                     dot(sub(points[i], origin), v), i) for i in indices)

    def chain(ordered):
        result = []
        for p in ordered:
            while len(result) >= 2:
                a, b = result[-2:]
                turn = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
                if turn > EPS:
                    break
                result.pop()
            result.append(p)
        return result[:-1]

    return tuple(p[2] for p in chain(coords) + chain(reversed(coords)))


def hull_faces(points):
    """По опорным плоскостям восстанавливает грани выпуклой оболочки."""
    supports = {}
    for i, j, k in combinations(range(len(points)), 3):
        origin = points[i]
        n = cross(sub(points[j], origin), sub(points[k], origin))
        if math.hypot(*n) <= EPS:
            continue
        n = unit(n)
        distances = [dot(n, sub(p, origin)) for p in points]
        low, high = min(distances), max(distances)
        if low < -EPS and high > EPS:
            continue
        if low >= -EPS and high <= EPS:
            raise ValueError("Точки копланарны: требуется объёмное тело.")
        key = tuple(m for m, distance in enumerate(distances) if abs(distance) <= EPS)
        supports.setdefault(key, n)
    faces = [planar_hull(indices, points, n) for indices, n in sorted(supports.items())]
    if len(faces) < 4:
        raise ValueError("По этим точкам нельзя построить объёмное тело.")
    return faces


def solve_d_one(points):
    """Решает [xᵢ yᵢ zᵢ][a b c]ᵀ = −1 методом Гаусса."""
    rows = [[*p, -1.0] for p in points[:3]]
    for i in range(3):
        pivot = max(range(i, 3), key=lambda j: abs(rows[j][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        divisor = rows[i][i]
        if abs(divisor) < 1e-13:
            raise ValueError("Вершины слишком близки к вырожденной конфигурации.")
        rows[i] = [value / divisor for value in rows[i]]
        for j in range(3):
            if j != i:
                factor = rows[j][i]
                rows[j] = [b - factor * a for a, b in zip(rows[i], rows[j])]
    return tuple(row[-1] for row in rows), 1.0


def normal_plane(points):
    a, b, c = points[:3]
    n = cross(sub(b, a), sub(c, a))
    return n, -dot(n, a)


def newell_plane(points):
    a = b = c = 0.0
    for (x, y, z), (u, v, w) in zip(points, points[1:] + points[:1]):
        a += (y - v) * (z + w)
        b += (z - w) * (x + u)
        c += (x - u) * (y + v)
    n = (a, b, c)
    return n, -dot(n, points[0])


def inward_plane(raw):
    # Начало локальной системы — среднее точек, строго внутри оболочки.
    n, d = raw
    factor = math.copysign(math.hypot(*n), d)
    return tuple(x / factor for x in (*n, d))


def plane_value(plane, point):
    return dot(plane[:3], point) + plane[3]


class Body:
    def __init__(self, vertices):
        if not 4 <= len(vertices) <= 40 or len(set(vertices)) != len(vertices):
            raise ValueError("Нужно от 4 до 40 различных точек.")
        self.vertices = tuple(vertices)
        self.center = centroid(vertices)
        self.radius = max(math.dist(point, self.center) for point in vertices)
        self.points = [self.local(p) for p in vertices]
        self.faces = hull_faces(self.points)
        self.edge_faces = {}
        self.planes = [[] for _ in METHODS]
        self.max_error = 0.0

        for index, face in enumerate(self.faces):
            points = [self.points[i] for i in face]
            planes = [inward_plane(method(points))
                      for method in (solve_d_one, normal_plane, newell_plane)]
            for planes_by_method, plane in zip(self.planes, planes):
                if (plane[3] <= EPS
                        or any(plane_value(plane, p) < -10 * EPS for p in self.points)
                        or any(abs(plane_value(plane, p)) > 10 * EPS for p in points)):
                    raise ValueError("Не удалось надёжно проверить плоскости оболочки.")
                planes_by_method.append(plane)
                self.max_error = max(self.max_error, *(abs(x - y) for x, y in zip(plane, planes[0])))
            for a, b in zip(face, face[1:] + face[:1]):
                edge = tuple(sorted((a, b)))
                self.edge_faces.setdefault(edge, []).append(index)
        if any(len(faces) != 2 for faces in self.edge_faces.values()):
            raise ValueError("Не удалось получить замкнутую выпуклую оболочку.")

    def local(self, world):
        return tuple(v / self.radius for v in sub(world, self.center))

    def world_plane(self, plane):
        n = plane[:3]
        return (*n, self.radius * plane[3] - dot(n, self.center))

    def visibility(self, position, method):
        eye = self.local(position)
        return [plane_value(plane, eye) for plane in self.planes[method]]


def clip_near(points, near, closed=True):
    """Обрезает многоугольник или отрезок в системе камеры по z ≥ near."""
    result = []
    previous = points[-1] if closed else points[0]
    for current in points:
        old, new = previous[2], current[2]
        if (old >= near) != (new >= near):
            t = (near - old) / (new - old)
            xy = tuple(a + t * (b - a) for a, b in zip(previous[:2], current[:2]))
            result.append((*xy, near))
        if new >= near:
            result.append(current)
        previous = current
    return result

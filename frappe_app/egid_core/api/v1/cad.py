"""Survey-aware CAD calibration helpers for EGID industrial assets.

All target coordinates must be projected coordinates in metres from an explicitly
identified CRS. This module does not guess CRS, georeference a drawing from one pin,
or certify legal parcel boundaries.
"""
import math


def _finite_number(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be numeric")
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite")
    return number


def _solve_3x3(matrix, vector):
    augmented = [list(map(float, row)) + [float(value)] for row, value in zip(matrix, vector)]
    for column in range(3):
        pivot = max(range(column, 3), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-12:
            raise ValueError("Control points are collinear or geometrically insufficient")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        augmented[column] = [value / scale for value in augmented[column]]
        for row in range(3):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [
                augmented[row][i] - factor * augmented[column][i]
                for i in range(4)
            ]
    return [augmented[i][3] for i in range(3)]


def _fit_axis(rows, values):
    normal = [[sum(row[i] * row[j] for row in rows) for j in range(3)] for i in range(3)]
    rhs = [sum(row[i] * value for row, value in zip(rows, values)) for i in range(3)]
    return _solve_3x3(normal, rhs)


def calibrate_affine(control_points):
    """Fit X=a*x+b*y+c, Y=d*x+e*y+f using >=3 non-collinear control pairs."""
    if not isinstance(control_points, list) or not 3 <= len(control_points) <= 100:
        raise ValueError("Provide between 3 and 100 survey control point pairs")
    source_points, target_x, target_y = [], [], []
    for index, point in enumerate(control_points, 1):
        if not isinstance(point, dict):
            raise ValueError(f"Control point {index} must be an object")
        x = _finite_number(point.get("source_x"), f"Control point {index} source_x")
        y = _finite_number(point.get("source_y"), f"Control point {index} source_y")
        tx = _finite_number(point.get("target_x"), f"Control point {index} target_x")
        ty = _finite_number(point.get("target_y"), f"Control point {index} target_y")
        source_points.append((x, y))
        target_x.append(tx)
        target_y.append(ty)
    # Center source coordinates before forming normal equations. This materially
    # improves numerical conditioning for CAD drawings with large grid offsets.
    mean_x = sum(point[0] for point in source_points) / len(source_points)
    mean_y = sum(point[1] for point in source_points) / len(source_points)
    rows = [[x - mean_x, y - mean_y, 1.0] for x, y in source_points]
    ax, bx, cx_centered = _fit_axis(rows, target_x)
    ay, by, cy_centered = _fit_axis(rows, target_y)
    cx = cx_centered - ax * mean_x - bx * mean_y
    cy = cy_centered - ay * mean_x - by * mean_y
    residuals = []
    # Parameters are expressed in the original source-coordinate frame, so
    # evaluate residuals against the original (not centered) source coordinates.
    for (source_x, source_y), tx, ty in zip(source_points, target_x, target_y):
        predicted_x = ax * source_x + bx * source_y + cx
        predicted_y = ay * source_x + by * source_y + cy
        residuals.append(math.hypot(predicted_x - tx, predicted_y - ty))
    rms = math.sqrt(sum(value * value for value in residuals) / len(residuals))
    return {
        "method": "2D Affine Least Squares",
        "parameters": {"x": [ax, bx, cx], "y": [ay, by, cy]},
        "control_points_count": len(rows),
        "residuals_m": residuals,
        "rms_error_m": rms,
        "max_residual_m": max(residuals),
        "target_units": "metres",
    }


def _crosses_itself(points):
    """True when two sides that are not neighbours touch or cross: such a boundary has no single true area."""
    def side(a, b, c):
        value = (b["x"] - a["x"]) * (c["y"] - a["y"]) - (b["y"] - a["y"]) * (c["x"] - a["x"])
        size = math.hypot(b["x"] - a["x"], b["y"] - a["y"]) * math.hypot(c["x"] - a["x"], c["y"] - a["y"])
        return 0 if abs(value) <= 1e-9 * size else 1 if value > 0 else -1

    def within(a, b, c):
        return min(a["x"], b["x"]) <= c["x"] <= max(a["x"], b["x"]) and min(a["y"], b["y"]) <= c["y"] <= max(a["y"], b["y"])

    # A repeated closing point is the same corner, not a crossing.
    ring = points[:-1] if len(points) > 3 and points[0] == points[-1] else points
    sides = [(point, ring[(index + 1) % len(ring)]) for index, point in enumerate(ring)]
    for first, (a, b) in enumerate(sides):
        for second in range(first + 2, len(sides)):
            if first == 0 and second == len(sides) - 1:
                continue
            c, d = sides[second]
            turns = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
            if turns[0] * turns[1] < 0 and turns[2] * turns[3] < 0:
                return True
            if any(turn == 0 and within(*check) for turn, check in zip(turns, ((a, b, c), (a, b, d), (c, d, a), (c, d, b)))):
                return True
    return False


def transform_polygon(vertices, parameters):
    """Transform source vertices to projected target coordinates and measure them."""
    if not isinstance(vertices, list) or len(vertices) < 3:
        raise ValueError("A parcel polygon requires at least three vertices")
    x_params = parameters["x"]
    y_params = parameters["y"]
    transformed = []
    for index, point in enumerate(vertices, 1):
        if not isinstance(point, dict):
            raise ValueError(f"Vertex {index} must be an object")
        x = _finite_number(point.get("x"), f"Vertex {index} x")
        y = _finite_number(point.get("y"), f"Vertex {index} y")
        transformed.append({
            "x": x_params[0] * x + x_params[1] * y + x_params[2],
            "y": y_params[0] * x + y_params[1] * y + y_params[2],
        })
    if _crosses_itself(transformed):
        raise ValueError("The parcel boundary crosses itself. Check the order of the points")
    twice_area = 0.0
    perimeter = 0.0
    for index, point in enumerate(transformed):
        nxt = transformed[(index + 1) % len(transformed)]
        twice_area += point["x"] * nxt["y"] - nxt["x"] * point["y"]
        perimeter += math.hypot(nxt["x"] - point["x"], nxt["y"] - point["y"])
    area = abs(twice_area) / 2.0
    if area <= 1e-8:
        raise ValueError("Transformed parcel polygon has zero or invalid area")
    return {
        "vertices": transformed,
        "area_sqm": area,
        "perimeter_m": perimeter,
        "boundary_status": "Pending Survey Review",
    }

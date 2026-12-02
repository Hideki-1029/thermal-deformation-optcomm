"""Panel-local component placement and the closed outer box.

Component origins in the spec are checked against these formulas. The gap
along the inward normal comes from ``face_gap_m``, not from a hand-typed
global coordinate.
"""

from __future__ import annotations

from collections.abc import Sequence


Point = tuple[float, float, float]
PanelFrame = tuple[str, Point, Point, Point, float, float]


def origin_from_mount(
    panel_origin: Point,
    x_dir: Point,
    y_dir: Point,
    size: Point,
    uv: tuple[float, float],
    gap_m: float,
) -> Point:
    """Axis-aligned brick origin for a panel-local corner and a face gap.

    ``uv`` is the in-plane position of the brick's minimum corner. The brick
    stays aligned with the global XYZ axes. It is shifted along the inward
    normal until the corner nearest the outside of the panel is ``gap_m``
    inside the panel plane.
    """
    normal = _unit(_cross(x_dir, y_dir))
    inward = tuple(-component for component in normal)
    base = tuple(
        panel_origin[index] + uv[0] * x_dir[index] + uv[1] * y_dir[index]
        for index in range(3)
    )
    outward_extent = sum(max(normal[index], 0.0) * size[index] for index in range(3))
    shift = gap_m + outward_extent
    return tuple(base[index] + shift * inward[index] for index in range(3))


def mount_uv(panel_origin: Point, x_dir: Point, y_dir: Point, origin: Point) -> tuple[float, float]:
    delta = tuple(origin[index] - panel_origin[index] for index in range(3))
    return (_dot(delta, x_dir), _dot(delta, y_dir))


def assert_orthonormal(x_dir: Point, y_dir: Point, label: str) -> None:
    if abs(_norm(x_dir) - 1.0) > 1.0e-6 or abs(_norm(y_dir) - 1.0) > 1.0e-6:
        raise ValueError(f"{label} axes must be unit vectors")
    if abs(_dot(x_dir, y_dir)) > 1.0e-6:
        raise ValueError(f"{label} axes must be orthogonal")


def assert_closed_box(panels: Sequence[PanelFrame]) -> None:
    """Require one closed rectangular box.

    Each record is ``(name, origin, x_dir, y_dir, size_x, size_y)``. The six
    faces must meet at exactly eight corners, and each corner must belong to
    three faces.
    """
    if len(panels) != 6:
        raise ValueError(f"a closed box needs 6 panels, got {len(panels)}")
    counted: list[Point] = []
    for name, origin, x_dir, y_dir, size_x, size_y in panels:
        assert_orthonormal(x_dir, y_dir, name)
        if size_x <= 0.0 or size_y <= 0.0:
            raise ValueError(f"{name} sizes must be positive")
        for along_x in (0.0, 1.0):
            for along_y in (0.0, 1.0):
                counted.append(
                    tuple(
                        origin[index] + along_x * size_x * x_dir[index] + along_y * size_y * y_dir[index]
                        for index in range(3)
                    )
                )
    unique = _unique_points(counted)
    if len(unique) != 8:
        raise ValueError(f"panels do not form a closed box: {len(unique)} corners")
    for corner in unique:
        used = sum(1 for point in counted if _close_point(point, corner))
        if used != 3:
            raise ValueError(f"box corner {corner} belongs to {used} panels")


def _unique_points(points: Sequence[Point]) -> list[Point]:
    unique: list[Point] = []
    for point in points:
        if not any(_close_point(point, kept) for kept in unique):
            unique.append(point)
    return unique


def _close_point(a: Point, b: Point) -> bool:
    return all(abs(a[index] - b[index]) <= 1.0e-6 for index in range(3))


def _cross(a: Point, b: Point) -> Point:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(vector: Point) -> float:
    return _dot(vector, vector) ** 0.5


def _unit(vector: Point) -> Point:
    length = _norm(vector)
    if length <= 0.0:
        raise ValueError("panel axes are parallel")
    return tuple(component / length for component in vector)


def outward_normal(x_dir: Point, y_dir: Point) -> Point:
    return _unit(_cross(x_dir, y_dir))


def axis_index(direction: Point) -> int:
    """Index of the global axis a panel direction lies on."""
    index = max(range(3), key=lambda item: abs(direction[item]))
    if abs(abs(direction[index]) - 1.0) > 1.0e-6:
        raise ValueError(f"{direction} is not aligned with a global axis")
    return index


def contact_marker(x_dir: Point, y_dir: Point) -> int:
    """Global face bit of the brick face that meets the panel.

    The brick stays aligned with XYZ. Bits are the Thermal Desktop faces
    used by the hand model: −X 1, +X 2, −Y 4, +Y 8, −Z 16, +Z 32.
    """
    normal = outward_normal(x_dir, y_dir)
    index = axis_index(normal)
    bit = 1 << (2 * index)
    if normal[index] > 0.0:
        bit *= 2
    return bit


def global_size(x_dir: Point, y_dir: Point, along_u: float, along_v: float, thickness: float) -> Point:
    """Axis-aligned brick size from panel-local footprint and thickness.

    Thickness is measured along the outward normal. The returned lengths are
    the global X, Y, and Z edges of that brick.
    """
    normal = outward_normal(x_dir, y_dir)
    size = [0.0, 0.0, 0.0]
    for length, direction in ((along_u, x_dir), (along_v, y_dir), (thickness, normal)):
        if length <= 0.0:
            raise ValueError("component sizes must be positive")
        index = axis_index(direction)
        if size[index] != 0.0:
            raise ValueError("component axes are not independent")
        size[index] = float(length)
    return tuple(size)


def panel_point(origin: Point, x_dir: Point, y_dir: Point, u: float, v: float) -> Point:
    return tuple(
        origin[index] + u * x_dir[index] + v * y_dir[index] for index in range(3)
    )


def los_reference(
    panel_origin: Point,
    x_dir: Point,
    y_dir: Point,
    brick_origin: Point,
    size: Point,
    shell_thickness: float,
) -> Point:
    """LOS node on the inward normal through the brick center.

    The distance from the panel plane is half the brick thickness plus half
    the shell thickness. On the baseline that is 45 mm, which puts LCT at
    z = 0.05 and STT at z = 0.95.
    """
    normal = outward_normal(x_dir, y_dir)
    inward = tuple(-component for component in normal)
    center = tuple(brick_origin[index] + size[index] / 2.0 for index in range(3))
    distance = _dot(
        tuple(center[index] - panel_origin[index] for index in range(3)),
        normal,
    )
    on_plane = tuple(center[index] - distance * normal[index] for index in range(3))
    offset = size[axis_index(normal)] / 2.0 + shell_thickness / 2.0
    return tuple(on_plane[index] + offset * inward[index] for index in range(3))


# Hand RBE corners as (u, v) offsets from mount_uv. The same offsets follow
# the component onto another face. On MZ and PZ they land on the hand nodes.
LCT_ATTACH_DUV: tuple[tuple[float, float], ...] = (
    (0.085, -0.010),
    (-0.005, -0.010),
    (0.085, -0.100),
    (-0.005, -0.100),
)
STT_ATTACH_DUV: tuple[tuple[float, float], ...] = (
    (0.0, 0.015),
    (0.040, 0.015),
    (0.040, 0.045),
    (0.0, 0.045),
)
# 20 mm triangle just off the STT mount corner. First point is the anchor,
# second is 20 mm along +u, third is 20 mm along +v.
STT_SUPPORT_DUV: tuple[tuple[float, float], ...] = (
    (-0.030, -0.015),
    (-0.010, -0.015),
    (-0.030, 0.005),
)


def attachment_duv(name: str) -> tuple[tuple[float, float], ...]:
    patterns = {"LCT": LCT_ATTACH_DUV, "STT": STT_ATTACH_DUV}
    try:
        return patterns[name]
    except KeyError as exc:
        raise ValueError(f"{name} has no attachment pattern") from exc


def attachment_points(
    origin: Point,
    x_dir: Point,
    y_dir: Point,
    mount_uv: tuple[float, float],
    name: str,
) -> tuple[Point, ...]:
    return tuple(
        panel_point(origin, x_dir, y_dir, mount_uv[0] + du, mount_uv[1] + dv)
        for du, dv in attachment_duv(name)
    )


def support_dofs(x_dir: Point, y_dir: Point) -> tuple[tuple[int, ...], ...]:
    """3-2-1 constraints for a panel, as Nastran DOF numbers.

    The anchor fixes all translations. The point offset along the panel x
    axis leaves that axis free. The third point fixes only the panel normal.
    """
    normal = outward_normal(x_dir, y_dir)
    along_u = axis_index(x_dir) + 1
    along_normal = axis_index(normal) + 1
    two = tuple(dof for dof in (1, 2, 3) if dof != along_u)
    return ((1, 2, 3), two, (along_normal,))


def support_points(
    origin: Point,
    x_dir: Point,
    y_dir: Point,
    mount_uv: tuple[float, float],
) -> tuple[tuple[Point, tuple[int, ...]], ...]:
    dofs = support_dofs(x_dir, y_dir)
    return tuple(
        (
            panel_point(origin, x_dir, y_dir, mount_uv[0] + du, mount_uv[1] + dv),
            dof,
        )
        for (du, dv), dof in zip(STT_SUPPORT_DUV, dofs, strict=True)
    )

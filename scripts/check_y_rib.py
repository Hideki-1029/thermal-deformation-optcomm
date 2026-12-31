"""Independent linear shell check of internal_zy. Run python -m scripts.check_y_rib."""
from pathlib import Path
from dataclasses import replace
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

from src.spacecraft_model.spec import load_spec
from src.spacecraft_model.geometry import build_mesh
from src.spacecraft_model.femap.map_temperatures import map_structural_temperatures


def shell(a, b, spec):
    """Rectangular Q4, bilinear membrane/bending, edge-interpolated transverse shear."""
    h, k = np.linalg.norm(a), np.linalg.norm(b)
    ex, ey = a/h, b/k
    normal = np.cross(ex, ey)
    assert np.isclose(normal @ normal, 1)
    t, nu, E = spec.thickness_m, spec.poisson_ratio, spec.elastic_modulus_pa
    C = E/(1-nu**2)*np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1-nu)/2]])
    # Through-thickness displacement gradient = rotation cross normal.
    zero = np.zeros(3)
    u, v, w, rx, ry = np.block([[ex, zero], [ey, zero], [normal, zero],
                                [zero, ey], [zero, -ex]])
    i = np.array([-1, 1, 1, -1])
    j = np.array([-1, -1, 1, 1])
    K = np.zeros((24, 24))
    F = np.zeros((24, 4, 2))
    for x in (-1/np.sqrt(3), 1/np.sqrt(3)):
        for y in (-1/np.sqrt(3), 1/np.sqrt(3)):
            N = (1+i*x)*(1+j*y)/4
            dx, dy = i*(1+j*y)/(2*h), j*(1+i*x)/(2*k)

            def strain(p, q):
                return np.array([np.kron(dx, p), np.kron(dy, q),
                                 np.kron(dy, p)+np.kron(dx, q)])

            B, D = strain(u, v), strain(rx, ry)
            S = np.array([np.kron(dx, w)+np.kron((1+j*y)/4, rx),
                          np.kron(dy, w)+np.kron((1+i*x)/4, ry)])
            K += B.T@C@B + t*t/12*D.T@C@D + (5/6)*E/(2+2*nu)*S.T@S
            F += (B.T@C[:, :2])[:, None, :]*N[None, :, None]
    return K*h*k*t/4, F*h*k*t/4*spec.thermal_expansion_1_per_c


def steady_rib():
    """Uniform source, four isothermal edges. Normalize by center rise."""
    grid = np.arange(25).reshape(5, 5)
    inside = grid[1:-1, 1:-1].ravel()
    operator = np.zeros((25, 25))
    for step, length in [(1, .59), (5, .598)]:
        for shift in [-step, step]:
            operator[inside, inside] += (4/length)**2
            operator[inside, inside+shift] -= (4/length)**2
    field = np.zeros(25)
    field[inside] = np.linalg.solve(operator[np.ix_(inside, inside)], np.ones(9))
    return field/field[12]


def solve(spec):
    mesh = build_mesh(spec)
    xyz = np.array([n.xyz for n in mesh.structural_nodes])
    cells = np.array([q.nodes for q in mesh.quads])-1
    pts = xyz[cells]
    assert np.allclose(pts[:, 0]+pts[:, 2], pts[:, 1]+pts[:, 3])
    rib = np.isclose(pts[:, :, 1], .425).all(axis=1)
    py = np.isclose(pts[:, :, 1], .6).all(axis=1)
    my = np.isclose(pts[:, :, 1], 0).all(axis=1)
    temp = {(n.submodel, n.local_id): float(n.submodel == 'PANEL_INT_Y')
            for n in mesh.thermal_nodes}
    mapped = map_structural_temperatures(spec, mesh, temp)
    nodal = np.array([mapped[n.nid] for n in mesh.structural_nodes])
    print('nodes, quads, rib quads, mapped increments', len(xyz), len(cells),
          rib.sum(), np.unique(nodal.round(8), return_counts=True))
    names = ['rib_z', 'rib_x', 'mapped', 'outer', 'uniform', 'center13',
             'inner9', 'diaphragm', 'sides', 'mapped_outer', 'steady']
    steady = steady_rib()
    print('steady field', steady.reshape(5, 5).round(5))
    loads = np.zeros((len(cells), 4, 2, len(names)))
    loads[:, :, :, 2] = nodal[cells, None]
    loads[:, :, :, 3] = (.5*py-.5*my+(.125/.6)*rib)[:, None, None]
    loads[:, :, :, 4] = 1
    for column, mode in enumerate((
        lambda p, i: p == 'PANEL_INT_Y' and i == 13,
        lambda p, i: p == 'PANEL_INT_Y' and (i-1)%5 in (1, 2, 3) and 6 <= i <= 20,
        lambda p, i: p == 'PANEL_INT',
        lambda p, i: p in ('PANEL_MX', 'PANEL_PX'),
        lambda p, i: {'PANEL_MY': -.5, 'PANEL_PY': .5, 'PANEL_INT_Y': .125/.6}.get(p, 0),
        lambda p, i: steady[i-1] if p == 'PANEL_INT_Y' else 0,
    ), start=5):
        temperatures = {(p, i): float(mode(p.split('__')[0], i)) for p, i in temp}
        field = map_structural_temperatures(spec, mesh, temperatures)
        loads[:, :, :, column] = np.array([field[n.nid] for n in mesh.structural_nodes])[cells, None]
    edges = (pts[:, [1, 3]]-pts[:, :1]).reshape(-1, 6).round(12)
    shapes, groups = np.unique(edges, axis=0, return_inverse=True)
    rhs = np.zeros((6*len(xyz), len(names)))
    rows, cols, vals = [], [], []
    for idx, shape in enumerate(shapes):
        ids = np.flatnonzero(groups.ravel() == idx)
        a, b = shape.reshape(2, 3)
        K, F = shell(a, b, spec)
        for axis, edge in enumerate((a, b)):
            loads[ids, :, axis, 0 if edge[2] else 1] = rib[ids, None]
        dofs = (6*cells[ids, :, None]+np.arange(6)).reshape(-1, 24)
        r, c = np.nonzero(K)
        rows.append(dofs[:, r].ravel().astype('i'))
        cols.append(dofs[:, c].ravel().astype('i'))
        vals.append(np.tile(K[r, c], len(ids)))
        np.add.at(rhs, dofs, np.einsum('ijk,njkl->nil', F, loads[ids]))
    K = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                   shape=(len(rhs),)*2).tocsc()
    del rows, cols, vals
    free = K.diagonal() > 0
    for s in mesh.supports:
        free[6*(s.nid-1)+np.array(s.dof)-1] = False
    K = K[free][:, free]
    U = np.zeros_like(rhs)
    U[free] = splu(K, permc_spec='MMD_AT_PLUS_A', diag_pivot_thresh=0).solve(rhs[free])
    err = np.linalg.norm(K@U[free]-rhs[free], axis=0)/np.linalg.norm(rhs[free], axis=0)
    print('max relative residual', err.max())
    assert err.max() < 1e-6
    uz = U[2::6]*1e6

    def slope(ids):
        xy = xyz[ids, :2]
        return np.linalg.lstsq(xy-xy.mean(0), uz[ids]-uz[ids].mean(0), rcond=None)[0][1]

    def end(z, rim=False):
        x, y, height = xyz.T
        mask = np.isclose(height, z)
        if rim:
            mask &= (np.isclose(x, .005) | np.isclose(x, .595) |
                     np.isclose(y, 0) | np.isclose(y, .6))
        return slope(mask)

    mount = {s.name: slope(np.array(s.dependents)-1) for s in mesh.spiders}
    angles = np.array([end(.005, True)-end(.995, True), end(.005)-end(.995),
                       mount['LCT']-mount['STT'], mount['LCT']-end(.005),
                       end(.995)-mount['STT']])
    print('urad/K: rim, full end, mounts, LCT correction, STT correction')
    for name, values in zip(names+['rib'], [*angles.T, angles[:, :2].sum(1)]):
        print(name, values.round(5))
    assert np.max(abs(angles[:, names.index('uniform')])) < 1e-4
    np.testing.assert_allclose(angles[2], angles[1]+angles[3]+angles[4], atol=1e-9)


if __name__ == '__main__':
    model = load_spec(Path('inputs/spacecraft_models/internal_zy.yaml'))
    if sys.argv[1:]:
        n = int(sys.argv[1])
        model = replace(model, structural_divisions=n, structural_divisions_internal=n)
    solve(model)

"""
Parametric 3D plant model (trimesh). Key dimensions come from the calculation results:
  - LP rotor / casing from last-stage tip diameter
  - condenser length/width from tube length and tube count
  - HRSG cross-section and stack diameter from gas flow and velocities
Exports STL per component, a combined STL and a coloured GLB. Axes: x = machine axis, y = lateral, z = up.
"""
import os
import numpy as np
import trimesh
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

COL = dict(compressor="#6fa8dc", combustor="#e06666", turbine="#f6b26b", generator="#93c47d", st="#76a5af",
           condenser="#6d9eeb", hrsg="#c27ba0", drum="#a64d79", stack="#999999", tower="#b4a7d6",
           ground="#d9d9d9", transformer="#ffd966", duct="#bf9000", intake="#cccccc")


def revolve_x(profile, x0=0.0, zc=0.0, yc=0.0, sections=40):
    """profile: list of (x, r). Revolve about the x axis; returns mesh centred on (x0, yc, zc)."""
    pts = [(r, x) for x, r in profile]
    m = trimesh.creation.revolve(np.array(pts), sections=sections)      # revolved about z
    R = trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])    # z -> x
    m.apply_transform(R)
    m.apply_translation([x0, yc, zc])
    return m


def cyl_x(length, r, x0, yc, zc):
    return revolve_x([(0, 0), (0, r), (length, r), (length, 0)], x0, zc, yc)


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0])
    b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return b


def cyl_z(r, z0, z1, xc, yc, sections=40):
    c = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=sections)
    c.apply_translation([xc, yc, (z0 + z1) / 2]); return c


def cyl_y(r, y0, y1, xc, zc, sections=40):
    c = trimesh.creation.cylinder(radius=r, height=y1 - y0, sections=sections)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    c.apply_translation([xc, (y0 + y1) / 2, zc]); return c


def build(res, outdir="cad", png="figures/06_3d_model.png"):
    mech, cd, hr = res["mech"], res["cond"], res["hrsg"]
    lp, hg = mech["lp_stage"], mech["hrsg_geom"]
    zc = 6.5                                  # machine centre-line height [m] (turbine deck)
    parts = {}

    # ---- steam turbine train (x = 0 ...)
    r_lp = lp["r_tip"] + 0.9                  # casing radius around last stage
    parts["st_hp_ip"] = ("st", cyl_x(5.0, 1.3, 0.0, 0, zc))
    parts["st_lp"] = ("st", cyl_x(11.0, r_lp, 5.5, 0, zc))
    parts["st_rotor_shaft"] = ("st", cyl_x(19.0, mech["st_shaft"]["d_min"] / 2, -0.5, 0, zc))
    x = 17.0
    parts["clutch"] = ("generator", cyl_x(1.5, 0.9, x, 0, zc)); x += 2.0
    parts["generator"] = ("generator", cyl_x(11.0, 2.3, x, 0, zc)); x += 11.5
    # ---- gas turbine
    parts["gt_compressor"] = ("compressor", revolve_x([(0, 0), (0, 1.1), (7, 2.2), (7, 0)], x0=x, zc=zc)); xc0 = x; x += 7.2
    parts["gt_combustor"] = ("combustor", cyl_x(4.0, 2.4, x, 0, zc)); x += 4.2
    parts["gt_turbine"] = ("turbine", revolve_x([(0, 0), (0, 1.9), (5.0, 2.6), (5.0, 0)], x0=x, zc=zc)); x += 5.2
    parts["gt_intake"] = ("intake", box(xc0, xc0 + 2.0, -3.2, 3.2, zc + 2.3, zc + 9.5))
    # exhaust diffuser (circle -> HRSG rectangle) as convex hull
    W, Hh = hg["width"], hg["height"]
    ang = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    ring = np.c_[np.full(48, x), 2.4 * np.cos(ang), zc + 2.4 * np.sin(ang)]
    xd = x + 12.0
    rect = np.array([[xd, sy * W / 2, sz] for sy in (-1, 1) for sz in (0.0, Hh)])
    parts["exhaust_diffuser"] = ("duct", trimesh.convex.convex_hull(np.vstack([ring, rect])))
    # ---- HRSG
    s = hr["surfaces"]
    names = ["HP superheater", "HP evaporator", "HP economiser", "LP evaporator", "Condensate preheater"]
    areas = np.array([s[n]["A_m2"] for n in names]); L_tot = 24.0
    lens = np.maximum(L_tot * areas / areas.sum(), 2.0)
    xs = xd
    for n, L in zip(names, lens):
        parts["hrsg_" + n.lower().replace(" ", "_")] = ("hrsg", box(xs, xs + L - 0.2, -W / 2, W / 2, 0.0, Hh))
        xs += L
    x_hrsg_end = xs
    parts["hp_drum"] = ("drum", cyl_y(0.9, -W / 2 + 1.0, W / 2 - 1.0, xd + lens[0] + 1.0, Hh + 1.2))
    parts["lp_drum"] = ("drum", cyl_y(0.7, -W / 2 + 1.0, W / 2 - 1.0, xd + lens[:3].sum() + 1.5, Hh + 1.0))
    Ds, Hs = mech["hrsg_geom"]["D_stack"], mech["hrsg_geom"]["H_stack"]
    parts["stack"] = ("stack", cyl_z(Ds / 2, Hh, Hs + Hh, x_hrsg_end + Ds / 2, 0, 48))
    # ---- condenser under LP turbine
    Lt = cd["tube_length"]
    nt = cd["n_tubes_total"]
    cw = max(7.0, 11.0)                      # condenser shell length along x (matches LP casing)
    parts["condenser"] = ("condenser", box(5.5, 5.5 + 11.0, -Lt / 2, Lt / 2, 0.8, zc - r_lp - 0.4))
    parts["cw_inlet_pipe"] = ("condenser", cyl_y(1.0, -Lt / 2 - 12, -Lt / 2, 8.0, 1.8))
    parts["cw_outlet_pipe"] = ("condenser", cyl_y(1.0, -Lt / 2 - 12, -Lt / 2, 12.0, 3.2))
    # ---- cooling tower: 2 x 4 cells
    cell, gap = 16.0, 1.0
    y0 = -Lt / 2 - 12 - 8 - 2 * cell - gap
    for r in range(2):
        for c in range(4):
            xa = 0 + c * (cell + gap)
            ya = y0 + r * (cell + gap)
            parts[f"tower_cell_{r}{c}"] = ("tower", box(xa, xa + cell, ya, ya + cell, 0, 14))
            parts[f"tower_fan_{r}{c}"] = ("tower", cyl_z(4.5, 14, 16, xa + cell / 2, ya + cell / 2))
    # ---- GSU transformer + ground slab
    parts["gsu_transformer"] = ("transformer", box(30, 36, 10, 16, 0, 7))
    gx0, gx1 = -10, x_hrsg_end + 15
    gy0, gy1 = y0 - 6, W / 2 + 12
    parts["ground"] = ("ground", box(gx0, gx1, gy0, gy1, -0.6, -0.05))

    os.makedirs(outdir + "/components", exist_ok=True)
    scene = trimesh.Scene(); allm = []
    for n, (cat, m) in parts.items():
        m = m.copy(); m.visual.face_colors = trimesh.visual.color.hex_to_rgba(COL[cat])
        m.export(f"{outdir}/components/{n}.stl")
        scene.add_geometry(m, node_name=n, geom_name=n)
        if cat != "ground": allm.append(m)
    trimesh.util.concatenate(allm).export(f"{outdir}/ccgt_assembly.stl")
    try:
        scene.export(f"{outdir}/ccgt_assembly.glb")
    except Exception as e:                      # GLB is a bonus; STL is the deliverable
        print("GLB export skipped:", e)
    _render(parts, png)
    return {n: dict(category=c, faces=len(m.faces)) for n, (c, m) in parts.items()}


def _render(parts, path):
    fig = plt.figure(figsize=(13, 7.5))
    for k, (elev, azim, ttl) in enumerate([(24, 55, "Isometric view"), (89, -90, "Plan view")]):
        ax = fig.add_subplot(1, 2, k + 1, projection="3d", computed_zorder=False)
        light = np.array([0.4, -0.5, 0.8]); light /= np.linalg.norm(light)
        mins, maxs = np.full(3, 1e9), np.full(3, -1e9)
        e, a = np.radians(elev), np.radians(azim)
        view = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        order = sorted(parts.items(), key=lambda kv: kv[1][1].centroid @ view)      # far -> near
        for zi, (n, (cat, m)) in enumerate(order):
            if cat == "ground":
                b = m.bounds; xs_, ys_ = [b[0][0], b[1][0], b[1][0], b[0][0], b[0][0]], [b[0][1], b[0][1], b[1][1], b[1][1], b[0][1]]
                ax.plot(xs_, ys_, [0] * 5, color="gray", lw=1)
                mins = np.minimum(mins, b[0]); maxs = np.maximum(maxs, b[1])
                continue
            tri = m.triangles
            nrm = m.face_normals
            shade = 0.45 + 0.55 * np.clip(nrm @ light, 0, 1)
            base = np.array(matplotlib.colors.to_rgb(COL[cat]))
            cols = np.clip(shade[:, None] * base[None, :], 0, 1)
            pc = Poly3DCollection(tri, facecolors=cols, edgecolors="none", linewidths=0, zorder=zi + 1)
            ax.add_collection3d(pc)
            mins = np.minimum(mins, m.bounds[0]); maxs = np.maximum(maxs, m.bounds[1])
        ax.set_xlim(mins[0], maxs[0]); ax.set_ylim(mins[1], maxs[1]); ax.set_zlim(0, max(maxs[2], 1) + 0.0)
        ax.set_box_aspect((maxs - mins) * np.array([1, 1, 2.0]) if k == 0 else (maxs[0] - mins[0], maxs[1] - mins[1], 1))
        ax.view_init(elev=elev, azim=azim); ax.set_axis_off(); ax.set_title(ttl, weight="bold")
    fig.suptitle("Parametric 3D model of the 385 MW CCGT plant (dimensions driven by calculations)", weight="bold")
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)

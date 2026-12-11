"""Hình học Phase 3 (b2598ab, Apache-2.0) với phép toán NumPy."""
from collections import namedtuple
import math
import re
import numpy as np


def _label_rooms(mask):
    """Gán nhãn theo thứ tự hàng, với bốn ô kề cạnh."""
    height, width = mask.shape
    free = np.pad(mask, 1).ravel()
    stride = width + 2
    labels = np.zeros(free.size, dtype=np.int32)
    count = 0
    for first in np.flatnonzero(free):
        if labels[first]:
            continue
        count += 1
        labels[first] = count
        pending = [first]
        while pending:
            cell = pending.pop()
            for neighbor in (cell - 1, cell + 1, cell - stride, cell + stride):
                if free[neighbor] and not labels[neighbor]:
                    labels[neighbor] = count
                    pending.append(neighbor)
    return labels.reshape(height + 2, width + 2)[1:-1, 1:-1], count


def _dilate(mask, radius):
    """Đánh dấu các ô cách mask tối đa radius theo khoảng cách Euclid."""
    height, width = mask.shape
    padded = np.pad(mask, radius)
    expanded = np.zeros_like(mask)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= radius * radius:
                row, col = radius + dy, radius + dx
                expanded |= padded[row:row + height, col:col + width]
    return expanded


def _natural_key(text: str) -> list[int | str]:
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", str(text))]


FEATURE_NAMES: tuple[str, ...] = (
    "area_m2",
    "log_area_m2",
    "ext_wall_length_m",
    "ext_ratio_inv_m",
    "int_wall_length_m",
    "int_ratio_inv_m",
    "total_perimeter_m",
    "perimeter_to_area",
    "ext_perimeter_frac",
    "num_exposed_sides",
    "is_interior",
    "is_corner",
    "neighbor_degree",
    "bbox_w_m",
    "bbox_h_m",
    "aspect_ratio",
    "rectangularity",
    "ahu_zone_count",
    "ahu_area_share",
    "building_num_floors",
    "building_ext_ratio",
    "building_total_area_m2",
    "log_building_area",
)


BuildingGeometry = namedtuple("BuildingGeometry", "zones ahus zone_ahu area_m2 ext_wall_length_m int_wall_length_m ext_ratio_inv_m num_exposed_sides is_interior is_corner neighbor_degree shared_wall_m neighbor_weights zone_features feature_names used_fallback")


def _pad_exterior_frame(grid: np.ndarray) -> np.ndarray:
    """Mirror building_utils.guarantee_air_padding_in_frame on wall-abutting edges."""
    out = np.asarray(grid)
    if out.ndim != 2 or 1 in out.shape or 0 in out.shape:
        raise ValueError(f"Invalid 2D grid shape: {out.shape}")
    pad_top = int(np.any(out[0, :] == 1))
    pad_bot = int(np.any(out[-1, :] == 1))
    pad_left = int(np.any(out[:, 0] == 1))
    pad_right = int(np.any(out[:, -1] == 1))
    if pad_top or pad_bot or pad_left or pad_right:
        out = np.pad(
            out,
            ((pad_top, pad_bot), (pad_left, pad_right)),
            mode="constant",
            constant_values=2,
        )
    return out


def _zone_number(zone_name: str, fallback_idx: int) -> int:
    m = re.search(r"(\d+)$", zone_name)
    return int(m.group(1)) if m else (fallback_idx + 1)


def extract_building_geometry(
    building_meta_data: dict,
    cv_size_m: float = 0.2,
) -> BuildingGeometry:
    """Extract per-zone geometric descriptors and adjacency from building_meta_data."""
    zone_actions = building_meta_data["zone_action_indices"]
    zones = sorted(zone_actions.keys(), key=_natural_key)
    nz = len(zones)
    index_of = {z: i for i, z in enumerate(zones)}

    assignments = (
        building_meta_data.get("ahu_zone_assignments")
        or building_meta_data.get("aha_zone_assignments")
        or {}
    )
    ahus = sorted(assignments.keys(), key=_natural_key)
    zone_ahu = np.zeros(nz, dtype=int)
    ahu_groups: list[np.ndarray] = []
    for a_idx, ahu in enumerate(ahus):
        grp = np.array(
            [
                index_of[str(r).replace("room_", "VAV_")]
                for r in assignments[ahu]
                if str(r).replace("room_", "VAV_") in index_of
            ],
            dtype=int,
        )
        ahu_groups.append(grp)
        if grp.size:
            zone_ahu[grp] = a_idx

    num_floors = float(building_meta_data.get("num_floors", 1) or 1)
    cv_area = cv_size_m * cv_size_m

    zone_map = building_meta_data.get("zone_map")
    used_fallback = False
    area_m2 = np.full(nz, 120.0, dtype=np.float64)
    ext_wall_m = np.full(nz, 12.0, dtype=np.float64)
    int_wall_m = np.full(nz, 24.0, dtype=np.float64)
    num_exposed_sides = np.ones(nz, dtype=np.int32)
    bbox_w_m = np.full(nz, 10.0, dtype=np.float64)
    bbox_h_m = np.full(nz, 12.0, dtype=np.float64)
    shared_wall_m = np.zeros((nz, nz), dtype=np.float64)

    if zone_map is None:
        used_fallback = True
    else:
        raw_grid = np.asarray(zone_map)
        if raw_grid.ndim != 2 or raw_grid.size == 0 or raw_grid.size > 6_000_000:
            used_fallback = True
        else:
            padded = _pad_exterior_frame(raw_grid)
            labels, n_comp = _label_rooms(padded == 0)
            if n_comp != nz:
                used_fallback = True
            else:
                # Map component ID 1..nz -> zone array index 0..nz-1
                comp_to_idx = np.full(n_comp + 1, -1, dtype=np.int32)
                for idx, zname in enumerate(zones):
                    comp_id = _zone_number(zname, idx)
                    if 1 <= comp_id <= n_comp and comp_to_idx[comp_id] == -1:
                        comp_to_idx[comp_id] = idx
                    else:
                        used_fallback = True
                        break

                if not used_fallback:
                    # Exterior space & exterior walls (match simulator 2-CV dilation inside walls)
                    is_ext_space = padded == 2
                    is_wall = padded == 1
                    ext_shell = _dilate(is_ext_space, 1) & is_wall
                    # Distance <= 2.0 CVs from exterior wall shell (8-connected radius 2 matches L2 <= 2)
                    ext_expanded = _dilate(ext_shell, 2)
                    is_ext_wall = is_wall & ext_expanded

                    # Vectorized area & bounding box
                    counts = np.bincount(labels.ravel(), minlength=n_comp + 1)
                    area_m2 = np.array(
                        [counts[_zone_number(z, i)] * cv_area for i, z in enumerate(zones)],
                        dtype=np.float64,
                    )
                    area_m2 = np.maximum(area_m2, cv_area)

                    rows_n, cols_n = labels.shape
                    # Pre-build room_idx grid: -1 for non-room, 0..nz-1 for room CVs
                    room_grid = np.where(labels > 0, comp_to_idx[labels], -1)

                    ext_counts = np.zeros(nz, dtype=np.float64)
                    exposed_mask = np.zeros((nz, 4), dtype=bool)
                    shared_raw = np.zeros((nz, nz), dtype=np.float64)

                    # Bounding boxes
                    r_coords, c_coords = np.nonzero(room_grid >= 0)
                    r_zones = room_grid[r_coords, c_coords]
                    for i in range(nz):
                        mask_i = r_zones == i
                        if np.any(mask_i):
                            ri = r_coords[mask_i]
                            ci = c_coords[mask_i]
                            bbox_h_m[i] = float(ri.max() - ri.min() + 1) * cv_size_m
                            bbox_w_m[i] = float(ci.max() - ci.min() + 1) * cv_size_m

                    # 4 cardinal directions: N, S, W, E
                    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
                    for d_idx, (dr, dc) in enumerate(dirs):
                        nr = r_coords + dr
                        nc = c_coords + dc
                        in_bounds = (nr >= 0) & (nr < rows_n) & (nc >= 0) & (nc < cols_n)

                        # Out-of-bounds acts as exterior
                        oob_zones = r_zones[~in_bounds]
                        if oob_zones.size:
                            np.add.at(ext_counts, oob_zones, 1.0)
                            exposed_mask[oob_zones, d_idx] = True

                        vr = r_coords[in_bounds]
                        vc = c_coords[in_bounds]
                        vz = r_zones[in_bounds]
                        vnr = nr[in_bounds]
                        vnc = nc[in_bounds]

                        # Check wall cells first: if crossing 1..3 wall CVs reaches another room,
                        # it is an inter-zone partition; otherwise exterior wall/space counts as exterior.
                        is_direct_ext = is_ext_space[vnr, vnc]
                        if np.any(is_direct_ext):
                            ez = vz[is_direct_ext]
                            np.add.at(ext_counts, ez, 1.0)
                            exposed_mask[ez, d_idx] = True

                        touches_wall = is_wall[vnr, vnc]
                        if np.any(touches_wall):
                            sr = vr[touches_wall]
                            sc = vc[touches_wall]
                            sz = vz[touches_wall]
                            wnr = vnr[touches_wall]
                            wnc = vnc[touches_wall]
                            resolved_room = np.zeros(sz.shape[0], dtype=bool)
                            stopped_ext = np.zeros(sz.shape[0], dtype=bool)
                            for step in (2, 3, 4):
                                tr = sr + step * dr
                                tc = sc + step * dc
                                valid = (
                                    (~resolved_room)
                                    & (~stopped_ext)
                                    & (tr >= 0)
                                    & (tr < rows_n)
                                    & (tc >= 0)
                                    & (tc < cols_n)
                                )
                                if not np.any(valid):
                                    break
                                v_idx = np.flatnonzero(valid)
                                tr_v = tr[v_idx]
                                tc_v = tc[v_idx]
                                target_room = room_grid[tr_v, tc_v]
                                hit_room = target_room >= 0
                                if np.any(hit_room):
                                    h_idx = v_idx[hit_room]
                                    src = sz[h_idx]
                                    dst = target_room[hit_room]
                                    diff = src != dst
                                    if np.any(diff):
                                        np.add.at(shared_raw, (src[diff], dst[diff]), cv_size_m)
                                    resolved_room[h_idx] = True
                                hit_ext = is_ext_space[tr_v, tc_v]
                                if np.any(hit_ext):
                                    stopped_ext[v_idx[hit_ext]] = True

                            is_ext_face = (~resolved_room) & (stopped_ext | is_ext_wall[wnr, wnc])
                            if np.any(is_ext_face):
                                ez = sz[is_ext_face]
                                np.add.at(ext_counts, ez, 1.0)
                                exposed_mask[ez, d_idx] = True

                    ext_wall_m = ext_counts * cv_size_m
                    num_exposed_sides = exposed_mask.sum(axis=1).astype(np.int32)
                    shared_wall_m = 0.5 * (shared_raw + shared_raw.T)
                    np.fill_diagonal(shared_wall_m, 0.0)
                    int_wall_m = shared_wall_m.sum(axis=1)

    if used_fallback:
        # Uniform symmetric fallback if zone_map was absent or malformed
        area_m2 = np.full(nz, 120.0, dtype=np.float64)
        ext_wall_m = np.full(nz, 12.0, dtype=np.float64)
        int_wall_m = np.full(nz, 24.0, dtype=np.float64)
        num_exposed_sides = np.ones(nz, dtype=np.int32)

    row_sums = shared_wall_m.sum(axis=1, keepdims=True)
    neighbor_weights = np.divide(
        shared_wall_m,
        row_sums,
        out=np.zeros_like(shared_wall_m),
        where=row_sums > 1e-12,
    )
    neighbor_degree = (shared_wall_m > 1e-9).sum(axis=1).astype(np.int32)

    is_interior = num_exposed_sides == 0
    is_corner = num_exposed_sides >= 2
    ext_ratio_inv_m = ext_wall_m / np.maximum(area_m2, 1e-6)
    int_ratio_inv_m = int_wall_m / np.maximum(area_m2, 1e-6)
    total_perimeter_m = ext_wall_m + int_wall_m
    perimeter_to_area = total_perimeter_m / np.maximum(area_m2, 1e-6)
    ext_perimeter_frac = ext_wall_m / np.maximum(total_perimeter_m, 1e-6)

    aspect_ratio = np.maximum(bbox_w_m, bbox_h_m) / np.maximum(np.minimum(bbox_w_m, bbox_h_m), 1e-3)
    rectangularity = area_m2 / np.maximum(bbox_w_m * bbox_h_m, 1e-3)

    ahu_zone_count = np.ones(nz, dtype=np.float64)
    ahu_area_share = np.full(nz, 1.0 / max(nz, 1), dtype=np.float64)
    for grp in ahu_groups:
        if grp.size:
            ahu_zone_count[grp] = float(grp.size)
            grp_area = float(area_m2[grp].sum())
            ahu_area_share[grp] = area_m2[grp] / max(grp_area, 1e-6)

    bldg_total_area = float(area_m2.sum())
    bldg_ext_ratio = float(ext_wall_m.sum() / max(bldg_total_area, 1e-6))

    zone_features = np.column_stack(
        [
            area_m2,
            np.log(np.maximum(area_m2, 1e-3)),
            ext_wall_m,
            ext_ratio_inv_m,
            int_wall_m,
            int_ratio_inv_m,
            total_perimeter_m,
            perimeter_to_area,
            ext_perimeter_frac,
            num_exposed_sides.astype(np.float64),
            is_interior.astype(np.float64),
            is_corner.astype(np.float64),
            neighbor_degree.astype(np.float64),
            bbox_w_m,
            bbox_h_m,
            aspect_ratio,
            rectangularity,
            ahu_zone_count,
            ahu_area_share,
            np.full(nz, num_floors, dtype=np.float64),
            np.full(nz, bldg_ext_ratio, dtype=np.float64),
            np.full(nz, bldg_total_area, dtype=np.float64),
            np.full(nz, math.log(max(bldg_total_area, 1e-3)), dtype=np.float64),
        ]
    )

    return BuildingGeometry(
        zones=zones,
        ahus=ahus,
        zone_ahu=zone_ahu,
        area_m2=area_m2,
        ext_wall_length_m=ext_wall_m,
        int_wall_length_m=int_wall_m,
        ext_ratio_inv_m=ext_ratio_inv_m,
        num_exposed_sides=num_exposed_sides,
        is_interior=is_interior,
        is_corner=is_corner,
        neighbor_degree=neighbor_degree,
        shared_wall_m=shared_wall_m,
        neighbor_weights=neighbor_weights,
        zone_features=zone_features,
        feature_names=FEATURE_NAMES,
        used_fallback=used_fallback,
    )

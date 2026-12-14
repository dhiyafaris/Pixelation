import numpy as np
from PIL import Image

from engine.effects.seeded import make_rng, reference_index_maps


def pixelate(image_object, scale_factor, jitter_val=0, block_val=0, sort_val=0, render_scale=1.0, seed=0):
    """
    Pixelates the image with 3 blendable glitch styles.
    - jitter_val: Horizontal row jitter (0-100)
    - block_val: Random block displacement (0-100)
    - sort_val: Horizontal pixel sorting (0-100)
    - render_scale: Factor to normalize pixel-based parameters across resolutions.
    - seed: Same seed gives the same glitch in the preview and the export.
    """
    if image_object is None:
        return None

    original_width, original_height = image_object.size
    source_arr = np.array(image_object.pixel_array, copy=True)

    # For pixelated previews, do the glitch work on the reduced-resolution image.
    # This preserves the aesthetic while avoiding unnecessary full-resolution passes.
    if scale_factor < 1.0:
        reduced_width = max(1, int(original_width * scale_factor))
        reduced_height = max(1, int(original_height * scale_factor))
        working_img = Image.fromarray(source_arr).resize((reduced_width, reduced_height), Image.NEAREST)
        arr = np.array(working_img)
    else:
        arr = source_arr

    height, width = arr.shape[:2]

    rows_map, _cols_map, ref_h, _ref_w = reference_index_maps(height, width, render_scale)

    # 1. Style: Row Jitter (Fine horizontal displacement)
    if jitter_val > 0 and width > 1:
        rng = make_rng(seed, 1)
        probability = jitter_val / 100.0
        ref_max_shift = max(1, int(jitter_val / 2))
        ref_selected = rng.random(ref_h) < probability
        ref_shifts = rng.integers(-ref_max_shift, ref_max_shift + 1, size=ref_h)
        rows = np.flatnonzero(ref_selected[rows_map])
        if rows.size > 0:
            shifts = np.round(ref_shifts[rows_map[rows]] * render_scale).astype(np.int64)
            column_indices = (np.arange(width)[None, :] - shifts[:, None]) % width
            arr[rows] = arr[rows[:, None], column_indices]

    # 2. Style: Block Displacement (Large chunks shifted)
    if block_val > 0 and width > 1 and height > 1:
        rng = make_rng(seed, 2)
        num_blocks = int(block_val / 5)
        max_h = min(height, max(2, int(height * (block_val / 100))))
        max_w = min(width, max(2, int(width * (block_val / 100))))
        ref_max_shift = max(1, int(block_val))
        for _ in range(num_blocks):
            u_h, u_w, u_y, u_x = rng.random(4)
            h_size = 1 + min(max_h - 1, int(u_h * max_h))
            w_size = 1 + min(max_w - 1, int(u_w * max_w))
            y = int(u_y * (height - h_size + 1))
            x = int(u_x * (width - w_size + 1))
            shift = int(round(rng.integers(-ref_max_shift, ref_max_shift + 1) * render_scale))
            arr[y:y+h_size, x:x+w_size] = np.roll(arr[y:y+h_size, x:x+w_size], shift, axis=1)

    # 3. Style: Pixel Sorting (Sort segments by brightness)
    if sort_val > 0 and width > 1 and height > 0:
        rng = make_rng(seed, 3)
        max_length = max(2, int(width * (sort_val / 100)))
        for _ in range(int(sort_val)):
            u_y, u_x, u_len = rng.random(3)
            # One preview row covers a band of rows at full resolution.
            ref_row = int(u_y * ref_h)
            y_start = min(height - 1, int(ref_row * height / ref_h))
            y_end = max(y_start + 1, min(height, int((ref_row + 1) * height / ref_h)))
            x_start = int(u_x * (width - 1))
            x_end = min(width, x_start + 1 + int(u_len * max_length))

            segment = arr[y_start:y_end, x_start:x_end]
            if segment.shape[1] <= 1:
                continue
            # Sort by sum of RGB values (brightness proxy), row by row.
            brightness = np.sum(segment[..., :3], axis=2, dtype=np.int32)
            order = np.argsort(brightness, axis=1, kind="stable")
            arr[y_start:y_end, x_start:x_end] = np.take_along_axis(segment, order[..., None], axis=1)

    # Apply Pixelation (Downsample/Upsample)
    img = Image.fromarray(arr)
    if scale_factor < 1.0:
        img = img.resize((original_width, original_height), Image.NEAREST)

    return img

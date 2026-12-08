"""
Minimal, dependency-free BC1 (DXT1) encoder + legacy DDS header writer.

Written to replace utils.convert_to_dds, whose output was a plain
uncompressed ARGB8888 DDS with no FourCC — a format real PS4 .xavatar
files (verified against a working file pulled from a jailbroken console)
do not use. Real files use classic DXT1-compressed DDS (legacy header,
FourCC "DXT1", no DX10 extension block).

BC1 reference: each 4x4 pixel block is encoded as:
  - color0 (RGB565, 2 bytes)
  - color1 (RGB565, 2 bytes)
  - 16 x 2-bit indices (4 bytes) selecting between color0, color1,
    and two interpolated colors (color0 > color1 -> opaque 4-color mode)

This picks the min/max-luminance pixels of each block as the two
endpoints (fast, "good enough" for small UI avatar icons; not as good
as a real cluster-fit encoder, but correct and valid for any BC1 reader).
"""
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageChops
from pathlib import Path


def _rgb888_to_565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def _565_to_rgb888(c):
    r = (c >> 11) & 0x1F
    g = (c >> 5) & 0x3F
    b = c & 0x1F
    r = (r << 3) | (r >> 2)
    g = (g << 2) | (g >> 4)
    b = (b << 3) | (b >> 2)
    return r, g, b


def _encode_opaque_block(block_rgb):
    """block_rgb: (16, 3) uint8 array for one 4x4 block."""
    # Pick endpoints along the axis of greatest variance (better than
    # plain min/max-luminance, still cheap).
    mean = block_rgb.mean(axis=0)
    centered = block_rgb.astype(np.int32) - mean
    cov = centered.T @ centered
    # Power iteration for the dominant eigenvector (3x3, a couple of
    # iterations converge plenty for 8-bit color data).
    axis = np.array([1.0, 1.0, 1.0])
    for _ in range(4):
        axis = cov @ axis
        norm = np.linalg.norm(axis)
        if norm < 1e-6:
            axis = np.array([1.0, 1.0, 1.0])
            break
        axis = axis / norm
    proj = centered @ axis
    i_min = int(np.argmin(proj))
    i_max = int(np.argmax(proj))
    c_max = tuple(int(v) for v in block_rgb[i_max])
    c_min = tuple(int(v) for v in block_rgb[i_min])

    color0 = _rgb888_to_565(*c_max)
    color1 = _rgb888_to_565(*c_min)
    if color0 == color1:
        # Degenerate (flat) block: nudge so we stay in 4-color mode and
        # avoid div-by-zero below.
        if color0 > 0:
            color1 = color0 - 1
        else:
            color0 = 1

    if color0 < color1:
        color0, color1 = color1, color0

    r0, g0, b0 = _565_to_rgb888(color0)
    r1, g1, b1 = _565_to_rgb888(color1)
    palette = np.array([
        [r0, g0, b0],
        [r1, g1, b1],
        [(2 * r0 + r1) / 3, (2 * g0 + g1) / 3, (2 * b0 + b1) / 3],
        [(r0 + 2 * r1) / 3, (g0 + 2 * g1) / 3, (b0 + 2 * b1) / 3],
    ])

    pixels = block_rgb.astype(np.float64)
    dists = ((pixels[:, None, :] - palette[None, :, :]) ** 2).sum(axis=2)
    indices = np.argmin(dists, axis=1)

    index_bits = 0
    for i, idx in enumerate(indices):
        index_bits |= int(idx) << (2 * i)

    return struct.pack('<HHI', color0, color1, index_bits)


def _encode_alpha_block(block_rgb, opaque_mask):
    """BC1 "3-color + punch-through alpha" mode: color0 <= color1 (as
    unsigned 16-bit values) signals this mode to any DXT1 decoder.
    Index 3 always means fully transparent (RGB ignored); indices 0/1/2
    are opaque and only ever assigned to texels that actually have
    alpha, so a decoder never shows the wrong color behind the mask.
    """
    opaque_rgb = block_rgb[opaque_mask]
    if len(opaque_rgb) == 0:
        # Fully transparent block: any color0 <= color1 works, every
        # index is 3 (transparent) so the RGB value is never read.
        color0, color1 = 0, 1
        index_bits = 0xFFFFFFFF
        return struct.pack('<HHI', color0, color1, index_bits)

    if len(opaque_rgb) == 1:
        c_max = c_min = tuple(int(v) for v in opaque_rgb[0])
    else:
        mean = opaque_rgb.mean(axis=0)
        centered = opaque_rgb.astype(np.int32) - mean
        cov = centered.T @ centered
        axis = np.array([1.0, 1.0, 1.0])
        for _ in range(4):
            axis = cov @ axis
            norm = np.linalg.norm(axis)
            if norm < 1e-6:
                axis = np.array([1.0, 1.0, 1.0])
                break
            axis = axis / norm
        proj = centered @ axis
        c_max = tuple(int(v) for v in opaque_rgb[int(np.argmax(proj))])
        c_min = tuple(int(v) for v in opaque_rgb[int(np.argmin(proj))])

    v_a = _rgb888_to_565(*c_max)
    v_b = _rgb888_to_565(*c_min)
    color0, color1 = (v_a, v_b) if v_a <= v_b else (v_b, v_a)
    if color0 == color1:
        # Keep color0 <= color1 strict-ish so this stays in alpha mode;
        # equal is already legal per spec, but nudge anyway for safety
        # against decoders that special-case color0 == color1.
        if color0 > 0:
            color0 -= 1
        else:
            color1 += 1

    r0, g0, b0 = _565_to_rgb888(color0)
    r1, g1, b1 = _565_to_rgb888(color1)
    palette = np.array([
        [r0, g0, b0],
        [r1, g1, b1],
        [(r0 + r1) / 2, (g0 + g1) / 2, (b0 + b1) / 2],
    ])

    index_bits = 0
    pixels = block_rgb.astype(np.float64)
    for i in range(16):
        if not opaque_mask[i]:
            idx = 3
        else:
            dists = ((palette - pixels[i]) ** 2).sum(axis=1)
            idx = int(np.argmin(dists))
        index_bits |= idx << (2 * i)

    return struct.pack('<HHI', color0, color1, index_bits)


def encode_bc1(img: Image.Image) -> bytes:
    """Encode an RGBA PIL image (any size, ideally multiple of 4) to
    raw BC1/DXT1 block data, padding up to a multiple of 4 on each side
    by edge-replication so partial border blocks still encode cleanly.

    Blocks that are fully opaque use BC1's normal 4-color mode; blocks
    that contain any transparent texel (e.g. the edge of a circular
    avatar mask) use BC1's 3-color + 1-bit punch-through alpha mode, so
    masked-out corners actually come out transparent on a real decoder
    instead of being silently dropped.
    """
    img = img.convert('RGBA')
    w, h = img.size
    pad_w = (-w) % 4
    pad_h = (-h) % 4
    arr = np.array(img, dtype=np.uint8)
    if pad_w or pad_h:
        arr = np.pad(arr, ((0, pad_h), (0, pad_w), (0, 0)), mode='edge')
    h_padded, w_padded = arr.shape[0], arr.shape[1]

    out = bytearray()
    for by in range(0, h_padded, 4):
        for bx in range(0, w_padded, 4):
            block = arr[by:by + 4, bx:bx + 4, :].reshape(16, 4)
            rgb = block[:, :3]
            opaque_mask = block[:, 3] >= 128
            if opaque_mask.all():
                out += _encode_opaque_block(rgb)
            else:
                out += _encode_alpha_block(rgb, opaque_mask)
    return bytes(out)


def _dds_header(width: int, height: int, linear_size: int) -> bytes:
    """Classic (legacy, non-DX10) DDS header for a DXT1-compressed
    texture — matches the layout seen in real PS4 .xavatar files
    (magic 'DDS ', FourCC 'DXT1', no DX10 extension block).

    Verified byte-for-byte against a real avatar128.dds pulled from a
    jailbroken PS4's /data/AVATARS/ folder: that file does NOT set
    DDSD_LINEARSIZE and leaves pitchOrLinearSize at 0, so we match
    that exactly rather than "more correct per spec" behaviour that
    wasn't actually confirmed to work on console.
    """
    DDSD_CAPS = 0x1
    DDSD_HEIGHT = 0x2
    DDSD_WIDTH = 0x4
    DDSD_PIXELFORMAT = 0x1000
    flags = DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH | DDSD_PIXELFORMAT

    DDPF_FOURCC = 0x4

    DDSCAPS_TEXTURE = 0x1000

    header = b'DDS '
    header += struct.pack('<I', 124)          # header size
    header += struct.pack('<I', flags)
    header += struct.pack('<I', height)
    header += struct.pack('<I', width)
    header += struct.pack('<I', 0)            # pitch or linear size (0, matches reference file)
    header += struct.pack('<I', 0)            # depth
    header += struct.pack('<I', 0)            # mip map count
    header += struct.pack('<11I', *([0] * 11))  # reserved1

    # Pixel format (32 bytes)
    header += struct.pack('<I', 32)           # pixel format size
    header += struct.pack('<I', DDPF_FOURCC)
    header += b'DXT1'
    header += struct.pack('<5I', 0, 0, 0, 0, 0)  # RGB bit count/masks unused for FourCC

    header += struct.pack('<I', DDSCAPS_TEXTURE)  # caps
    header += struct.pack('<3I', 0, 0, 0)         # caps2/3/4
    header += struct.pack('<I', 0)                # reserved2

    assert len(header) == 128, len(header)
    return header


def apply_circular_mask(img: Image.Image) -> Image.Image:
    """Center-crops to a square and cuts the corners transparent with an
    anti-aliased circular mask, matching the round look of PSN's own
    default avatar images (a plain square photo renders with visible
    square corners on the PS4 instead, unlike the stock avatars).
    """
    img = img.convert('RGBA')
    w, h = img.size
    if w != h:
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        img = img.crop((left, top, left + side, top + side))
    side = img.size[0]

    supersample = 4
    big = side * supersample
    mask = Image.new('L', (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    mask = mask.resize((side, side), Image.LANCZOS)

    r, g, b, a = img.split()
    img.putalpha(ImageChops.multiply(a, mask))
    return img


def convert_to_dds_bc1(image_path: Path, dds_path: Path, size: int):
    """Drop-in, format-correct replacement for utils.convert_to_dds."""
    img = apply_circular_mask(Image.open(image_path)).resize((size, size), Image.LANCZOS)
    block_data = encode_bc1(img)
    linear_size = len(block_data)
    header = _dds_header(size, size, linear_size)
    with open(dds_path, 'wb') as f:
        f.write(header)
        f.write(block_data)

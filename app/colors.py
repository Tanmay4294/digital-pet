# app/colors.py
"""Hex color helpers and per-kind color derivation. Pure Python."""
import re

DEFAULT_OVERRIDE_COLOR = '#20d6c7'


def normalize_override_color(value):
    if isinstance(value, str):
        value = value.strip()
        if re.fullmatch(r'#[0-9a-fA-F]{6}', value):
            return value.lower()
    return DEFAULT_OVERRIDE_COLOR


def resolve_display_color(original_color, enabled, selected_color):
    return normalize_override_color(selected_color) if enabled else original_color


def hex_to_rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in rgb)


def lerp_hex(a, b, k):
    """Blend color a toward color b by fraction k (0..1)."""
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex([x + (y - x) * k for x, y in zip(ra, rb)])


def kind_colors(base):
    """Colors for each cube kind, derived from one base color."""
    r, g, b = hex_to_rgb(base)
    light = (0.299 * r + 0.587 * g + 0.114 * b) > 170
    return {
        'body': base,
        'belly': lerp_hex(base, '#ffffff', 0.45),
        'eye': '#1e1e1e' if light else '#ffffff',
        'pupil': '#04342c',
        'lid': '#787873' if light else '#04342c',
        'gold': '#ffbe3c',
    }

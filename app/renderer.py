import math
from datetime import datetime
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QColor, QFontMetrics
from app.colors import kind_colors
from app.colors import resolve_display_color
from app.animation import (
    PALETTE,
    Z_SHAPE,
    LIGHTNING_SHAPE,
    QUESTION_SHAPE,
    WIFI_SHAPE,
    PARCEL_SHAPE,
    WATER_SHAPE,
    EYE_SHAPE,
    MOON_SHAPE,
    LAPTOP_SHAPE,
    GLOBE_SHAPE,
    HEADPHONES_SHAPE,
    ring_positions,
    ring_count,
    sign_rows,
)
from app.states import State
from app.timers import deadline_status, is_late_night


# Mini 5x5 pixel heart shape for click reaction
HEART_SHAPE = [
    " # # ",
    "#####",
    "#####",
    " ### ",
    "  #  ",
]


class PetCanvas(QWidget):
    def display_color(self, original_color):
        return resolve_display_color(
            original_color,
            getattr(self, 'override_color_enabled', False),
            getattr(self, 'override_color', '#20d6c7'),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self.state == State.HIDDEN:
            size = max(1, self.pet_size - 1)
            for cube in self.cubes:
                color = QColor(self.display_color(cube.color))
                color.setAlphaF(cube.alpha)
                painter.fillRect(int(cube.x) + self.offset_x, int(cube.y) + self.offset_y, size, size, color)
            return

        # Draw floating sleep Z particles if asleep
        if self.state == State.SLEEP:
            z_color = QColor(PALETTE['sleep'])
            for z in self.z_particles:
                if z.opacity > 0:
                    z_color.setAlphaF(z.opacity)
                    z_cell = 3
                    for zy, zrow in enumerate(Z_SHAPE):
                        for zx, zch in enumerate(zrow):
                            if zch == '#':
                                px = int(z.x + zx * z_cell)
                                py = int(z.y + zy * z_cell)
                                painter.fillRect(px, py, z_cell, z_cell, z_color)

        # Draw charging lightning particle (one-shot) or persistent bolt while CHARGING
        if self.state == State.CHARGING:
            l_color = QColor(PALETTE['charging_visual'])
            l_cell = self.prop_cell
            lx_base, ly_base = self.prop_position(LIGHTNING_SHAPE, 'above')
            for ly, lrow in enumerate(LIGHTNING_SHAPE):
                for lx, lch in enumerate(lrow):
                    if lch == '#':
                        painter.fillRect(int(lx_base + lx * l_cell), int(ly_base + ly * l_cell), l_cell, l_cell, l_color)
        elif self.lightning_particle and self.lightning_particle.opacity > 0:
            l_color = QColor(self.lightning_particle.color)
            l_color.setAlphaF(self.lightning_particle.opacity)
            l_cell = 4
            for ly, lrow in enumerate(LIGHTNING_SHAPE):
                for lx, lch in enumerate(lrow):
                    if lch == '#':
                        px = int(self.lightning_particle.x + lx * l_cell)
                        py = int(self.lightning_particle.y + ly * l_cell)
                        painter.fillRect(px, py, l_cell, l_cell, l_color)

        # Draw offline '?' + flickering Wi-Fi symbol above creature, or rebuilding arcs on reconnect
        if self.state == State.OFFLINE:
            q_color = QColor(PALETTE['offline'])
            q_cell = self.prop_cell
            bob_y = math.sin(self.offline_phase) * 3.0
            wx_base, wy_base = self.prop_position(WIFI_SHAPE, 'above')
            for wy, wrow in enumerate(WIFI_SHAPE):
                if wy < len(self.wifi_flicker) and not self.wifi_flicker[wy]:
                    continue
                for wx, wch in enumerate(wrow):
                    if wch == '#':
                        painter.fillRect(int(wx_base + wx * q_cell), int(wy_base + bob_y + wy * q_cell), q_cell, q_cell, q_color)
            qx_base, qy_base = self.prop_position(QUESTION_SHAPE, 'right')
            for qy, qrow in enumerate(QUESTION_SHAPE):
                for qx, qch in enumerate(qrow):
                    if qch == '#':
                        painter.fillRect(int(qx_base + qx * q_cell), int(qy_base + bob_y + qy * q_cell), q_cell, q_cell, q_color)
        elif self.wifi_rebuild_timer > 0.0:
            w_color = QColor(PALETTE['walk'])
            w_cell = self.prop_cell
            wx_base, wy_base = self.prop_position(WIFI_SHAPE, 'above')
            visible_rows = min(5, int((0.75 - self.wifi_rebuild_timer) / 0.15) + 1)
            for wy, wrow in enumerate(WIFI_SHAPE):
                if wy < 5 - visible_rows:
                    continue
                for wx, wch in enumerate(wrow):
                    if wch == '#':
                        painter.fillRect(int(wx_base + wx * w_cell), int(wy_base + wy * w_cell), w_cell, w_cell, w_color)

        # Draw shedding red cubes / purple dissolve particles
        for sp in self.shed_particles:
            if sp.opacity > 0:
                sp_color = QColor(sp.color)
                sp_color.setAlphaF(sp.opacity)
                painter.fillRect(int(sp.x), int(sp.y), 6, 6, sp_color)

        # Draw confetti / water splash particles
        for cp in self.confetti_particles:
            if cp.opacity > 0:
                cp_color = QColor(cp.color)
                cp_color.setAlphaF(cp.opacity)
                painter.fillRect(int(cp.x), int(cp.y), 5, 5, cp_color)

        # Draw floating overlay props (parcel, USB connector)
        for prop in self.overlay_props:
            if prop.opacity > 0:
                p_color = QColor(prop.color)
                p_color.setAlphaF(prop.opacity)
                for py, prow in enumerate(prop.shape):
                    for px, pch in enumerate(prow):
                        if pch == '#':
                            painter.fillRect(
                                int(prop.x + px * prop.cell_size),
                                int(prop.y + py * prop.cell_size),
                                prop.cell_size,
                                prop.cell_size,
                                p_color
                            )

        # Draw active reminder prop (water drop or eye)
        if self.state == State.REMINDER:
            r_type = self.state_context.get('reminder')
            shape = WATER_SHAPE if r_type == 'water' else (EYE_SHAPE if r_type == 'eyes' else None)
            if shape:
                r_color = QColor(PALETTE.get(r_type, PALETTE['walk']))
                r_cell = self.prop_cell
                rx_base, ry_base = self.prop_position(shape, 'above')
                for ry, rrow in enumerate(shape):
                    for rx, rch in enumerate(rrow):
                        if rch == '#':
                            painter.fillRect(
                                int(rx_base + rx * r_cell),
                                int(ry_base + ry * r_cell),
                                r_cell,
                                r_cell,
                                r_color
                            )

        # WP14: 10 orbiting pet-sized cubes above the head (1 vanishes per 10%)
        if self.focus_timer.running or (0 < self.focus_timer.seconds_left() < self.focus_timer.total_duration):
            n = ring_count(self.focus_timer.progress(), 10)
            ring_color = QColor(PALETTE['focus'] if self.focus_timer.mode == 'focus' else PALETTE['focus_break_color'])
            cx = self.offset_x + 4.5 * self.pet_size
            cy = self.offset_y - 2 * self.pet_size
            for rx, ry in ring_positions(n, self.ring_phase, cx, cy, 6 * self.pet_size, 1.6 * self.pet_size):
                painter.fillRect(int(rx), int(ry), self.pet_layout.cube, self.pet_layout.cube, ring_color)

        # Draw late-night indigo moon & falling stars after midnight
        if is_late_night(datetime.now().hour) and self.state != State.SLEEP:
            m_color = QColor(PALETTE['night'])
            m_cell = self.prop_cell
            moon_x, moon_y = self.prop_position(MOON_SHAPE)
            for my, mrow in enumerate(MOON_SHAPE):
                for mx, mch in enumerate(mrow):
                    if mch == '#':
                        painter.fillRect(int(moon_x + mx * m_cell), int(moon_y + my * m_cell), m_cell, m_cell, m_color)
            for fs in self.falling_stars:
                if fs.opacity > 0:
                    fs_color = QColor(fs.color)
                    fs_color.setAlphaF(fs.opacity)
                    painter.fillRect(int(fs.x), int(fs.y), 4, 4, fs_color)

        # Draw deadline sign (orange -> red, faster pulse as due approaches)
        if self.deadlines:
            try:
                status_label, d_color_hex, d_days = min(
                    (deadline_status(d) for d in self.deadlines),
                    key=lambda item: item[2]
                )
                if d_days <= 7:
                    pulse_speed = 1.8 if d_days <= 0 else (1.0 if d_days <= 3 else 0.5)
                    alpha = 0.6 + 0.4 * abs(math.sin(self.flash_phase * pulse_speed))
                    d_color = QColor(d_color_hex)
                    d_color.setAlphaF(alpha)
                    d_cell = self.prop_cell
                    d_rows = sign_rows(d_days)
                    dx_base, dy_base = self.prop_position(d_rows, 'above')
                    for dy, drow in enumerate(d_rows):
                        for dx, dch in enumerate(drow):
                            if dch == '#':
                                painter.fillRect(int(dx_base + dx * d_cell), int(dy_base + dy * d_cell), d_cell, d_cell, d_color)
            except ValueError:
                pass

        # Draw RAM burden parcel box above the head
        if self.is_ram_burden and self.state not in (State.HIDDEN, State.SLEEP, State.DND):
            ram_color = QColor(PALETTE['ram'])
            ram_cell = self.prop_cell
            rx_base, ry_base = self.prop_position(PARCEL_SHAPE, 'above')
            for ry, rrow in enumerate(PARCEL_SHAPE):
                for rx, rch in enumerate(rrow):
                    if rch == '#':
                        painter.fillRect(int(rx_base + rx * ram_cell), int(ry_base + ry * ram_cell), ram_cell, ram_cell, ram_color)

        # Draw DND cube moon beside the gray pet
        if self.state == State.DND:
            m_color = QColor(PALETTE['night'])
            m_cell = self.prop_cell
            mx_base, my_base = self.prop_position(MOON_SHAPE, 'right')
            for my, mrow in enumerate(MOON_SHAPE):
                for mx, mch in enumerate(mrow):
                    if mch == '#':
                        painter.fillRect(int(mx_base + mx * m_cell), int(my_base + my * m_cell), m_cell, m_cell, m_color)

        # Draw active foreground app prop (laptop + typing hands, orbiting globe, headphones)
        if self.active_app_prop and self.state not in (State.HIDDEN, State.DND, State.SLEEP, State.OFFLINE, State.REMINDER):
            prop_map = {
                'laptop': (LAPTOP_SHAPE, PALETTE['app_laptop']),
                'globe': (GLOBE_SHAPE, PALETTE['app_globe']),
                'headphones': (HEADPHONES_SHAPE, PALETTE['app_headphones']),
            }
            if self.active_app_prop in prop_map:
                a_shape, a_hex = prop_map[self.active_app_prop]
                a_color = QColor(a_hex)
                a_cell = self.prop_cell
                ax_base, ay_base = self.prop_position(a_shape, 'left')
                if self.active_app_prop == 'globe':
                    ax_base += math.cos(self.ring_phase) * self.pet_size * 0.6
                    ay_base += math.sin(self.ring_phase) * self.pet_size * 0.35
                for ay, arow in enumerate(a_shape):
                    for ax, ach in enumerate(arow):
                        if ach == '#':
                            painter.fillRect(int(ax_base + ax * a_cell), int(ay_base + ay * a_cell), a_cell, a_cell, a_color)
                if self.active_app_prop == 'laptop':
                    hand_y = ay_base + len(a_shape) * a_cell + 1
                    off_l = int(2 * abs(math.sin(self.offline_phase * 3.0)))
                    off_r = int(2 * abs(math.cos(self.offline_phase * 3.0)))
                    painter.fillRect(int(ax_base + a_cell), int(hand_y - off_l), a_cell, a_cell, a_color)
                    painter.fillRect(int(ax_base + 4 * a_cell), int(hand_y - off_r), a_cell, a_cell, a_color)

        # Draw each particle cube
        cube_size = self.pet_layout.cube
        offset_x = self.offset_x
        offset_y = self.offset_y
        for c in self.cubes:
            if c.alpha <= 0.02:
                continue
            original_color = PALETTE['drag'] if self.is_dragging else c.color
            color = QColor(self.display_color(original_color))
            color.setAlphaF(max(0.0, min(1.0, c.alpha)))

            if c.kind in ('eye', 'lid'):
                x, y = int(c.x) + offset_x, int(c.y) + offset_y
                palette = kind_colors(c.color)
                if c.kind == 'lid' or self.state == State.SLEEP or self.blink_remaining > 0:
                    painter.fillRect(x, y + cube_size // 3, cube_size, max(1, cube_size // 3), QColor(palette['lid']))
                else:
                    h = max(1, round(cube_size * 0.6)) if is_late_night(datetime.now().hour) else cube_size
                    painter.fillRect(x, y, cube_size, h, QColor(PALETTE['white']))
                    pupil = max(1, round(h * 0.45))
                    dx = round((cube_size - pupil) * (0.5 + self.look_direction * 0.25))
                    painter.fillRect(x + dx, y + (h - pupil) // 2, pupil, pupil, QColor(palette['pupil']))
                continue
            painter.fillRect(
                int(c.x) + offset_x,
                int(c.y) + offset_y,
                cube_size,
                cube_size,
                color
            )

        for food in self.food_cubes:
            painter.fillRect(int(offset_x + food.x), int(offset_y + food.y),
                             self.prop_cell, self.prop_cell, QColor(food.color))

        # Happy mood gets brief procedural cube sparkles.
        if self.mood >= 75 and self.state not in (State.DND, State.HIDDEN, State.SLEEP):
            sparkle_color = QColor(PALETTE['sparkle'])
            sparkle_phase = self.music_phase * 1.7
            for i, (sx, sy) in enumerate(((2, -1), (7, -2), (10, 1), (-1, 2))):
                if math.sin(sparkle_phase + i * 1.8) > 0.45:
                    sparkle_color.setAlpha(max(40, min(255, int(80 + self.mood * 1.75))))
                    painter.fillRect(int(self.offset_x + sx * self.pet_size), int(self.offset_y + sy * self.pet_size), 3, 3, sparkle_color)

        if self.yawn_remaining > 0 and self.state != State.SLEEP:
            x, y = self.pet_layout.px(4, 5)
            painter.fillRect(x, y, cube_size, max(1, int(cube_size * 0.8)), QColor('#04342c'))

        if self.speech_bubble and self.speech_bubble.visible_text:
            self.draw_speech_bubble(painter, self.speech_bubble.visible_text)

        # Keep the heart burst above speech bubbles so the interaction stays visible.
        for heart in self.hearts:
            if heart.opacity <= 0:
                continue
            heart_color = QColor(PALETTE['click'])
            heart_color.setAlphaF(heart.opacity)
            cell_size = heart.cell_size
            for hy, hrow in enumerate(HEART_SHAPE):
                for hx, hch in enumerate(hrow):
                    if hch == '#':
                        painter.fillRect(
                            int(heart.x + hx * cell_size),
                            int(heart.y + hy * cell_size),
                            cell_size,
                            cell_size,
                            heart_color,
                        )

    def draw_speech_bubble(self, painter: QPainter, text: str):
        """Draw a pixel-border bubble sized to its rendered, wrapped text."""
        metrics = QFontMetrics(painter.font())
        max_width = max(40, self.width() - 4)
        max_text_width = max(24, max_width - 16)
        words = str(text).split()
        lines = []
        current = ''
        for word in words:
            candidate = f'{current} {word}'.strip()
            if current and metrics.horizontalAdvance(candidate) <= max_text_width:
                current = candidate
                continue
            if current:
                lines.append(current)
            current = ''
            # Also break unusually long words so no glyph can exceed the bubble.
            for char in word:
                if current and metrics.horizontalAdvance(current + char) > max_text_width:
                    lines.append(current)
                    current = char
                else:
                    current += char
        if current or not lines:
            lines.append(current)

        line_height = max(12, metrics.height())
        text_width = max(metrics.horizontalAdvance(line) for line in lines)
        width = min(max_width, max(40, int(text_width + 16)))
        height = len(lines) * line_height + 12
        x = max(2, min((self.width() - width) // 2, self.width() - width - 2))
        y = max(2, self.offset_y - height - 2 * self.pet_size)
        edge = QColor(PALETTE['white'])
        fill = QColor(PALETTE['tray_background'])
        painter.fillRect(x + 4, y, width - 8, height, fill)
        painter.fillRect(x, y + 4, width, height - 8, fill)
        for xx in range(x + 4, x + width - 4, 4):
            painter.fillRect(xx, y, 3, 3, edge)
            painter.fillRect(xx, y + height - 3, 3, 3, edge)
        for yy in range(y + 4, y + height - 4, 4):
            painter.fillRect(x, yy, 3, 3, edge)
            painter.fillRect(x + width - 3, yy, 3, 3, edge)
        painter.fillRect(x + 3, y + 3, 3, 3, edge)
        painter.fillRect(x + width - 6, y + 3, 3, 3, edge)
        painter.fillRect(x + 3, y + height - 6, 3, 3, edge)
        painter.fillRect(x + width - 6, y + height - 6, 3, 3, edge)
        painter.setPen(QColor(PALETTE['white']))
        for index, line in enumerate(lines):
            painter.drawText(x + 8, y + 6 + metrics.ascent() + index * line_height, line)

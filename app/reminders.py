import math
import time
from app.animation import PALETTE, spring, apply_jump, ConfettiParticle, apply_rain


# WP12 per-reminder durations and speech lines
REMINDER_SECONDS = {'break': 10.0, 'water': 6.0, 'eyes': 20.0}
REMINDER_TEXT = {
    'break': 'Take a break and stretch!',
    'water': 'Time to drink water',
    'eyes': 'Look away for 20 seconds',
}


class ReminderBehavior:
    def poll_reminders(self):
        # Check active-time health reminders (WP12: only active time at PC counts)
        now_rem = time.monotonic()
        dt_rem, self._last_rem_tick = now_rem - self._last_rem_tick, now_rem
        idle_sec = self.state_context.get('idle_seconds', 0.0)
        suppressed = bool(
            self.state_context.get('dnd')
            or self.state_context.get('fullscreen')
            or self.state_context.get('focus')
        )
        for kind in self.active_reminders.tick(dt_rem, idle_sec, suppressed):
            if not self.reminders_enabled.get(kind, True) or self.state_context.get('reminder'):
                continue
            self.state_context['reminder'] = kind
            self.reminder_timer = REMINDER_SECONDS.get(kind, 6.0)
            self.reminder_phase = 0.0
            self.say(REMINDER_TEXT.get(kind, 'Reminder'), lifetime=min(6.0, self.reminder_timer))
            if kind == 'water':
                apply_rain(self.cubes, intensity=6.0)
                for _ in range(8):
                    self.confetti_particles.append(
                        ConfettiParticle(
                            x=self.offset_x + 4.67 * self.pet_size,
                            y=self.offset_y + 1.11 * self.pet_size,
                            color=PALETTE['water']
                        )
                    )
            elif kind == 'break':
                apply_jump(self.cubes, impulse_y=-55.0)
                self.break_tap_remaining = 0.28
            elif kind == 'eyes':
                self.look_direction = 1

    def advance_reminder(self, dt):
        r_type = self.state_context.get('reminder')
        if r_type == 'break':
            # Warm-orange stretch posture
            stretch = 1.0 + 0.25 * abs(math.sin(self.reminder_phase))
            tap = 2.0 * abs(math.sin(self.reminder_phase * 3.5)) if self.break_tap_remaining > 0 else 0.0
            for c in self.cubes:
                spring(c, c.home_x, c.home_y * stretch - (stretch - 1.0) * 18.0 + tap, dt)
        elif r_type == 'eyes':
            self.look_direction = 1
            # Gentle blink compression periodically
            blink = 0.45 if math.sin(self.reminder_phase * 1.5) > 0.7 else 1.0
            for c in self.cubes:
                spring(c, c.home_x, 27.0 + (c.home_y - 27.0) * blink, dt)
        else:
            for c in self.cubes:
                spring(c, c.home_x, c.home_y, dt)

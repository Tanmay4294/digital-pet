import time
from app.cubes import morph_to_shape, SHAPE, LEVEL_EXTRAS
from app.animation import (
    spring,
    apply_squash,
    apply_jump,
    drop_cubes,
    ShedParticle,
    LightningParticle,
    apply_fall,
    apply_burst,
)


class BatteryBehavior:
    def trigger_power_transition(self, mode: str, color: str):
        """Triggers a one-shot animation when power state changes."""
        if mode == 'charging_fill':
            apply_jump(self.cubes, impulse_y=-70.0)
            self.lightning_particle = LightningParticle(
                x=self.offset_x + 3.89 * self.pet_size,
                y=self.offset_y - 2.78 * self.pet_size,
                color=color
            )
        elif mode == 'full_gold':
            apply_burst(self.cubes)
            apply_jump(self.cubes, impulse_y=-85.0)
        elif mode == 'cube_shed':
            for c in self.cubes[::6]:
                self.shed_particles.append(
                    ShedParticle(x=self.offset_x + c.x, y=self.offset_y + c.y, color=color)
                )
        elif mode == 'critical_flash':
            apply_squash(self.cubes, impulse_y=50.0)
            for c in self.cubes[::5]:
                self.shed_particles.append(
                    ShedParticle(x=self.offset_x + c.x, y=self.offset_y + c.y, color=color)
                )

    def enter_low_battery(self, critical: bool):
        drop_cubes(self.cubes, 0.25 if critical else 0.12)
        apply_fall(self.cubes, intensity=4.0)
        now = time.monotonic()
        if now - self._last_battery_say > 600:
            self._last_battery_say = now
            self.say('Battery low. Plug me in!')

    def leave_low_battery(self):
        extras = LEVEL_EXTRAS[min(3, max(1, int(self.level)))]
        self.cubes = morph_to_shape(self.cubes, SHAPE, self.pet_size, extras)

    def advance_low_battery(self, dt: float, critical: bool = False):
        """Low/critical battery: ears droop; low battery walks at 60%, critical stands still."""
        if not critical:
            self.advance_position(dt, speed_mult=0.6)
        for c in self.cubes:
            droop = 0.4 * self.pet_size if c.home_y < 2 * self.pet_size else 0.0
            spring(c, c.home_x, c.home_y + droop, dt)

    def advance_charging(self, dt: float):
        """Charging: stands still while green fills bottom-up."""
        for c in self.cubes:
            spring(c, c.home_x, c.home_y, dt)

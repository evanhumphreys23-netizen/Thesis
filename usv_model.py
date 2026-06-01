# usv_model.py
"""
USV Platform Dynamics and Control
-----------------------------------------------------
This module governs the physics integration and control laws for the USV agents Class.

Core Subsystems:
- Artificial Potential Fields (APF): Handles collision avoidance and path/station
  seeking using repulsive and attractive force vectors.
- Surge Control (PD & Sigmoid): Utilizes a PD controller for strict formation
  station-keeping, and a Sigmoid S-curve for aggressive intercept attack runs.
- First-Order Lag Physics: Simulates water resistance and engine inertia.

Context: Naval Postgraduate School - Thesis Research
"""

from __future__ import division
import math
import config


# noinspection PyUnusedLocal
class USVPlatform(object):
    """
    Represents a single USV agent in the simulation.
    Handles physics integration and unified control law computation.
    """

    def __init__(self, usv_id, start_x, start_y, role='follower'):
        """Initializes the USV kinematic state, roles, and tracking telemetry."""
        self.id = usv_id
        self.role = role

        self.x = start_x
        self.y = start_y
        self.psi = 0.0
        self.speed = 0.0
        self.yaw_rate = 0.0
        self.acceleration = 0.0
        self.yaw_acceleration = 0.0

        self.current_wp_index = 0
        self.finished = False
        self.prev_wp = (start_x, start_y)

        self.leader_ref = None
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.is_aa_active = False

        self.prev_psi_err = 0.0
        self.current_surge_err = 0.0
        self.current_psi_err = 0.0
        self.current_xte = 0.0
        self.x_force_mag = 0.0
        self.y_force_mag = 0.0
        self.total_force_mag = 0.0

        self.path_x = []
        self.path_y = []

        self.start_time = None
        self.sim_time = 0.0

    def set_formation_offset(self, dx, dy):
        """Sets the desired station relative to the leader (Body Frame)."""
        self.offset_x = dx
        self.offset_y = dy

    @staticmethod
    def normalize_angle(angle):
        """Wraps angle to [-pi, pi] for shortest-path turning calculation."""
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

    @staticmethod
    def clamp_yaw_rate(raw_rate):
        """Saturates rudder input based on physical turning limits."""
        limit = config.MAX_ROT_RAD
        if raw_rate > limit:
            return limit
        elif raw_rate < -limit:
            return -limit
        return raw_rate

    # ==========================================
    # APF & GEOMETRY HELPER FUNCTIONS
    # ==========================================

    def _get_attraction_force(self, target_x, target_y, gain=1.0, is_spring=False):
        """
        Calculates attractive potential (pull) towards a coordinate.
        Includes Force Saturation to prevent distant waypoints from overwhelming local evasion.
        If is_spring is True, force magnitude scales linearly with distance (Rubber Band).
        """
        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.sqrt(dx ** 2 + dy ** 2)

        if dist > 0:
            # 1. Baseline motivation is the standard transit speed
            pull_magnitude = config.BASE_SPEED

            # 2. Apply Hooke's Law (Spring Force) if active
            if is_spring:
                pull_magnitude += (config.APF_SPRING_K * dist)

            # 3. Force Saturation (Capping)
            # Cap so it can never overwhelm the repulsion potential
            MAX_ATT_FORCE = config.BASE_SPEED * config.APF_MAX_ATTRACT_MULTIPLIER
            pull_magnitude = min(pull_magnitude, MAX_ATT_FORCE)

            # 4. Resolve directional components
            fx = (dx / dist) * pull_magnitude * gain
            fy = (dy / dist) * pull_magnitude * gain

            return fx, fy, dist

        return 0.0, 0.0, 0.0

    def _get_repulsion_force(self, obstacle_list, safe_dist, gain):
        """
        Calculates repulsive potential (push) from obstacles/other USVs.
        Includes singularity protection and Force Saturation (clipping) to prevent
        gradient explosions at extremely close ranges.
        Logs distance to the closest obstacle evaluated.
        """
        fx, fy = 0.0, 0.0
        min_dist = float('inf')

        if not obstacle_list or safe_dist <= 0:
            return fx, fy, min_dist

        # MAX_FORCE prevents the "slingshot effect" if USVs get perilously close.
        MAX_FORCE = config.BASE_SPEED * config.APF_MAX_REPULSE_MULTIPLIER

        for obs in obstacle_list:
            if obs is self: continue

            dx = self.x - obs.x
            dy = self.y - obs.y
            dist = math.sqrt(dx ** 2 + dy ** 2)

            # Singularity Protection
            # If coordinates perfectly overlap, assign a tiny microscopic offset
            # to prevent Python from throwing a DivisionByZero error.
            if dist < 1e-6:
                dx, dy = 0.001, 0.001
                dist = 0.0014  # sqrt(0.001^2 + 0.001^2)

            if dist < min_dist:
                min_dist = dist

            # Calculate Force
            if dist < safe_dist:
                # Raw inverse-square calculation
                scale = gain * config.BASE_SPEED * (1.0 / dist - 1.0 / safe_dist)

                # 3. Force Saturation (Capping)
                scale = min(scale, MAX_FORCE)

                fx += (dx / dist) * scale
                fy += (dy / dist) * scale

        return fx, fy, min_dist

    def _get_formation_slot(self):
        """Calculates the global (X,Y) coordinates of the assigned formation station."""
        if not self.leader_ref:
            return self.x, self.y

        l_x, l_y, l_psi = self.leader_ref.x, self.leader_ref.y, self.leader_ref.psi

        slot_x = l_x + (math.cos(l_psi) * self.offset_x - math.sin(l_psi) * self.offset_y)
        slot_y = l_y + (math.sin(l_psi) * self.offset_x + math.cos(l_psi) * self.offset_y)
        return slot_x, slot_y

    # noinspection PyMethodMayBeStatic
    def _get_discrete_throttle(self, desired_continuous_speed):
        """Maps a mathematical speed request to the nearest physical Engine Order preset."""
        allowed_speeds = [
            config.IDLE_SPEED,
            config.SLOW_SPEED,
            config.BASE_SPEED,
            config.STATION_SPEED,
            config.SPRINT_SPEED
        ]
        return min(allowed_speeds, key=lambda x: abs(x - desired_continuous_speed))

    # ==========================================
    # MAIN CONTROLLER
    # ==========================================

    def compute_control(self, waypoints, time, hostiles=None, intercept_pt=None, fleet=None, obstacles=None):
        """
        Executes the Unified Control Law (APF Steering + PD/Sigmoid Throttle).
        """
        self.sim_time = time
        if self.start_time is None:
            self.start_time = time

        fx_total = 0.0
        fy_total = 0.0
        dist_to_primary = 0.0

        self.raw_f_attract = 0.0
        self.raw_f_rep_fleet = 0.0
        self.raw_f_rep_hostile = 0.0

        # --- PHASE A: ATTRACTION LOGIC (Where do I want to go?) ---
        if self.role == 'leader':
            if self.finished or self.current_wp_index >= len(waypoints):
                self.finished = True
                self.yaw_rate = 0.0
                self.acceleration = -self.speed / config.ENGINE_TAU
                # Do not return; continue to Phase B for evasion
                fx, fy, dist_to_primary = 0.0, 0.0, 0.0
            else:
                wp = waypoints[self.current_wp_index]
                fx, fy, dist_to_primary = self._get_attraction_force(wp[0], wp[1], gain=config.APF_LEADER_GAIN,
                                                                     is_spring=True)

                if dist_to_primary < config.ACCEPTANCE_RADIUS:
                    self.prev_wp = wp
                    self.current_wp_index += 1
                    if self.current_wp_index >= len(waypoints):
                        self.finished = True

            fx_total += fx
            fy_total += fy
            self.raw_f_attract = math.sqrt(fx ** 2 + fy ** 2)

        elif self.role == 'follower' or (self.role == 'aa_boat' and not intercept_pt):
            sx, sy = self._get_formation_slot()
            gain = config.APF_FOLLOWER_GAIN if self.role == 'follower' else config.AA_FORMATION_GAIN
            fx, fy, dist_to_primary = self._get_attraction_force(sx, sy, gain=gain, is_spring=True)
            fx_total += fx
            fy_total += fy
            self.raw_f_attract = math.sqrt(fx ** 2 + fy ** 2)
            self.is_aa_active = False

        elif self.role == 'aa_boat' and intercept_pt:
            sx, sy = self._get_formation_slot()
            fx, fy, _ = self._get_attraction_force(sx, sy, gain=config.AA_FORMATION_GAIN)
            fx_total += fx
            fy_total += fy

            # AA Boat actively hunts the moving intercept point
            fx, fy, dist_to_primary = self._get_attraction_force(intercept_pt[0], intercept_pt[1],
                                                                 gain=config.AA_INTERCEPT_GAIN, is_spring=False)
            fx_total += fx
            fy_total += fy
            self.raw_f_attract = math.sqrt(fx ** 2 + fy ** 2)
            self.is_aa_active = True

        self.path_x.append(self.x)
        self.path_y.append(self.y)

        # --- PHASE B: UNIVERSAL REPULSION LOGIC ---
        min_fleet_dist = float('inf')
        min_obs_dist = float('inf')
        # 1. Independent Fleet/Obstacle Avoidance
        if fleet:
            fxr, fyr, min_fleet_dist = self._get_repulsion_force(fleet, config.APF_FLEET_REPULSION_DIST,
                                                                 config.APF_FLEET_REPULSION_GAIN)
            fx_total += fxr
            fy_total += fyr
            self.raw_f_rep_fleet = math.sqrt(fxr ** 2 + fyr ** 2)
        if obstacles:
            fxr, fyr, min_obs_dist = self._get_repulsion_force(obstacles, config.APF_OBSTACLE_REPULSION_DIST,
                                                    config.APF_OBSTACLE_REPULSION_GAIN)
            fx_total += fxr
            fy_total += fyr

        is_actively_evading = False

        # 2. Tactical Hostile Evasion (Calculated by LEADER ONLY)
        if self.role == 'leader' and hostiles and config.HOSTILE_REPULSION_ENABLED:
            fxr, fyr, d2h = self._get_repulsion_force(hostiles, config.APF_HOSTILE_REPULSION_DIST,
                                                      config.APF_HOSTILE_REPULSION_GAIN)
            if d2h <= config.APF_HOSTILE_REPULSION_DIST:
                is_actively_evading = True
            fx_total += fxr
            fy_total += fyr
            self.raw_f_rep_hostile = math.sqrt(fxr ** 2 + fyr ** 2)
        if self.role in ['follower', 'aa_boat'] and self.leader_ref and not self.is_aa_active:

            # 1. Repulsion Suppression Gate (Collision takes priority)
            is_avoiding_collision = (min_fleet_dist < config.APF_FLEET_REPULSION_DIST) or \
                                    (min_obs_dist < config.APF_OBSTACLE_REPULSION_DIST)

            if not is_avoiding_collision:
                # 2. Exponential Distance Decay
                # The decay rate controls how fast the alignment force fades as distance increases.
                decay_rate = config.ALIGN_DECAY
                dynamic_multiplier = math.exp(-decay_rate * dist_to_primary)

                # Calculate dynamic magnitude and resolve components
                align_mag = config.BASE_SPEED * config.K_ALIGN * dynamic_multiplier
                fx_total += align_mag * math.cos(self.leader_ref.psi)
                fy_total += align_mag * math.sin(self.leader_ref.psi)

        # --- GLOBAL GAIN RAMP ---
        gain_scale = min(1.0, (self.sim_time - self.start_time) / config.APF_T_RAMP)
        fx_total *= gain_scale
        fy_total *= gain_scale

        self.x_force_mag = fx_total
        self.y_force_mag = fy_total
        self.total_force_mag = math.sqrt(fx_total ** 2 + fy_total ** 2)

        # --- PHASE C: ACTUATOR COMMANDS ---
        desired_heading = math.atan2(fy_total, fx_total)
        psi_err = self.normalize_angle(desired_heading - self.psi)

        # 1. Calculate the derivative of the heading error (Autopilot D-term)
        psi_err_dot = (psi_err - self.current_psi_err) / config.DT
        self.current_psi_err = psi_err

        # 2. AUTOPILOT COMMAND: Execute full PD Control Law
        # This is what the Artificial Potential Field *wants* the boat to do.
        raw_commanded_yaw_rate = (config.K_HEAD_P * psi_err) + (config.K_HEAD_D * psi_err_dot)
        commanded_yaw_rate = self.clamp_yaw_rate(raw_commanded_yaw_rate)

        # 3. PHYSICAL RESPONSE: First-Order Differential Lag (Rotational Inertia)
        # This calculates acceleration based on the difference between the command and current physical state.
        self.yaw_acceleration = (commanded_yaw_rate - self.yaw_rate) / config.RUDDER_TAU

        # --- SURGE CONTROLLER (Throttle) ---
        commanded_throttle = config.BASE_SPEED

        if self.role == 'leader':
            if is_actively_evading:
                commanded_throttle = config.SPRINT_SPEED  # The Evasion Sprint
            else:
                commanded_throttle = config.BASE_SPEED  # Standard Transit

        elif self.role == 'aa_boat' and self.is_aa_active:
            v_min = config.AA_MIN_ENGAGE_SPEED
            v_max = config.SPRINT_SPEED

            exponent = -config.AA_SIGMOID_K * (dist_to_primary - config.AA_SIGMOID_SHIFT)
            clamp = config.SIGMOID_OVERFLOW_CLAMP
            exponent = max(-clamp, min(clamp, exponent))

            continuous_speed_req = v_min + (v_max - v_min) / (1.0 + math.exp(exponent))
            commanded_throttle = self._get_discrete_throttle(continuous_speed_req)

        else:
            sx, sy = self._get_formation_slot()
            dx_slot = sx - self.x
            dy_slot = sy - self.y
            dist_slot = math.sqrt(dx_slot ** 2 + dy_slot ** 2)

            rel_bearing_to_slot = self.normalize_angle(math.atan2(dy_slot, dx_slot) - self.psi)
            surge_err = dist_slot * math.cos(rel_bearing_to_slot)
            surge_err_dot = (surge_err - self.current_surge_err) / config.DT
            self.current_surge_err = surge_err

            # Surge PD Controller
            continuous_speed_req = config.BASE_SPEED + (config.K_SURGE_P * surge_err) + (
                    config.K_SURGE_D * surge_err_dot)
            commanded_throttle = self._get_discrete_throttle(continuous_speed_req)

        # --- PHASE D: PHYSICS ENGINE ---
        # First-Order Differential Lag for Surge (Engine Spool-up)
        self.acceleration = (commanded_throttle - self.speed) / config.ENGINE_TAU

    def update(self, dt):
        """Integrates equations of motion (Euler method) based on time step (dt)."""
        self.speed += self.acceleration * dt
        self.x += self.speed * math.cos(self.psi) * dt
        self.y += self.speed * math.sin(self.psi) * dt

        self.yaw_rate += self.yaw_acceleration * dt
        self.psi += self.yaw_rate * dt
        self.psi = self.normalize_angle(self.psi)

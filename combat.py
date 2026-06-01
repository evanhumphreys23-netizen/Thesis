# combat.py
"""
Tactical Engagement and Weapons System
-----------------------------------------------------
This module governs the stochastic engagement logic and logistics for the
Anti-Air (AA) capable USV. It transitions the simulation from purely
kinematic pathfinding into a probabilistic combat model.

Core Subsystems:
- Bilinear Interpolation (Pk Surface): Calculates the Probability of Hit (P_h)
  dynamically based on the shooter's Speed and Range to Target.
- Combat Controller: Manages Rules of Engagement (ROE), magazine capacity,
  and weapon cooldowns.
- Optimal Release Logic: Evaluates the first derivative (slope) of the P_h
  curve over time, holding fire until a local maximum probability is reached.

Context: Naval Postgraduate School - Thesis Research
"""

import math
import random
import config


class CombatController(object):
    """
    Manages the tactical engagement state for an Anti-Air capable USV.
    """

    def __init__(self):
        """Initializes tactical states, cooldown timers, and statistical trackers."""
        self.magazine = config.AA_MAG
        self.last_shot_time = -999.0
        self.cooldown_duration = config.AA_CLDWN
        self.threshold = config.AA_SHOOT_THRESH

        # Target History for calculating P_h slope {id(hostile): prev_p_hit}
        self.p_hit_history = {}

        # Logging State
        self.shots_fired = 0
        self.kills = 0

    @staticmethod
    def calculate_hit_probability(aa_boat, hostile):
        """
        Calculates the Probability of Hit (P_h) using a Bilinear Interpolation surface.

        Args:
            aa_boat (USVPlatform): The intercepting vessel.
            hostile (HostileTarget): The tracked threat.

        Returns:
            float: Probability of hit between 0.0 and 1.0.
        """
        dx = hostile.x - aa_boat.x
        dy = hostile.y - aa_boat.y
        target_range = math.sqrt(dx ** 2 + dy ** 2)

        shooter_speed = aa_boat.speed
        wez_range = config.AA_WEZ

        # BOUNDARY CONDITIONS
        if target_range > wez_range:
            return 0.0

        # INTERPOLATION MATRIX
        known_points = {
            # INNER WEZ BAND
            (config.PH_RANGE_INNER_PCT * wez_range, config.IDLE_SPEED): config.PH_SURFACE_INNER[0],
            (config.PH_RANGE_INNER_PCT * wez_range, config.SLOW_SPEED): config.PH_SURFACE_INNER[1],
            (config.PH_RANGE_INNER_PCT * wez_range, config.TRANSIT_SPEED): config.PH_SURFACE_INNER[2],
            (config.PH_RANGE_INNER_PCT * wez_range, config.STATION_SPEED): config.PH_SURFACE_INNER[3],
            (config.PH_RANGE_INNER_PCT * wez_range, config.SPRINT_SPEED): config.PH_SURFACE_INNER[4],

            # MID WEZ BAND
            (config.PH_RANGE_MID_PCT * wez_range, config.IDLE_SPEED): config.PH_SURFACE_MID[0],
            (config.PH_RANGE_MID_PCT * wez_range, config.SLOW_SPEED): config.PH_SURFACE_MID[1],
            (config.PH_RANGE_MID_PCT * wez_range, config.TRANSIT_SPEED): config.PH_SURFACE_MID[2],
            (config.PH_RANGE_MID_PCT * wez_range, config.STATION_SPEED): config.PH_SURFACE_MID[3],
            (config.PH_RANGE_MID_PCT * wez_range, config.SPRINT_SPEED): config.PH_SURFACE_MID[4],

            # OUTER WEZ BAND
            (config.PH_RANGE_OUTER_PCT * wez_range, config.IDLE_SPEED): config.PH_SURFACE_OUTER[0],
            (config.PH_RANGE_OUTER_PCT * wez_range, config.SLOW_SPEED): config.PH_SURFACE_OUTER[1],
            (config.PH_RANGE_OUTER_PCT * wez_range, config.TRANSIT_SPEED): config.PH_SURFACE_OUTER[2],
            (config.PH_RANGE_OUTER_PCT * wez_range, config.STATION_SPEED): config.PH_SURFACE_OUTER[3],
            (config.PH_RANGE_OUTER_PCT * wez_range, config.SPRINT_SPEED): config.PH_SURFACE_OUTER[4],
        }

        # BILINEAR INTERPOLATION MATH
        grid_ranges = sorted(list(set(k[0] for k in known_points.keys())))
        grid_speeds = sorted(list(set(k[1] for k in known_points.keys())))

        r = max(grid_ranges[0], min(grid_ranges[-1], target_range))
        s = max(grid_speeds[0], min(grid_speeds[-1], shooter_speed))

        r1, r2 = grid_ranges[0], grid_ranges[-1]
        for i in range(len(grid_ranges) - 1):
            if grid_ranges[i] <= r <= grid_ranges[i + 1]:
                r1, r2 = grid_ranges[i], grid_ranges[i + 1]
                break

        s1, s2 = grid_speeds[0], grid_speeds[-1]
        for i in range(len(grid_speeds) - 1):
            if grid_speeds[i] <= s <= grid_speeds[i + 1]:
                s1, s2 = grid_speeds[i], grid_speeds[i + 1]
                break

        r_ratio = (r - r1) / (r2 - r1) if r2 != r1 else 0.0
        s_ratio = (s - s1) / (s2 - s1) if s2 != s1 else 0.0

        p_r1 = known_points[(r1, s1)] * (1 - s_ratio) + known_points[(r1, s2)] * s_ratio
        p_r2 = known_points[(r2, s1)] * (1 - s_ratio) + known_points[(r2, s2)] * s_ratio
        prob = p_r1 * (1 - r_ratio) + p_r2 * r_ratio

        return max(0.0, min(1.0, prob))

    def evaluate_engagement(self, time, aa_boat, hostile):
        """
        Evaluates the tactical situation and executes a shot if conditions are met.
        Includes derivative analysis (slope) to fire only at a local probability maximum.

        Args:
            time (float): Current simulation time in seconds.
            aa_boat (USVPlatform): The intercepting vessel.
            hostile (HostileTarget): The tracked threat.

        Returns:
            bool: True if the target is destroyed, False otherwise.
        """
        # VARIABLE 1: Weapon Readiness
        is_ready = (self.magazine > 0) and ((time - self.last_shot_time) >= self.cooldown_duration)

        # VARIABLE 2: Current Probability of Hit (P_h)
        p_hit = self.calculate_hit_probability(aa_boat, hostile)

        # VARIABLE 3: Local Maximum Check (Slope Analysis)
        h_id = id(hostile)
        prev_p_hit = self.p_hit_history.get(h_id, 0.0)

        # Slope is negative if the current P_h is lower than the previous sweep's P_h
        is_local_max = (p_hit < prev_p_hit)

        self.p_hit_history[h_id] = p_hit

        # --- ENGAGEMENT LOGIC ---
        if is_ready and p_hit >= self.threshold:
            if is_local_max:
                # FIRE WEAPON
                self.magazine -= 1
                self.shots_fired += 1
                self.last_shot_time = time

                print("[{:.1f}s] AA Boat FIRED! (P_hit: {:.2f} | Ammo: {})".format(time, p_hit, self.magazine))

                # Determine Stochastic Outcome
                roll = random.random()
                if roll <= p_hit:
                    print("  -> IMPACT! Target Destroyed. (Roll: {:.2f} <= {:.2f})".format(roll, p_hit))
                    self.kills += 1
                    del self.p_hit_history[h_id]
                    return True
                else:
                    print("  -> MISS. (Roll: {:.2f} > {:.2f})".format(roll, p_hit))
                    return False
            else:
                print("[{:.1f}s] Holding Fire. P_hit ({:.2f}) is rising...".format(time, p_hit))

        return False

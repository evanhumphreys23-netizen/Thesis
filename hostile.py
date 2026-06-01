# hostile.py
"""
Adversary Kinematics and Behavior
-----------------------------------------------------
This module defines the hostile agent class and its tactical movement logic.

Key Features:
- Uses Artificial Potential Fields (APF) to actively pursue a target.
- Simulates realistic turning dynamics (limited yaw rate).

Context: Naval Postgraduate School - Thesis Research
"""

from __future__ import division, print_function
import math
import config


class HostileTarget(object):
    def __init__(self, start_x=None, start_y=None):
        self.x = start_x if start_x is not None else config.HOSTILE_SPAWN_X
        self.y = start_y if start_y is not None else config.HOSTILE_SPAWN_Y

        self.speed = config.HOSTILE_SPEED_MS

        dx = -1 * self.x
        dy = -1 * self.y
        self.psi = math.atan2(dy, dx)

        self.vx = 0.0
        self.vy = 0.0
        self.max_turn_rate = math.radians(config.HOSTILE_MAX_TURN_RATE_DEG)

        self.path_x = []
        self.path_y = []

        print("HOSTILE SPAWNED at ({:.1f}, {:.1f}) - ACTIVE PURSUIT MODE".format(self.x, self.y))

    @staticmethod
    def normalize_angle(angle):
        """
        Wraps angle to [-pi, pi] for shortest-path turn calculations.
        """
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

    def update(self, dt, target_usv=None):
        """
        Updates position using APF Pursuit Logic and kinematic constraints.

        Args:
            dt (float): Time step in seconds.
            target_usv (USVPlatform): The object to pursue (usually the Leader).
        """
        if target_usv:
            # --- APF GUIDANCE ---
            # 1. Calculate Attraction Vector (Vector to Target)
            dx = target_usv.x - self.x
            dy = target_usv.y - self.y

            # 2. Determine Desired Heading
            desired_psi = math.atan2(dy, dx)

            # 3. Apply Kinematic Turn Limit
            psi_err = self.normalize_angle(desired_psi - self.psi)

            # Clamp the turn rate to physical limits
            turn = max(-self.max_turn_rate * dt, min(self.max_turn_rate * dt, psi_err))
            self.psi += turn
            self.psi = self.normalize_angle(self.psi)

        # --- KINEMATICS ---
        # Update velocity vector based on new heading
        self.vx = self.speed * math.cos(self.psi)
        self.vy = self.speed * math.sin(self.psi)

        # Integrate Position (Euler Method)
        self.x += self.vx * dt
        self.y += self.vy * dt

        # Log history for post-processing
        self.path_x.append(self.x)
        self.path_y.append(self.y)

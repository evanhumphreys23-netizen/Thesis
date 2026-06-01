# cpa.py
"""
Target Motion Analysis (TMA) and Computational Geometry
-----------------------------------------------------
This module provides the mathematical backend for sensor analysis and threat
prediction. It estimates target trajectories from discrete sensor measurements
and solves for kinematic intercept solutions.

Core Subsystems:
- SensorTracker: Stateful discrete derivative filter for velocity estimation.
- CPA Calculation: Solves vector geometry for TCPA and RCPA.
- Sensor Fusion Intercept: Solves dynamic intercept points for Perimeter
  and Close-In defense regimes.

Context: Naval Postgraduate School - Thesis Research
"""

from __future__ import division
import config


class SensorTracker(object):
    """
    Maintains track history for targets to derive kinematic state estimates.
    Utilizes a finite difference method to estimate relative velocity
    from sequential polar position updates, mapping them to a Cartesian frame.
    """

    def __init__(self):
        # Registry of active tracks: {target_id: history_dict}
        self.tracks = {}

    def update(self, target_id, range_m, bearing_rad, time):
        """
        Updates track state, estimates relative velocity, and computes CPA metrics.

        Args:
            target_id (int): Unique identifier for the tracked object.
            range_m (float): Measured range to target in meters.
            bearing_rad (float): Measured bearing to target in radians.
            time (float): Current simulation time.

        Returns:
            tuple: (RCPA, BCPA, TCPA) or (None, None, None) on initialization.
        """
        # Transform Polar Sensor Data to Relative Cartesian Frame
        rx = range_m * math.cos(bearing_rad)
        ry = range_m * math.sin(bearing_rad)

        # History Check (Initialization Phase)
        if target_id not in self.tracks:
            self.tracks[target_id] = {
                'last_rx': rx,
                'last_ry': ry,
                'last_time': time
            }
            return None, None, None

        history = self.tracks[target_id]
        dt = time - history['last_time']

        # Reject duplicate or instantaneous updates to prevent division by zero
        if dt <= 0.0001:
            return None, None, None

        # Derive Relative Velocity (V_rel)
        dvx = (rx - history['last_rx']) / dt
        dvy = (ry - history['last_ry']) / dt

        # Update State Memory
        history['last_rx'] = rx
        history['last_ry'] = ry
        history['last_time'] = time
        history['dvx'] = dvx
        history['dvy'] = dvy

        # Compute CPA Metrics via Vector Calculus
        v_rel_sq = dvx ** 2 + dvy ** 2
        if v_rel_sq < 0.001:
            return range_m, bearing_rad, 0.0

        # Project time to minimum distance (TCPA)
        dot_prod = (rx * dvx) + (ry * dvy)
        tcpa = -dot_prod / v_rel_sq

        # Project spatial coordinates at TCPA to find Range at CPA (RCPA)
        rx_cpa = rx + (dvx * tcpa)
        ry_cpa = ry + (dvy * tcpa)
        rcpa = math.sqrt(rx_cpa ** 2 + ry_cpa ** 2)
        bcpa = math.atan2(ry_cpa, rx_cpa)

        return rcpa, bcpa, tcpa

    def get_track_state(self, target_id):
        """
        Retrieves the current relative position and estimated velocity of a track.

        Args:
            target_id (int): Unique identifier for the tracked object.

        Returns:
            tuple: (rx, ry, dvx, dvy) or None if track lacks velocity history.
        """
        history = self.tracks.get(target_id)
        if history and 'dvx' in history:
            return history['last_rx'], history['last_ry'], history['dvx'], history['dvy']
        return None


import math


def calculate_intercept_point(leader, track_state, los_radius, activation_dist, max_attack):
    """
    Calculates the spatial intercept geometry using predictive Target Motion Analysis (TMA).

    Args:
        leader (USVPlatform): The reference platform (HVU).
        track_state (tuple): (rx, ry, dvx, dvy) from the SensorTracker.
        los_radius (float): Maximum physical distance AA USV can travel from leader.
        activation_dist (float): Maximum radar tracking range (Sensor Bubble).
        max_attack (float): Maximum weapons release range of the hostile target.

    Returns:
        tuple: (ix, iy) global coordinates of the intercept point, or None.
    """
    if track_state is None:
        return None

    rx, ry, dvx, dvy = track_state
    curr_dist = math.sqrt(rx ** 2 + ry ** 2)

    # --- GATE 1: SENSOR HORIZON ---
    # Is the target within radar detection range?
    if curr_dist > activation_dist:
        return None

    # --- PREDICTIVE TMA: CALCULATE RCPA ---
    v_rel_sq = dvx ** 2 + dvy ** 2
    if v_rel_sq < 1e-6:
        tcpa = 0.0
    else:
        tcpa = -(rx * dvx + ry * dvy) / v_rel_sq

    # Prevent negative time (if CPA occurred in the past)
    tcpa = max(0.0, tcpa)

    rcpa_x = rx + dvx * tcpa
    rcpa_y = ry + dvy * tcpa
    rcpa = math.sqrt(rcpa_x ** 2 + rcpa_y ** 2)

    # --- GATE 2: THREAT VALIDATION ---
    # Will the target's trajectory ever bring it within weapons release range?
    if rcpa > max_attack:
        return None  # Target will safely bypass the flotilla. Do not break formation.

    # --- TACTICAL REGIME SELECTION ---
    if curr_dist > los_radius:
        # TACTICAL REGIME 1: PERIMETER DEFENSE (Threat is currently outside LOS Ring)
        # Project an intercept along the target's path, bounded by the LOS perimeter.
        safety_offset = 50.0
        effective_radius = max(los_radius - config.INTERCEPT_SAFETY_OFFSET, 1.0)

        a = dvx ** 2 + dvy ** 2
        b = 2 * (rx * dvx + ry * dvy)
        c = (rx ** 2 + ry ** 2) - effective_radius ** 2

        if a < 1e-6:
            return None

        disc = b ** 2 - 4 * a * c
        if disc < 0:
            return None
        else:
            sqrt_disc = math.sqrt(disc)
            t1 = (-b - sqrt_disc) / (2 * a)
            t2 = (-b + sqrt_disc) / (2 * a)

            target_t = None
            if t1 > 0:
                target_t = t1
            elif t2 > 0:
                target_t = t2

            if target_t is None:
                return None

            # Sensor Fusion: Convert to Global Coordinates
            hx = leader.x + rx
            hy = leader.y + ry

            lvx = leader.speed * math.cos(leader.psi)
            lvy = leader.speed * math.sin(leader.psi)
            hvx = dvx + lvx
            hvy = dvy + lvy

            ix = hx + hvx * target_t
            iy = hy + hvy * target_t

            return ix, iy

    else:
        # TACTICAL REGIME 2: CLOSE-IN DEFENSE (Target has penetrated LOS Ring)
        # Prioritize rapid closure by snapping intercept to the geometric midpoint.
        half_rx = rx / 2.0
        half_ry = ry / 2.0
        return leader.x + half_rx, leader.y + half_ry

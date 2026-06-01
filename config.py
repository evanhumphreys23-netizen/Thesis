# config.py
"""
Simulation Configuration and Constants
-----------------------------------------------------
This module defines the global parameters, physical constraints, and control
gains for the TRADES USV fleet simulation. It serves as the centralized
"tuning board" for vehicle dynamics, behavioral logic, and combat probability.

Architectural Design:
Variables are strictly compartmentalized based on their execution domain
(the primary module that calls them) to ensure modularity and ease of
experimental tuning during Monte Carlo batches.

Context: Naval Postgraduate School - Thesis Research
"""

import math

# =============================================================================
# UNIVERSAL CONVERSIONS & CONSTANTS
# =============================================================================
KNOTS_TO_MS = 0.514444  # Exact International Standard (1 NM = 1852m, 1 hr = 3600s)


def k2m(knots: float) -> float:
    """Helper function to convert velocities from Knots to Meters per Second."""
    return knots * KNOTS_TO_MS


# =============================================================================
# 1. GLOBAL SIMULATION ORCHESTRATION (main.py)
# =============================================================================
"""
These parameters govern the overarching spatial scenario, batch execution limits, 
and primary tactical geometry of the flotilla.
"""
DT = 0.02                                   # Integration time step [s]
SIM_DURATION = 600.0                        # Maximum simulation termination clock [s]
HOSTILE_REPULSION_ENABLED = True            # Master doctrinal toggle for fleet evasion

# Route Geometry
ROUTE_WAYPOINTS = [(0, 0), (2000, 0), (2500, 500)]

# Flotilla Geometric Stationing (x, y offsets relative to Leader)
FORMATION_OFFSET_F1 = (-60, 100)            # Port standard follower
FORMATION_OFFSET_F2 = (-60, -100)           # Starboard standard follower
FORMATION_OFFSET_AA = (-120, 0)             # Rearguard Anti-Air platform

# Threat Initialization
HOSTILE_SPAWN_RADIUS = 3000.0               # Radial distance for dynamic spawning [m]


# =============================================================================
# 2. PLATFORM KINEMATICS & APF GUIDANCE (usv_model.py)
# =============================================================================
"""
These parameters dictate the physical mobility constraints, PD control gains, 
and Artificial Potential Field (APF) behavioral limits for all USV platforms.
"""
# --- Discrete Velocity Thresholds ---
IDLE_SPEED = k2m(4.0)                       # Minimal kinematic floor [m/s]
SLOW_SPEED = k2m(12.0)                      # Reduced transit speed [m/s]
BASE_SPEED = k2m(16.0)                      # Standard transit speed [m/s]
TRANSIT_SPEED = k2m(16.0)                   # Redundant transit reference [m/s]
STATION_SPEED = k2m(20.0)                   # Station-regain catch-up speed [m/s]
SPRINT_SPEED = k2m(30.0)                    # Maximum physical platform speed [m/s]

# --- Actuator Kinematics (First-Order Lag & Limits) ---
ENGINE_TAU = 1.43                           # Longitudinal engine inertia constant [-]
RUDDER_TAU = 0.59                           # Rotational steering inertia constant [-]
MAX_ROT_DEG = 20.0                          # Maximum rotational velocity limit [deg/s]
MAX_ROT_RAD = math.radians(MAX_ROT_DEG)     # Maximum rotational velocity limit [rad/s]
ACCEPTANCE_RADIUS = 10.0                    # Waypoint arrival threshold [m]

# --- Inner-Loop Controller Gains ---
K_HEAD_P = 0.25                             # Lateral heading Proportional gain
K_HEAD_D = 0.40                             # Lateral heading Derivative gain
K_SURGE_P = 0.34                            # Longitudinal surge Proportional gain
K_SURGE_D = 0.43                            # Longitudinal surge Derivative gain
K_ALIGN = 1.80                              # Flock alignment vector gain
ALIGN_DECAY = 0.40                          # Flock alignment spatial decay coefficient

# --- Outer-Loop APF Guidance Dynamics ---
APF_T_RAMP = 5.0                            # Initial 5-second smoothing ramp-up [-]
APF_SPRING_K = 0.1                          # Elastic tether constant for evasion recovery [-]
APF_MAX_ATTRACT_MULTIPLIER = 5.0            # Saturation limit: max attraction vector scaling
APF_MAX_REPULSE_MULTIPLIER = 20.0           # Saturation limit: max repulsion vector scaling

# APF Attraction Weights (Goal-Seeking)
APF_LEADER_GAIN = 1.0                       # Primary route attraction weight
APF_FOLLOWER_GAIN = 1.71                    # Station-keeping attraction weight
AA_INTERCEPT_GAIN = 15.0                    # Defensive intercept point attraction weight
AA_FORMATION_GAIN = 1.0                     # AA fallback station-keeping weight

# APF Repulsion Weights (Collision & Evasion)
APF_FLEET_REPULSION_GAIN = 20.0             # Intra-flotilla collision avoidance scale
APF_FLEET_REPULSION_DIST = 25.0             # Intra-flotilla activation threshold [m]

APF_HOSTILE_REPULSION_GAIN = 75.0           # Threat evasion aggressive scaling
APF_HOSTILE_REPULSION_DIST = 1500.0         # Threat evasion activation threshold [m]

APF_OBSTACLE_REPULSION_GAIN = 20.0          # Environmental collision avoidance scale
APF_OBSTACLE_REPULSION_DIST = 500.0         # Environmental activation threshold [m]

# --- Sigmoid High-Speed Activation Variables ---
SIGMOID_OVERFLOW_CLAMP = 50.0               # Mathematical boundary for exponent bounds
AA_SIGMOID_SHIFT = 75.0                     # Spatial inflection point for intercept braking
AA_SIGMOID_K = 0.1                          # Steepness of deceleration curve
AA_MIN_ENGAGE_SPEED = SLOW_SPEED            # Kinematic floor required during firing sequence


# =============================================================================
# 3. SENSOR GEOMETRY & TARGET MOTION ANALYSIS (cpa.py)
# =============================================================================
"""
Defines the organic sensor capabilities of the flotilla and the tactical safety
margins used when calculating intercept vectors.
"""
LOS_RANGE = 1000.0                          # Primary visual/radar horizon limit [m]
INTERCEPT_ACTIVATION_DIST = 1500.0          # Radar track initiation threshold [m]
SENSOR_SWEEP_PERIOD = 0.1                   # Sensor update integration period [s]
INTERCEPT_SAFETY_OFFSET = 50.0              # Defensive stand-off buffer from LOS perimeter [m]


# =============================================================================
# 4. ADVERSARY KINEMATICS & THREAT PROFILE (hostile.py)
# =============================================================================
"""
Parameters defining the physical capabilities and default initialization 
of the hostile aerial or surface agent.
"""
HOSTILE_SPAWN_X = 5000.0                    # Default spawn Cartesian X [m]
HOSTILE_SPAWN_Y = 3000.0                    # Default spawn Cartesian Y [m]

HOSTILE_SPEED_KTS = 120.0                   # Nominal threat approach speed [kts]
HOSTILE_SPEED_MS = k2m(HOSTILE_SPEED_KTS)   # Converted threat approach speed [m/s]
HOSTILE_MAX_TURN_RATE_DEG = 15.0            # Aerodynamic/hydrodynamic turn limit [deg/s]


# =============================================================================
# 5. STOCHASTIC COMBAT MODELING (combat.py)
# =============================================================================
"""
Dictates the weapons envelope (WEZ), Rules of Engagement (ROE), and the 
bilinear Probability of Hit (P_h) surfaces utilized during Monte Carlo rolls.
"""
TARGET_MAX_RELEASE = 3000.0                 # Absolute physical limit of hostile effectors [m]
TARGET_WEZ = 1500.0                         # Effective Hostile Weapons Engagement Zone [m]
WEZ_FOV_DEG = 75.0                          # Hostile effector targeting cone angle [deg]
WEZ_FOV_RAD = math.radians(WEZ_FOV_DEG)     # Target cone angle converted to radians [rad]

AA_WEZ = 2000.0                             # Maximum range of AA defensive interceptors [m]
AA_MAG = 2.0                                # Total intercepts available per AA platform [-]
AA_CLDWN = 2.0                              # Fire-control reset period between shots [s]
AA_SHOOT_THRESH = 0.5                       # Minimum P_h threshold required to authorize launch

# --- P_h Surface Interpolation Matrix ---
# Defines the discrete range bands (Percentages of max WEZ)
PH_RANGE_INNER_PCT = 0.1
PH_RANGE_MID_PCT = 0.5
PH_RANGE_OUTER_PCT = 1.0

# Probability of Hit arrays corresponding to platform speed:
# [IDLE (4kts), SLOW (12kts), TRANSIT (16kts), STATION (20kts), SPRINT (30kts)]
PH_SURFACE_INNER = [0.70, 0.65, 0.55, 0.45, 0.35]
PH_SURFACE_MID = [0.60, 0.50, 0.40, 0.30, 0.20]
PH_SURFACE_OUTER = [0.50, 0.30, 0.20, 0.10, 0.00]


# =============================================================================
# 6. LOGISTICS & HYDRODYNAMIC FUEL MODELING (logistics.py)
# =============================================================================
"""
Derives continuous instantaneous fuel flow rates (kg/s) based on specific 
hydrodynamic regimes and manufacturer truth data for the Saronic Corsair platform.
"""
# --- Truth Data Anchors (From Manufacturer Correspondence) ---
USV_FUEL_CAPACITY_GAL = 160.0               # Standard tank capacity [gal]
USV_MAX_RANGE_NM = 1000.0                   # Advertised maximum range [nm]
USV_CRUISE_SPEED_KTS = 22.0                 # Advertised optimal cruise speed [kts]
IDLE_BURN_RATE_LHR = 3.94                   # Verified static idle consumption [L/hr]

# --- Derived Fuel Capacity Constants ---
LITERS_PER_GAL = 3.78541
DIESEL_DENSITY_KG_L = 0.84
FUEL_CAPACITY_L = USV_FUEL_CAPACITY_GAL * LITERS_PER_GAL

# --- Node 1: Cruise (Truth Data Baseline) ---
# Efficiency = 1000 nm / 605.6 L = ~1.65 nm/L
EFFICIENCY_CRUISE_NML = USV_MAX_RANGE_NM / FUEL_CAPACITY_L
CRUISE_BURN_RATE_LHR = USV_CRUISE_SPEED_KTS / EFFICIENCY_CRUISE_NML

# --- Node 2: Semi-Displacement Half Plane (24% Efficiency Drop) ---
HALF_PLANE_SPEED_KTS = 16.0
EFFICIENCY_HUMP_NML = EFFICIENCY_CRUISE_NML * (1.0 - 0.24)
HALF_PLANE_BURN_RATE_LHR = HALF_PLANE_SPEED_KTS / EFFICIENCY_HUMP_NML

# --- Node 3: Planing Sprint (15% Efficiency Drop) ---
SPRINT_SPEED_KTS = 30.0
EFFICIENCY_SPRINT_NML = EFFICIENCY_CRUISE_NML * (1.0 - 0.15)
SPRINT_BURN_RATE_LHR = SPRINT_SPEED_KTS / EFFICIENCY_SPRINT_NML


# --- Conversion to Simulation Kinematics (kg/s) ---
def lhr_to_kgs(lhr: float) -> float:
    """Helper to convert Liters/Hour to continuous mass flow (kg/s)."""
    return (lhr * DIESEL_DENSITY_KG_L) / 3600.0


# Regime Speed Thresholds (m/s)
HUMP_SPEED_MS = k2m(HALF_PLANE_SPEED_KTS)
CRUISE_SPEED_MS = k2m(USV_CRUISE_SPEED_KTS)
SPRINT_SPEED_MS = k2m(SPRINT_SPEED_KTS)

# Instantaneous flow rates (kg/s) required for integration
BURN_KGS_IDLE = lhr_to_kgs(IDLE_BURN_RATE_LHR)
BURN_KGS_HALF_PLANE = lhr_to_kgs(HALF_PLANE_BURN_RATE_LHR)
BURN_KGS_CRUISE = lhr_to_kgs(CRUISE_BURN_RATE_LHR)
BURN_KGS_SPRINT = lhr_to_kgs(SPRINT_BURN_RATE_LHR)

#!/usr/bin/env python3
# main.py
"""
Unmanned Surface Vehicle (USV) Fleet Simulation Driver
-----------------------------------------------------
This is the main execution script that orchestrates the simulation.

Key Features:
- Interactive Batch Manager: Prompts for Scenario, Angle, and Iterations.
- Monte Carlo Capability: Runs iterative stochastic sweeps to build
  statistical confidence in P_h rolls.
- Smart Determinism: Automatically cancels Monte Carlo iterations for
  non-shooting scenarios to save compute time.
- Dynamic File Nomenclature: Generates sortable outputs (e.g., E2_090_Run17.csv).

Dependencies:
    - matplotlib, math, sys, random (Standard Libraries), importlib
    - config, cpa, movie, usv_model, logger, hostile, combat, logistics (Internal Modules)

Context: Naval Postgraduate School - Thesis Research
"""

from __future__ import print_function, division
import math
import importlib

# --- INTERNAL MODULE IMPORTS ---
import config
import cpa
import movie
from usv_model import USVPlatform
from logger import DataLogger
from hostile import HostileTarget
from combat import CombatController
import logistics

# --- POST RUN ANALYTICS AND PLOTS ---
import post_analysis
import interactive_viewer

# ==========================================
# SIMULATION TOGGLES
# ==========================================
ENABLE_ANIMATION = False
# ==========================================


def normalize_angle(angle):
    """Normalizes a given angle to the interval (-pi, pi]."""
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def get_user_inputs():
    """Handles the terminal prompt logic for the Design of Experiments."""
    print("======================================================")
    print("USV FLEET SIMULATION - DESIGN OF EXPERIMENTS MANAGER")
    print("======================================================")

    # 1. Scenario Selection
    scen_input = input("1. Enter Scenario ID (B1, B2, E1, E2, E3, E4) or 'ALL': ").strip().upper()

    if scen_input == 'ALL':
        scenarios_to_run = ['B1', 'B2', 'E1', 'E2', 'E3', 'E4']
    elif scen_input in ['B1', 'B2', 'E1', 'E2', 'E3', 'E4']:
        scenarios_to_run = [scen_input]
    else:
        print("   Invalid input. Defaulting to B1.")
        scenarios_to_run = ['B1']

    # 2. Angle Selection
    ang_input = input("2. Enter Helo starting angle (0-359) or 'ALL' (for 30-deg sweeps): ").strip().upper()

    if ang_input == 'ALL':
        angles_to_run = list(range(0, 360, 30))
    else:
        try:
            angles_to_run = [int(ang_input) % 360]
        except ValueError:
            print("   Invalid input. Defaulting to 0 degrees.")
            angles_to_run = [0]

    # 3. Monte Carlo Selection
    mc_input = input("3. Run Monte Carlo mode? (20 runs per setup for P_h stats) [Y/N]: ").strip().upper()

    requested_runs = 20 if mc_input == 'Y' else 1

    global run_mc, generate_plots

    run_mc = (mc_input == 'Y')

    generate_plots = False
    if not run_mc:
        plot_input = input("4a. Generate post-run tuning plots? (Y/N): ").strip().upper()
        generate_plots = (plot_input == 'Y')

    # 4. Simulation Visual (Conditional Safeguard)
    global ENABLE_ANIMATION  # Ensure this modifies the global variable

    if requested_runs == 1:
        vis_input = input("4b. Generate visual animation for this run? [Y/N]: ").strip().upper()
        ENABLE_ANIMATION = True if vis_input == 'Y' else False
    else:
        print(
            "   -> [System Note] Animations automatically disabled during Monte Carlo "
            "batch processing to save compute time.")
        ENABLE_ANIMATION = False

    return scenarios_to_run, angles_to_run, requested_runs,


def main():
    """Main Execution Routine with Nested DOE Loops."""
    scenarios_to_run, angles_to_run, requested_runs,  = get_user_inputs()

    # Define Route: Zig-zag moving East
    waypoints = config.ROUTE_WAYPOINTS
    total_simulations = 0

    # --- LEVEL 1: SCENARIO LOOP ---
    for scenario_id in scenarios_to_run:
        # Reload starting parameters from config.py to prevent scenario spillage
        importlib.reload(config)

        # Map Control Variables for this scenario
        aa_role = 'aa_boat' if scenario_id in ['B2', 'E1', 'E2', 'E3'] else 'follower'
        repulsion_enabled = True if scenario_id in ['E2', 'E3', 'E4'] else False
        aa_intercept = True if scenario_id in ['E1', 'E3'] else False
        aa_can_shoot = True if scenario_id in ['B2', 'E1', 'E2', 'E3'] else False

        config.HOSTILE_REPULSION_ENABLED = repulsion_enabled

        # Smart Determinism Override
        if not aa_can_shoot and requested_runs > 1:
            print("\n*** NOTE: Scenario {} has no weapons firing. Overriding Monte Carlo to 1 run. ***".
                  format(scenario_id))
            num_runs = 1
        else:
            num_runs = requested_runs

        # --- LEVEL 2: ANGLE LOOP ---
        for angle in angles_to_run:

            # --- LEVEL 3: MONTE CARLO ITERATION LOOP ---
            for run_id in range(1, num_runs + 1):
                total_simulations += 1

                print("\n" + "=" * 65)
                print(">>> EXECUTING: SCENARIO {} | ANGLE {:03d} | RUN {}/{}".format(
                    scenario_id, angle, run_id, num_runs))
                print("=" * 65)

                # 1. DYNAMIC FILE NAMING
                if aa_can_shoot:
                    csv_filename = "{}_{:03d}_Run{:02d}.csv".format(scenario_id, angle, run_id)
                    movie_filename = "{}_{:03d}_Run{:02d}.html".format(scenario_id, angle, run_id)
                else:
                    csv_filename = "{}_{:03d}.csv".format(scenario_id, angle)
                    movie_filename = "{}_{:03d}.html".format(scenario_id, angle)

                # 2. ISOLATED STATE INITIALIZATION
                logger = DataLogger(filename=csv_filename)
                combat_sys = CombatController()
                if not aa_can_shoot:
                    combat_sys.magazine = 0

                else:
                    combat_sys.magazine = config.AA_MAG

                # Instantiate Fleet Agents
                leader = USVPlatform(1, 0, 0, role='leader')

                f1 = USVPlatform(2, -100, 100, role='follower')
                f1.leader_ref = leader
                f1.set_formation_offset(*config.FORMATION_OFFSET_F1)

                f2 = USVPlatform(3, -100, -100, role='follower')
                f2.leader_ref = leader
                f2.set_formation_offset(*config.FORMATION_OFFSET_F2)

                aa = USVPlatform(4, -150, 0, role=aa_role)
                aa.leader_ref = leader
                aa.set_formation_offset(*config.FORMATION_OFFSET_AA)

                fleet = [leader, f1, f2, aa]

                # Instantiate Adversary at Specific Angle
                rad = math.radians(angle)
                start_hx = config.HOSTILE_SPAWN_RADIUS * math.cos(rad)
                start_hy = config.HOSTILE_SPAWN_RADIUS * math.sin(rad)

                h = HostileTarget(start_x=start_hx, start_y=start_hy)
                h.psi = math.atan2(-start_hy, -start_hx)  # Hot-Start Heading

                hostiles = [h]
                all_hostiles_spawned = [h]

                # State Persistence Variables
                steps = int(config.SIM_DURATION / config.DT)
                primary_tcpa, primary_rcpa, primary_bcpa = 0.0, 999.0, 0.0
                intercept_log = {'sim_time': [], 'tcpa': [], 'ix': [], 'iy': []}
                current_intercept_pt = None
                tracker = cpa.SensorTracker()

                exposure_times = {usv.id: 0.0 for usv in fleet}
                fuel_burned = {usv.id: 0.0 for usv in fleet}
                total_transit_time = None

                # WARM START INITIALIZATION
                target_wp = waypoints[1]
                dx_w = target_wp[0] - 0.0
                dy_w = target_wp[1] - 0.0
                initial_heading = math.atan2(dy_w, dx_w)

                for usv in fleet:
                    usv.psi = initial_heading
                    usv.speed = config.BASE_SPEED
                    usv.prev_psi_err = 0.0

                sweep_interval = max(1, int(config.SENSOR_SWEEP_PERIOD / config.DT))

                max_run_ph = 0.0

                # --- 3. SIMULATION TIME LOOP ---
                for t in range(steps):
                    time = t * config.DT

                    shot_fired_this_step = 0
                    target_hit_this_step = 0
                    # --- PHASE A: ANALYSIS (Sensor Domain) ---
                    if t % sweep_interval == 0:
                        for i in range(len(hostiles) - 1, -1, -1):
                            h = hostiles[i]
                            h_uid = id(h)

                            dx = h.x - fleet[0].x
                            dy = h.y - fleet[0].y
                            measured_range = math.sqrt(dx ** 2 + dy ** 2)
                            measured_bearing = math.atan2(dy, dx)

                            rcpa, bcpa, tcpa = tracker.update(h_uid, measured_range, measured_bearing, time)

                            if i == 0:
                                if rcpa is not None:
                                    primary_rcpa = rcpa
                                    primary_bcpa = bcpa
                                    primary_tcpa = tcpa
                                else:
                                    primary_rcpa = measured_range
                                    primary_bcpa = measured_bearing
                                    primary_tcpa = 0.0

                            track_state = tracker.get_track_state(h_uid)
                            if track_state is not None:

                                # SCENARIO MANAGER TOGGLE: Intercept Mode
                                if aa_intercept:
                                    current_intercept_pt = cpa.calculate_intercept_point(
                                        fleet[0], track_state, config.LOS_RANGE,
                                        config.INTERCEPT_ACTIVATION_DIST, config.TARGET_MAX_RELEASE
                                    )
                                else:
                                    current_intercept_pt = None

                                if current_intercept_pt and i == 0:
                                    intercept_log['sim_time'].append(time)
                                    intercept_log['tcpa'].append(primary_tcpa)
                                    intercept_log['ix'].append(current_intercept_pt[0])
                                    intercept_log['iy'].append(current_intercept_pt[1])

                                # SCENARIO MANAGER TOGGLE: Weapons Release
                                if aa_can_shoot:
                                    shots_before = combat_sys.shots_fired
                                    kills_before = combat_sys.kills
                                    target_destroyed = combat_sys.evaluate_engagement(time, aa, h)

                                    if combat_sys.shots_fired > shots_before:
                                        shot_fired_this_step = 1
                                    if combat_sys.kills > kills_before:
                                        target_hit_this_step = 1

                                    if target_destroyed:
                                        hostiles.pop(i)
                                        current_intercept_pt = None
                                        print("[{:.1f}s] Hostile removed from simulation.".format(time))

                    # --- PHASE B: PHYSICS & CONTROL (Time Domain) ---
                    for usv in fleet:
                        usv.compute_control(
                            waypoints, time,
                            hostiles=hostiles,
                            intercept_pt=current_intercept_pt,
                            fleet=fleet
                        )
                        usv.update(config.DT)

                        burn_rate = logistics.calculate_burn_rate(usv.speed)
                        fuel_burned[usv.id] += burn_rate * config.DT

                    for h in hostiles:
                        h.update(config.DT, target_usv=fleet[0])

                    for usv in fleet:
                        is_exposed = False
                        for h in hostiles:
                            dist_to_threat = math.sqrt((usv.x - h.x) ** 2 + (usv.y - h.y) ** 2)

                            if dist_to_threat <= config.TARGET_WEZ:

                                abs_bearing_to_usv = math.atan2(usv.y - h.y, usv.x - h.x)
                                rel_bearing = normalize_angle(abs_bearing_to_usv - h.psi)

                                # Check if the relative bearing is within +/- 75 degrees
                                if abs(rel_bearing) <= config.WEZ_FOV_RAD:
                                    # USV is actively being tracked/painted by the hostile
                                    exposure_times[usv.id] += config.DT

                    # --- PHASE C: TELEMETRY & LOGGING ---
                    current_aa_ph = 0.0
                    current_aa_dist = 0.0
                    current_aa_speed = aa.speed

                    if len(hostiles) > 0:
                        primary_h = hostiles[0]
                        current_aa_ph = combat_sys.calculate_hit_probability(aa, primary_h)
                        current_aa_dist = math.sqrt((primary_h.x - aa.x) ** 2 + (primary_h.y - aa.y) ** 2)

                        if current_aa_ph > max_run_ph:
                            max_run_ph = current_aa_ph

                    for usv in fleet:

                        row_shot = shot_fired_this_step if usv.role == 'aa_boat' else 0
                        row_hit = target_hit_this_step if usv.role == 'aa_boat' else 0

                        logger.log_step(
                            time, usv, usv.current_surge_err, usv.current_xte,
                            psi_err=usv.current_psi_err, fx_mag=usv.x_force_mag,
                            fy_mag=usv.y_force_mag, force_mag=usv.total_force_mag,
                            f_attract=usv.raw_f_attract,
                            f_rep_fleet=usv.raw_f_rep_fleet,
                            f_rep_hostile=usv.raw_f_rep_hostile,
                            tcpa=primary_tcpa, rcpa=primary_rcpa, bcpa=primary_bcpa,
                            exposure_time=exposure_times[usv.id],
                            aa_ph=current_aa_ph, aa_dist=current_aa_dist, aa_speed=current_aa_speed,
                            fuel_burn=fuel_burned[usv.id], aa_shot_fired=row_shot,
                            aa_target_hit=row_hit
                        )

                    # TERMINATION CONDITION
                    if leader.finished:
                        if total_transit_time is None:
                            total_transit_time = time
                        print(">>> Mission Complete. Leader reached final waypoint. Stopping simulation at t={:.2f}s.".
                              format(time))
                        break

                # --- 4. POST-RUN METRICS & SAVE ---
                print("\n--- COMBAT SUMMARY ---")
                if aa_can_shoot:
                    print("Shots Fired: {}".format(combat_sys.shots_fired))
                    print("Kills: {}".format(combat_sys.kills))
                    print("Max Hit probability: {}".format(max_run_ph))
                else:
                    print("{} is a non-firing simulation.".format(scenario_id))
                if total_transit_time is not None:
                    print("Total HVU Transit Time: {:.2f} seconds".format(total_transit_time))
                else:
                    print("Total HVU Transit Time: Mission failed (Timeout).")

                # Save CSV Data
                logger.save_to_file()

                # Generate Animation
                if ENABLE_ANIMATION:
                    print("Generating animation...")
                    movie.create_animation(logger.data, waypoints, all_hostiles_spawned, intercept_log,
                                           filename=movie_filename)
                if not run_mc and generate_plots:
                    print("Generating post-run tuning plots...")
                    post_analysis.generate_plots(logger.data, logger.header)
                    print("Launching Interactive Eagle Eye Scrubber...")
                    interactive_viewer.launch_scrubber(
                        logger_data=logger.data,
                        header=logger.header,
                        waypoints=waypoints,
                        hostiles=all_hostiles_spawned,
                        intercept_log=intercept_log,  # Pass your intercept log list here!
                        wez_radius=config.TARGET_WEZ,
                        wez_fov=config.WEZ_FOV_DEG,
                        usv_wez=config.AA_WEZ,
                        usv_los=config.LOS_RANGE,
                        activation_wez=config.INTERCEPT_ACTIVATION_DIST,
                        is_shooting_scenario=aa_can_shoot
                    )

    print("\n" + "*" * 65)
    print("ALL REQUESTED SIMULATIONS ({}) COMPLETED SUCCESSFULLY.".format(total_simulations))
    print("*" * 65)


if __name__ == "__main__":
    main()

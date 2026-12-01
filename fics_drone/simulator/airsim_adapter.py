"""The one place this codebase talks to AirSim, and the one place NED
(negative-up) gets converted to/from plain positive-up altitude.

ground_z is recorded once, at connect_and_takeoff() time, from wherever the
drone happens to be - so it must only ever be called once per real physical
takeoff. The caller (main.py) is responsible for that: connect_and_takeoff()
once per session, then execute() as many plans as needed without re-taking
off, landing only when the user actually says stop. Calling
connect_and_takeoff() again while still airborne would treat the current
altitude as ground level, and a later land() would disarm mid-air.
"""

import math
import os
import queue
import threading
import time

from ..control.navigation import (
    DEFAULT_HEIGHT, GROUND_SETTLE_DRIFT_M, GROUND_SETTLE_POLL_S, GROUND_SETTLE_SPEED_MPS,
    GROUND_SETTLE_TIMEOUT_S, GROUND_SETTLE_WINDOW_S, LAND_END_TOLERANCE_M, LAND_FAST_ABOVE, LAND_PROBE_DEPTH_M,
    LAND_PROBE_SPEED_MPS, LAND_PROBE_TIMEOUT_S, LAND_TOUCHDOWN_HEIGHT_M, LAND_FAST_SPEED, LAND_SETTLE_SECS,
    LAND_SLOW_SPEED, MOVE_SPEED,
)
from ..core.enums import ActionType
from ..core.interfaces import VehicleAdapter

# AirSim's Python client (msgpack-rpc over Tornado) has a known concurrency bug:
# concurrent RPC calls against the SAME client instance from more than one
# thread can corrupt Tornado's own write buffer ("BufferError: Existing
# exports of data: object cannot be re-sized", or the same fault surfacing
# inside Tornado's own IOLoop callback thread). This repo already gives each
# vehicle its own client instance, but two separate threads still touch any
# one drone's client concurrently: that drone's own flight thread (moving it,
# polling its own arrival) AND the telemetry recorder thread (polling every
# drone's position on its own timer). That overlap is the actual race.
#
# First attempt used ONE lock shared across all 4 drones - that stopped the
# crash but wrecked responsiveness: every drone's poll loop now queued behind
# the other three's RPC round-trips on every single check, so a drone could
# sit well within its arrival tolerance for the full 30s skill timeout without
# ever getting a fast-enough speed reading to confirm it had settled. The
# actual conflict was never cross-drone - each drone's own client is only
# ever touched by ITS OWN flight thread plus the recorder thread, never by
# another drone's thread. A lock PER ADAPTER (see __init__) protects exactly
# that real overlap, with zero unrelated contention between drones.

# moveToPositionAsync()'s own timeout_sec parameter defaults to 3e38 - effectively
# unbounded - unless passed explicitly, which nothing here did. A live multi-drone
# run hung for over an hour: 3 of 4 drones landed fine, the 4th never returned,
# because all 4 land at the same tight spawn cluster and the last one back can find
# the landing zone already occupied by a parked drone. If noclip wasn't active, that
# collision means the move server-side NEVER reports completion, so an unbounded
# .join() blocks forever - no code-level logic can recover from that, only a real
# server-side timeout can. takeoffAsync/landAsync already default to sane timeouts
# (20s/60s); every moveToPositionAsync call below now gets one too.
MOVE_TIMEOUT_S = 30.0  # matches the skill-level timeout in control/navigation.py

# Even with the above fix, a live run still hung the same way - 3 drones landed, the 4th
# never returned. That proves the freeze isn't inside a move/land command at all: it's in
# getMultirotorState(), a PLAIN synchronous call AirSim's own API gives no timeout_sec
# parameter for at all. If that call itself never returns - the connection silently
# stalling, not the flight controller - the 30s skill-level timeout in control/skills.py
# never gets a chance to fire, because the polling loop is stuck INSIDE the call it's
# supposed to be timing, not at the point where it checks the clock.
RPC_READ_TIMEOUT_S = 10.0

# Found live (2026-11-02): moveToPositionAsync does not start at all for a short hop. From a hover, moves of
# 2 m and 3 m sat still for the whole 20 s timeout; 5 m and 8 m arrived in about 7 s. A short move is what
# the guardian's steer-out out of a nearby zone edge asks for, so a short hop is sent as a gentle velocity
# command toward the target instead. The skill loop already calls start_hover() once the drone is within
# its tolerance, so the velocity command only has to start the motion.
SHORT_MOVE_M = 4.5
FACE_MIN_SPEED_MPS = 0.6   # with AIRSIM_FACE_HEADING=1 the aircraft turns to its direction of flight only when it moves faster than this
VELOCITY_HOLD_S = 0.6   # a velocity command lapses (the aircraft hovers) this long after the last refresh, so a stalled
                        # caller leaves it stopping, not flying on
SHORT_MOVE_SPEED_MPS = 1.0   # 2.0 left the drone creeping 1.0-1.3 m after arrival, enough to fail a 1 m hold; 1.0 creeps 0.5-0.6 m


def _with_timeout(fn, timeout_s: float):
    """Runs fn() in a background thread and gives up after timeout_s. Python
    cannot cancel an arbitrary blocking call, so a genuinely stuck call leaks
    its thread (daemon=True, so it won't block process exit) - but the
    caller gets control back instead of hanging forever, which is what
    actually matters here. Known residual risk: if that orphaned call ever
    does complete later, it touches self.client without the lock a NEW call
    would be holding by then - accepted as better than the alternative
    (hanging forever, every time, with no way out) for what should be a
    rare failure path, not normal operation."""
    result_q = queue.Queue(maxsize=1)

    def run():
        try:
            result_q.put(("ok", fn()))
        except Exception as e:
            result_q.put(("error", e))

    threading.Thread(target=run, daemon=True).start()
    try:
        status, value = result_q.get(timeout=timeout_s)
    except queue.Empty:
        raise TimeoutError(f"AirSim RPC call did not return within {timeout_s}s")
    if status == "error":
        raise value
    return value

# world-frame (x, y) unit direction per strafe action - heading is held fixed,
# the drone strafes rather than turning to face its travel direction.
_DIRECTIONS = {
    ActionType.FLY_FORWARD.value: (1.0, 0.0),
    ActionType.FLY_BACKWARD.value: (-1.0, 0.0),
    ActionType.FLY_LEFT.value: (0.0, -1.0),
    ActionType.FLY_RIGHT.value: (0.0, 1.0),
}


class AirSimVehicleAdapter(VehicleAdapter):
    def __init__(self, vehicle_name="Drone1"):
        import airsim  # lazy import, only needed when actually flying
        self._airsim = airsim
        self.vehicle_name = vehicle_name
        self.client = airsim.MultirotorClient()
        self.client.confirmConnection()
        self.client.enableApiControl(True, vehicle_name)
        self.client.armDisarm(True, vehicle_name)
        self._ground_ned = None  # set on connect_and_takeoff()
        self.landing_note = None  # why the last land() did not disarm, if it did not
        self._lock = threading.Lock()  # protects THIS drone's client from its own
        # flight thread racing the telemetry recorder thread - see module docstring

    # --- the one NED boundary ---

    def _to_ned(self, height_above_ground: float) -> float:
        return self._ground_ned - height_above_ground

    def _from_ned(self, z_ned: float) -> float:
        return self._ground_ned - z_ned

    def _get_position_ned(self):
        """The one place getMultirotorState() is called for a raw position -
        locked, and shared by every caller below, so get_position() no longer
        makes two separate RPC round-trips (get_xy() + get_height()) for what
        is one state read. Watchdog-timed - see RPC_READ_TIMEOUT_S above."""
        with self._lock:
            return _with_timeout(
                lambda: self.client.getMultirotorState(self.vehicle_name).kinematics_estimated.position,
                RPC_READ_TIMEOUT_S)

    def get_height(self) -> float:
        return self._from_ned(self._get_position_ned().z_val)

    def get_xy(self):
        pos = self._get_position_ned()
        return pos.x_val, pos.y_val

    # --- lifecycle ---

    def _wait_until_settled(self, sleep=time.sleep, clock=time.monotonic) -> float:
        """Block until the drone has been still (low speed, vertical position steady)
        for GROUND_SETTLE_WINDOW_S and return that NED z. Raises TimeoutError if it never
        settles, so take-off fails cleanly instead of recording a ground that is wrong."""
        deadline = clock() + GROUND_SETTLE_TIMEOUT_S
        streak_start = None
        streak_z = None
        while clock() < deadline:
            z = self._get_position_ned().z_val
            if self.get_speed() < GROUND_SETTLE_SPEED_MPS:
                if streak_start is None or abs(z - streak_z) > GROUND_SETTLE_DRIFT_M:
                    streak_start, streak_z = clock(), z
                elif clock() - streak_start >= GROUND_SETTLE_WINDOW_S:
                    return z
            else:
                streak_start = None
            sleep(GROUND_SETTLE_POLL_S)
        raise TimeoutError(f"{self.vehicle_name} never settled within {GROUND_SETTLE_TIMEOUT_S}s, "
                           "so ground_z was not recorded")

    def connect_and_takeoff(self):
        self._ground_ned = self._wait_until_settled()  # recorded here - see the module docstring
        with self._lock:
            self.client.takeoffAsync(vehicle_name=self.vehicle_name, timeout_sec=20).join()
        self.set_height(DEFAULT_HEIGHT)  # locks internally

    # --- non-blocking primitives, for skills.py's polling loops ---

    def get_position(self):
        pos = self._get_position_ned()
        return (pos.x_val, pos.y_val, self._from_ned(pos.z_val))

    def get_speed(self):
        with self._lock:
            v = _with_timeout(
                lambda: self.client.getMultirotorState(self.vehicle_name).kinematics_estimated.linear_velocity,
                RPC_READ_TIMEOUT_S)
        return (v.x_val ** 2 + v.y_val ** 2 + v.z_val ** 2) ** 0.5

    def start_move_to(self, x, y, z):
        ned_z = self._to_ned(z)
        pos = self._get_position_ned()
        dx, dy, dz = x - pos.x_val, y - pos.y_val, ned_z - pos.z_val
        dist = (dx * dx + dy * dy + dz * dz) ** 0.5
        if 0.0 < dist < SHORT_MOVE_M:
            k = SHORT_MOVE_SPEED_MPS / dist
            with self._lock:
                self.client.moveByVelocityAsync(
                    dx * k, dy * k, dz * k, dist / SHORT_MOVE_SPEED_MPS + 2.0, vehicle_name=self.vehicle_name,
                )
            return
        with self._lock:
            self.client.moveToPositionAsync(
                x, y, self._to_ned(z), MOVE_SPEED, vehicle_name=self.vehicle_name,
            )

    def start_velocity(self, vx, vy, vz=0.0):
        """Fly at (vx, vy) m/s horizontally and vz m/s UP (height is up here, NED z is down). The caller refreshes it
        every control tick; it lapses after VELOCITY_HOLD_S."""
        if os.environ.get("AIRSIM_FACE_HEADING") == "1":
            # turn the aircraft to face the way it flies (off by default: every earlier result was flown with the yaw left alone). The planner reads the
            # aircraft's yaw and turns the lidar points into the local frame, so a turning aircraft is handled; below FACE_MIN_SPEED_MPS it keeps its heading.
            import airsim as _airsim
            if math.hypot(vx, vy) >= FACE_MIN_SPEED_MPS:
                self._face_yaw_deg = math.degrees(math.atan2(vy, vx))      # NED: 0 is +x, positive turns toward +y
            yaw = getattr(self, "_face_yaw_deg", None)
            if yaw is not None:
                with self._lock:
                    self.client.moveByVelocityAsync(vx, vy, -vz, VELOCITY_HOLD_S, _airsim.DrivetrainType.MaxDegreeOfFreedom,
                                                    _airsim.YawMode(False, yaw), vehicle_name=self.vehicle_name)
                return
        with self._lock:
            self.client.moveByVelocityAsync(vx, vy, -vz, VELOCITY_HOLD_S, vehicle_name=self.vehicle_name)

    def get_lidar_scan(self, lidar_name="NavLidar"):
        """The lidar's latest points as a flat list x, y, z, ... in the sensor's own frame (x forward, y right, z
        down), and the aircraft's yaw in radians (NED, so the points can be turned into the local frame)."""
        with self._lock:
            data = _with_timeout(lambda: self.client.getLidarData(lidar_name=lidar_name,
                                                                  vehicle_name=self.vehicle_name), RPC_READ_TIMEOUT_S)
            q = _with_timeout(lambda: self.client.getMultirotorState(self.vehicle_name).kinematics_estimated.orientation,
                              RPC_READ_TIMEOUT_S)
        yaw = math.atan2(2.0 * (q.w_val * q.z_val + q.x_val * q.y_val), 1.0 - 2.0 * (q.y_val ** 2 + q.z_val ** 2))
        return list(data.point_cloud), yaw

    def start_hover(self):
        with self._lock:
            self.client.hoverAsync(vehicle_name=self.vehicle_name)

    # --- action executors, one per ActionType ---
    # Every one of these holds self._lock across its .join() too, not just the
    # dispatch - .join() itself polls via more RPC calls, so releasing early would
    # still let it race the recorder thread's read mid-wait. See the module-level
    # comment for why this is needed at all.

    def fly_to(self, x, y, z):
        with self._lock:
            self.client.moveToPositionAsync(
                x, y, self._to_ned(z), MOVE_SPEED, vehicle_name=self.vehicle_name,
                timeout_sec=MOVE_TIMEOUT_S,
            ).join()

    def set_height(self, z):
        x, y = self.get_xy()
        with self._lock:
            self.client.moveToPositionAsync(
                x, y, self._to_ned(z), MOVE_SPEED, vehicle_name=self.vehicle_name,
                timeout_sec=MOVE_TIMEOUT_S,
            ).join()

    def _strafe(self, action, distance):
        dx, dy = _DIRECTIONS[action]
        x, y = self.get_xy()
        target_z = self._get_position_ned().z_val
        with self._lock:
            self.client.moveToPositionAsync(
                x + dx * distance, y + dy * distance, target_z, MOVE_SPEED,
                vehicle_name=self.vehicle_name, timeout_sec=MOVE_TIMEOUT_S,
            ).join()

    def hover(self, duration):
        with self._lock:
            _with_timeout(lambda: self.client.hoverAsync(vehicle_name=self.vehicle_name).join(),
                           MOVE_TIMEOUT_S)
        import time
        time.sleep(duration)  # no RPC happening during the wait itself - don't hold the lock for it

    def land(self):
        """Fast descent to LAND_FAST_ABOVE, settle, slow final approach, disarm.
        Most of the drop doesn't need precision; only the final few metres,
        where impact speed matters, get the slow speed."""
        x, y = self.get_xy()
        fast_target_ned = self._to_ned(LAND_FAST_ABOVE)
        with self._lock:
            self.client.moveToPositionAsync(
                x, y, fast_target_ned, LAND_FAST_SPEED, vehicle_name=self.vehicle_name,
                timeout_sec=MOVE_TIMEOUT_S,
            ).join()
            # hoverAsync has NO timeout_sec parameter at all (checked directly against the
            # installed airsim client) - unlike every move/land/takeoff command, there is no
            # native way to bound this one. Watchdog it like the raw state reads above.
            _with_timeout(lambda: self.client.hoverAsync(vehicle_name=self.vehicle_name).join(),
                           MOVE_TIMEOUT_S)
        import time
        time.sleep(LAND_SETTLE_SECS)

        self.landing_note = None
        with self._lock:
            stamp_before = self._collision_stamp_locked()
            self.client.moveToPositionAsync(
                x, y, self._ground_ned, LAND_SLOW_SPEED, vehicle_name=self.vehicle_name,
                timeout_sec=MOVE_TIMEOUT_S,
            ).join()
            height = self._height_now_locked()
            if self._needs_land_async(height):
                self.client.landAsync(vehicle_name=self.vehicle_name, timeout_sec=60).join()
            elif not self._probe_for_ground(x, y, stamp_before):
                # Probed LAND_PROBE_DEPTH_M below the ground reference and never touched anything: the
                # ground is not solid for this drone (noclip). Disarming would free-fall through it.
                self.client.moveToPositionAsync(x, y, self._ground_ned, LAND_SLOW_SPEED,
                                                vehicle_name=self.vehicle_name, timeout_sec=MOVE_TIMEOUT_S).join()
                _with_timeout(lambda: self.client.hoverAsync(vehicle_name=self.vehicle_name).join(), MOVE_TIMEOUT_S)
                self.landing_note = ("no ground contact within %.1f m below the ground reference (noclip?): held at "
                                     "the reference, left armed instead of disarming" % LAND_PROBE_DEPTH_M)
                return
            # armDisarm is also a plain synchronous call with no timeout concept at all.
            _with_timeout(lambda: self.client.armDisarm(False, self.vehicle_name), RPC_READ_TIMEOUT_S)
        self._check_landed()

    @staticmethod
    def _needs_land_async(height_above_ground: float) -> bool:
        """landAsync only when the drone is still clearly above the ground reference after the slow
        approach. At the reference it would descend 0.2 m/s with nothing to stop it (see navigation.py)."""
        return height_above_ground > LAND_TOUCHDOWN_HEIGHT_M

    def _probe_for_ground(self, x: float, y: float, stamp_before) -> bool:
        """Creep down to LAND_PROBE_DEPTH_M below the ground reference, polling for a NEW collision
        (the sim's timestamp changes). True = the ground is solid and we are resting on it. False =
        nothing was touched by the probe depth. Bounded: never sinks more than the probe depth. Holds
        self._lock already."""
        import time
        target = self._ground_ned + LAND_PROBE_DEPTH_M
        self.client.moveToPositionAsync(x, y, target, LAND_PROBE_SPEED_MPS, vehicle_name=self.vehicle_name,
                                        timeout_sec=LAND_PROBE_TIMEOUT_S)
        deadline = time.monotonic() + LAND_PROBE_TIMEOUT_S
        touched = False
        while time.monotonic() < deadline:
            if self._collision_stamp_locked() != stamp_before:
                touched = True
                break
            if self._height_now_locked() <= -LAND_PROBE_DEPTH_M + 0.05:
                break
            time.sleep(0.1)
        _with_timeout(lambda: self.client.hoverAsync(vehicle_name=self.vehicle_name).join(), MOVE_TIMEOUT_S)
        return touched

    def _collision_stamp_locked(self):
        """Timestamp of the sim's most recent collision for this drone (changes only on a NEW one),
        read while self._lock is already held."""
        return _with_timeout(
            lambda: self.client.simGetCollisionInfo(self.vehicle_name).time_stamp, RPC_READ_TIMEOUT_S)

    def _height_now_locked(self) -> float:
        """Height above the ground reference, read while self._lock is ALREADY held (the public
        readers take the lock themselves and it is not re-entrant)."""
        z = _with_timeout(
            lambda: self.client.getMultirotorState(self.vehicle_name).kinematics_estimated.position.z_val,
            RPC_READ_TIMEOUT_S)
        return self._from_ned(z)

    def _check_landed(self):
        """Raise if the drone did not end the landing on the ground reference. The position read
        here is the same one every later metric uses, so a wrong ending height must fail loudly
        now rather than flow into the logs as a successful landing."""
        height = self.get_height()
        if abs(height) > LAND_END_TOLERANCE_M:
            raise RuntimeError(
                f"{self.vehicle_name} landing ended {height:+.2f} m from the ground reference "
                f"(tolerance {LAND_END_TOLERANCE_M} m): not on the ground it took off from")

    # --- run a validated plan ---

    def execute(self, commands):
        """Run one validated plan. Does NOT take off first - call
        connect_and_takeoff() once per session before the first execute()."""
        for cmd in commands:
            if cmd.action == ActionType.FLY_TO.value:
                self.fly_to(cmd.params["x"], cmd.params["y"], cmd.params["z"])
            elif cmd.action == ActionType.SET_HEIGHT.value:
                self.set_height(cmd.params["z"])
            elif cmd.action in _DIRECTIONS:
                self._strafe(cmd.action, cmd.params["distance"])
            elif cmd.action == ActionType.HOVER.value:
                self.hover(cmd.params["duration"])
            elif cmd.action == ActionType.LAND.value:
                self.land()

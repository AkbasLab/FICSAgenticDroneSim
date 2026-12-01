import os
home = os.path.dirname(os.path.abspath(__file__))      # reads live_big7.py and rand_tail.txt next to this file, writes the generated scripts there
src = open(os.path.join(home, "live_big7.py")).read()
head = src.split("A, T1, T2 = parse(args.A), parse(args.T1), parse(args.T2)")[0]
head = head.replace('ap.add_argument("--A", default="240,-233.0")',
    'ap.add_argument("--follow-window", action="store_true", help="watch in the normal CarlaAir window: the vehicle that window chases (SimpleFlight) is moved along with the drone")\n'
    'ap.add_argument("--follow", action="store_true", help="show the drone camera in its own window (for watching live; no video is written)")\n'
    'ap.add_argument("--targets", type=int, default=8, help="stop after this many targets (0 = until --max-seconds)")\n'
    'ap.add_argument("--max-seconds", type=float, default=240.0)\n'
    'ap.add_argument("--min-dist", type=float, default=14.0)\n'
    'ap.add_argument("--max-dist", type=float, default=45.0)\n'
    'ap.add_argument("--A", default="240,-233.0")')
head = head.replace('"""BIG filmed test:',
    '"""RANDOM TARGETS (like the NavRL demo): after take-off a green target appears somewhere sensible nearby; when the drone reaches it a new one '
    'appears, and so on. Same street scene as live_big7.py (crowd + traffic). Targets are drawn from points on the simulator navigation mesh '
    '(pavement) inside the mapped street area that are clear of every map keep-out.\n\nBIG filmed test:', 1)
head = head.replace("def __init__(self, x, y, r=3.0):\n        self.x, self.y, self.detection_radius_m = x, y, r",
                    "def __init__(self, x, y, r=3.0, z=0.0):\n        self.x, self.y, self.detection_radius_m, self.z = x, y, r, z")
head = head.replace("from fics_drone.core.map_geometry import load_region_obstacles", "from fics_drone.core.map_geometry import load_region_obstacles, default_labels")
head = head.replace("ground_z=GZ)\nprint(\"map keep-outs:\"", "ground_z=GZ, labels=default_labels() + [carla.CityObjectLabel.Car, carla.CityObjectLabel.Truck, carla.CityObjectLabel.Bus])\nprint(\"map keep-outs:\"")
_grow_src = (
    "import dataclasses\n"
    "def _grow(o):\n"
    "    n = getattr(o, 'name', '')\n"
    "    if 'InstancedFoliageActor' in n and 'crown' in n:      # the leaves drawn are wider and hang lower than the map box: the drone vanished under crowns\n"
    "        return dataclasses.replace(o, x_min=o.x_min - 0.5, x_max=o.x_max + 0.5, y_min=o.y_min - 0.5, y_max=o.y_max + 0.5, z_bottom=max(0.2, o.z_bottom - 3.0))\n"
    "    if 'InstancedFoliageActor' in n and 'trunk' in n:\n"
    "        return dataclasses.replace(o, x_min=o.x_min - 0.5, x_max=o.x_max + 0.5, y_min=o.y_min - 0.5, y_max=o.y_max + 0.5)\n"
    "    return o\n"
    "LIM.obstacles = [_grow(o) for o in LIM.obstacles]\n"
)
head = head.replace('print("map keep-outs:"', _grow_src + 'print("map keep-outs:"', 1)
head = head.replace('leg_timeout_s=300.0', 'leg_timeout_s=90.0')

# --follow: show the film camera's chase view live in its own window (no video file); the sim window itself does not follow the demo's drone
_follow_src = chr(10).join([
    "class _ShowWriter:",
    "    # replaces the video writer: each camera frame goes to an OpenCV window (called from the one pump thread; press q in the window to close it)",
    "    def add(self, image):",
    "        import numpy as _np, cv2 as _cv2",
    "        frame = _np.frombuffer(image.raw_data, dtype=_np.uint8).reshape((image.height, image.width, 4))[:, :, :3]",
    "        _cv2.imshow('FICS drone view (q closes)', frame)",
    "        _cv2.waitKey(1)",
    "    def close(self):",
    "        try:",
    "            import cv2 as _cv2",
    "            _cv2.destroyAllWindows()",
    "        except Exception:",
    "            pass",
    "        return None",
    "class _NoWriter:",
    "    def add(self, image): pass",
    "    def close(self): return None",
    "class _ChaseVehicle:",
    "    # The CarlaAir window chases SimpleFlight, not the demo's drone (Drone3). Moving SimpleFlight (collisions off) to 3 m above Drone3,",
    "    # facing the way the film camera looks, makes the window chase our drone. The CARLA spectator is set too, in case the window uses it.",
    "    ac = None",
    "    def _init(self):          # made on first use, in the thread that uses it (an AirSim client is not shared between threads)",
    "        import airsim as _as",
    "        self._as = _as",
    "        self.ac = _as.MultirotorClient()",
    "        self.ac.confirmConnection()",
    "        # each vehicle's own frame starts at its spawn offset (scenario spawn_offset = the vehicle's X, Y in the AirSim settings); SimpleFlight is Drone1",
    "        d1 = next(d for d in scenario.drones if d.name == 'Drone1')",
    "        self.off = (d1.spawn_offset[0], d1.spawn_offset[1])",
    "        self.ground = self.ac.simGetVehiclePose('SimpleFlight').position.z_val       # its height reading on the ground (it is idle there until moved)",
    "    def set_transform(self, t):",
    "        world.get_spectator().set_transform(t)",
    "        me = LASTPOSE.get('me')",
    "        if me is None:",
    "            return",
    "        if self.ac is None:",
    "            self._init()",
    "        mx, my = me[0] - SX, me[1] - SY          # mission frame; this vehicle's own x, y are those minus its spawn offset",
    "        height = me[2] - GZ - 0.15 + 3.0         # 3 m above the demo's drone",
    "        pose = self._as.Pose(self._as.Vector3r(mx - self.off[0], my - self.off[1], self.ground - height),",
    "                             self._as.to_quaternion(0.0, 0.0, math.radians(t.rotation.yaw)))",
    "        self.ac.simSetVehiclePose(pose, True, 'SimpleFlight')",
    "    def listen(self, cb): pass",
    "    def stop(self): pass",
    "    def destroy(self): pass",
    "", ""])
_cam_a = chr(10).join([
    "cam = world.spawn_actor(camera_blueprint(world, tick=1.0 / FPS), carla.Transform(carla.Location(217 + SX, -149 + SY, 8)))",
    "    writer = PipeWriter(os.path.join(OUT_DIR, f\"{tag}_view.mp4\"))"])
_cam_b = chr(10).join([
    "cam = world.spawn_actor(camera_blueprint(world, tick=1.0 / FPS), carla.Transform(carla.Location(217 + SX, -149 + SY, 8)))",
    "    writer = _ShowWriter() if args.follow else (_NoWriter() if args.follow_window else PipeWriter(os.path.join(OUT_DIR, f\"{tag}_view.mp4\")))",
    "    if args.follow_window:",
    "        cam.destroy()",
    "        cam, writer = _ChaseVehicle(), _NoWriter()"])
assert _cam_a in head
head = head.replace(_cam_a, _cam_b, 1)
head = head.replace("def start_film(tag):", _follow_src + "def start_film(tag):", 1)

# nobody starts on the drone's take-off spot: a pedestrian spawned on it walked into the aircraft at the start of a run
_a = "if not crowd.points or not crowd.add_walker(walker_bps[i % len(walker_bps)], crowd.points[(i * 7) % len(crowd.points)]):"
_b = chr(10).join([
    "_ax, _ay = [float(v) for v in args.A.split(',')]",
    "        _far = [p for p in crowd.points if math.hypot(p.x - SX - _ax, p.y - SY - _ay) > 10.0] or crowd.points",
    "        if not crowd.points or not crowd.add_walker(walker_bps[i % len(walker_bps)], _far[(i * 7) % len(_far)]):"])
assert _a in head
head = head.replace(_a, _b, 1)
tail = open(os.path.join(home, "rand_tail.txt")).read()

# --drone: which scenario drone flies (default Drone3). Drone1 is the sim's first vehicle, "SimpleFlight", the one the CarlaAir window chases,
# so flying it lets you watch in the normal window.
head = head.replace('ap.add_argument("--A", default="240,-233.0")', 'ap.add_argument("--drone", default="Drone3", help="scenario drone to fly; Drone1 is the vehicle the CarlaAir window follows")\nap.add_argument("--A", default="240,-233.0")', 1)
_spec = 'spec = next(d for d in scenario.drones if d.name == "Drone3")'
assert _spec in head
head = head.replace(_spec, 'VEH = "SimpleFlight" if args.drone == "Drone1" else args.drone      # the simulator\'s name for that vehicle\nspec = next(d for d in scenario.drones if d.name == args.drone)', 1)
head = head.replace('AirSimVehicleAdapter("Drone3")', 'AirSimVehicleAdapter(VEH)')
head = head.replace('drone_name="Drone3"', 'drone_name=args.drone').replace('AgentLink(bus, "Drone3")', 'AgentLink(bus, args.drone)')
head = head.replace('cl.simGetCollisionInfo("Drone3")', 'cl.simGetCollisionInfo(VEH)')
tail = tail.replace('simGetVehiclePose("Drone3")', 'simGetVehiclePose(VEH)').replace('simSetVehiclePose(pose, True, "Drone3")', 'simSetVehiclePose(pose, True, VEH)')
assert '"Drone3"' not in head.split('spec = next')[1] and '"Drone3"' not in tail
out_name = "live_random.py"
if os.environ.get("AUTONOMOUS") == "1":
    # autonomous crowd: cars change lanes by themselves, pedestrians roam the whole street area (crossing the road) choosing their own goals
    out_name = "live_random_auto.py"
    reps = [
        ("self.tm.auto_lane_change(car, False)", "self.tm.auto_lane_change(car, True)"),
        ("""        far = SIDEWALK[1] - 2.0 if loc.x - SX < (SIDEWALK[0] + SIDEWALK[1]) / 2 else SIDEWALK[0] + 2.0
        y = min(max(loc.y - SY + self.rng.uniform(-1.0, 1.0), SIDEWALK[2] + 0.5), SIDEWALK[3] - 0.5)
        return carla.Location(far + SX, y + SY, loc.z)""",
         """        cands = [p for p in self.points if 8.0 < math.hypot(p.x - loc.x, p.y - loc.y) < 22.0]      # their own choice: any reachable spot, any distance from 8 to 22 m
        p = self.rng.choice(cands or self.points)
        return carla.Location(p.x, p.y, loc.z)"""),
        ("self.walkers.append([walker, None, self.stroll_goal(start), self.rng.uniform(1.0, 1.5)])",
         "self.walkers.append([walker, None, self.stroll_goal(start), self.rng.uniform(1.0, 1.7), (start.x, start.y), time.monotonic()])"),
        ("""                    if d < 1.5:
                        w[2] = self.stroll_goal(loc)""",
         """                    if math.hypot(loc.x - w[4][0], loc.y - w[4][1]) > 0.6:
                        w[4], w[5] = (loc.x, loc.y), time.monotonic()
                    stuck = time.monotonic() - w[5] > 3.0                  # blocked by a wall or a tree: choose somewhere else
                    if d < 1.5 or stuck:
                        w[4], w[5] = (loc.x, loc.y), time.monotonic()
                        w[2] = self.stroll_goal(loc)"""),
        ("while len(crowd.points) < 60 and tries < 40000:", "while len(crowd.points) < 160 and tries < 60000:"),
        ("if loc is not None and SIDEWALK[0] < loc.x - SX < SIDEWALK[1] and SIDEWALK[2] < loc.y - SY < SIDEWALK[3]:",
         "if loc is not None and 175.0 < loc.x - SX < 255.0 and -262.0 < loc.y - SY < -222.0:"),
    ]
    for a, b in reps:
        assert a in head, a[:60]
        head = head.replace(a, b, 1)
open(os.path.join(home, out_name), "w").write(head + tail)

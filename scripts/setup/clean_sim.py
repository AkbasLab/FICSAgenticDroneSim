"""Remove every car and pedestrian left in the running sim (by earlier demo runs that were stopped before they could clean up).

A demo run spawns its own cars and pedestrians and destroys them when it ends normally. A run that is killed leaves them standing
or driving, and they pile up: 15 stray cars and 49 stray pedestrians were found after a day of stopped runs, crowding the streets
and making later runs refuse legs and wait far more than a clean sim does (Heidi's sim was restarted before every run).

    python clean_sim.py [port]
"""
import sys

import carla

port = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
client = carla.Client("localhost", port)
client.set_timeout(30.0)
world = client.get_world()
actors = world.get_actors()
doomed = list(actors.filter("walker.*")) + list(actors.filter("vehicle.*"))      # walker.* includes any AI controllers
client.apply_batch([carla.command.DestroyActor(a.id) for a in doomed])
print("removed %d actors (cars, pedestrians, controllers); %d left" % (len(doomed), len(world.get_actors())))

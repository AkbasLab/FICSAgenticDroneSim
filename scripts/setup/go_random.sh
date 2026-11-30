#!/bin/bash
# The random-target demo: restart the sim, fly 10 targets, film it.
#   bash ~/go_random.sh R50          plain crowd (6 pedestrians, 8 cars)
#   bash ~/go_random.sh R50 auto     autonomous crowd (14 pedestrians roaming, 12 cars changing lanes)
# Results: ~/live_rand_<tag>.json and .log, the video ~/recordings/rand_<tag>_view.mp4 (compress before sharing:
#   ffmpeg -i in.mp4 -vf scale=1024:-2,fps=20 -crf 34 -an out.mp4).  Detached run: (nohup bash ~/go_random.sh R50 &)
tag=${1:?give a run tag, e.g. R50}; mode=${2:-plain}
bash ~/restart_sim.sh
if [ "$mode" = auto ]; then script=live_random_auto.py; peds=14; cars=12; extra="EVADE_SPEED=2.0"; else script=live_random.py; peds=6; cars=8; extra=""; fi
env $extra AGENT_MOVER_OVERFLY_MIN=1 NAVRL_STATIC_CLEAR=0.7 NAVRL_TREE_MARGIN=1.0 NAVRL_PROFILE=limit5 \
  ~/run_navrl_py.sh $script --tag "$tag" --film "rand_$tag" --peds $peds --cars $cars --targets 10 --max-seconds 330 --height 0.75 \
  --hide-object InstancedFoliageActor_0_Inst_127_31 > ~/live_rand_"$tag".log 2>&1
echo LIVE_DONE >> ~/live_rand_"$tag".log

#!/bin/zsh
# Mac mini: cd ~/drift/teufelsberg/fern && zsh vergleich.sh   (drei Blender-Läufe nacheinander, je nice 10 / -t 4)
B=~/drift/blender/Blender.app/Contents/MacOS/Blender
cd ~/drift/teufelsberg/fern
nice -n 10 $B -b --factory-startup -t 4 --python panorama.py -- 142 $PWD/kontrolle/panorama_y142.png 7200 > kontrolle/blender1.log 2>&1
nice -n 10 $B -b --factory-startup -t 4 --python panorama.py -- 112 $PWD/kontrolle/commons_render.png 48096 70 83 -2 2.5 > kontrolle/blender2.log 2>&1
nice -n 10 $B -b --factory-startup -t 4 --python panorama.py -- 110 $PWD/kontrolle/polyhaven_render.png 8192 -64 2 -4 6 > kontrolle/blender3.log 2>&1
~/drift/venv/bin/python -I vergleich.py

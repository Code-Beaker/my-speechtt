#!/bin/sh
date >> /tmp/toggle.log
/home/tharun/projects/my-speechtt/.venv/bin/python /home/tharun/projects/my-speechtt/toggle.py >> /tmp/toggle.log 2>&1

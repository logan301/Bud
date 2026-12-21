"""Bud lives in the app folder. You don't need to open or run this file: use Start Bot.bat.

It's here so installs from before the app folder keep updating: their update checker looks for bot.py, and
their running bot restarts from it after an update. It just starts app/bot.py.
"""
import os
import runpy
import sys

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app")
sys.path[0] = APP
os.chdir(APP)
runpy.run_path(os.path.join(APP, "bot.py"), run_name="__main__")

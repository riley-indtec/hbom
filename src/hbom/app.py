# app.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

from hbom.settings import load_settings

class App:
    def __init__(self):
        self._settings = load_settings()

    def run(self):
        print('nothing to do.')

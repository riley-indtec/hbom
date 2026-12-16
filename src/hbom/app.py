# app.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

import sys
from hbom.settings import load_settings

class App:
    def __init__(self):
        self._settings = load_settings()

    def close(self):
        print('exit')
        sys.exit()

    def run(self):
        print('done')

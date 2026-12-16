# picktest_app.py
# Author: Riley Mann
#
# Created on 16 Dec 2026

import os
from hbom.app import App
from hbom.ui_tools import color_as
from hbom.parsing.pick_parser import PickTester

class PickTestApp(App):
    def __init__(self, pickpath):
        super().__init__()
        
        # Check if pick file exists
        if not os.path.isfile(pickpath):
            print(color_as(f"pick and place file '{pickpath}' not found", 'error'))
            self.close()

        self._pick = PickTester(pickpath)

        print(f'parsing pick header...')
        try:
            if self._pick.parse_header(self._settings['pickpatterns']):
                print('parsed pick header')
            else:
                print(color_as('failed to parse pick header', 'error'))
                print(f"try modifying your '{color_as('pickpatterns', 'value')}' setting")
                self.close()
        except UnicodeDecodeError:
            print(color_as(f"'{pickpath}' is not utf-8 encoded", 'error'))
            self.close()

    def run(self):
        print('testing rows...')
        failed = False
        try:
            for failed_row in self._pick:
                print("line {} failed to parse because of '{}'".format(
                    color_as(failed_row['line number'], 'value'),
                    color_as(failed_row['error'], 'error')))
                failed = True
        except UnicodeDecodeError:
            print(color_as(f"'{self._pick.path}' is not utf-8 encoded", 'error'))
        if not failed:
            print('all rows passed!')

        print('done')

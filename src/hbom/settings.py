# settings.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

import json
import os
from hbom.ui_tools import colorize

_path = os.path.expanduser('~/.hbom/settings.json')

_defaults = {
    'bompatterns': {
        'description': '(component )?desc\\.?(ription)?',
        'part number': 'p(art)?[ /.]?n(um)?\\.?(ber)?',
        'product identifier': '(mfg\\.?|manufacturer) p(art)?[ /.]?n(um)?\\.?(ber)?',
        'reference designator': 'ref\\.?(erence)?( designators?)?',
        'quantity': 'qty\\.?|quantity'
    },
    'dbpath': os.path.expanduser('~/.hbom/saves.db'),
    'highlightcolors': {
        'pthtop': 'rgb("#ffff00")',
        'pthbot': 'aqua',
        'smdtop': 'lime',
        'smdbot': 'rgb("#c958da")',
    },
    'pickpatterns': {
        'reference designator': '(ref\\.?(erence)? ?)?des\\.?(ignator)?',
        'face': 'layer',
        'mirror': 'mirror',
        'x': '((center|symbol)[-_])?x(\\(\\w+\\))?',
        'y': '((center|symbol)[-_])?y(\\(\\w+\\))?',
        'rotation': 'rotation'
    },
    'pkgpatterns': {
        'pth': [],
        'smd': []
    },
    'smlgroups': ['CAP', 'RES', 'DIODE,TRNS', 'IC'],
}

def load_settings(path=_path):
    settings = _defaults.copy()

    # Create a new settings file if it doesn't exist
    if not os.path.isfile(path):
        print(f"creating new settings file '{colorize(path, 'path')}'")
        dir = os.path.dirname(path)
        if dir:
            os.makedirs(dir, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(settings, f, indent=4 * ' ')

    # Otherwise, retrieve existing settings
    else:
        print(f"loading settings from '{colorize(path, 'path')}'")
        with open(path, 'r') as f:
            local_settings = json.load(f)

            def dict_update(old, new):
                for key, value in new.items():
                    if key not in old:
                        raise Exception(f"invalid setting '{key}' in '{path}'")
                    if type(new[key]) is not type(old[key]):
                        raise Exception("in '{}', '{}' should be type {}".format(
                            path, key, type(old[key])))
                    if type(old[key]) is dict:
                        dict_update(old[key], new[key])
                    else:
                        old[key] = new[key]
            dict_update(settings, local_settings)

    return settings

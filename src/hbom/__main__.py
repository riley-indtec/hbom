# hbom: __main__.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

from hbom.cli_args import arg_parser

from hbom.apps.highlight_app import HighlightApp
from hbom.apps.sml_app import SMLApp
from hbom.apps.picktest_app import PickTestApp

def main():
    args = arg_parser().parse_args()

    app = None
    if args.appid == 'highlight':
        app = HighlightApp()
    elif args.appid == 'picktest':
        app = PickTestApp(args.PICKFILE)
    elif args.appid == 'sml':
        app = SMLApp()
    
    if app:
        app.run()

if __name__ == '__main__':
    main()

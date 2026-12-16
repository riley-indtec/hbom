# hbom: __main__.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

from hbom.cli_args import arg_parser

from hbom.apps.highlight_app import HighlightApp
from hbom.apps.sml_app import SMLApp

def main():
    args = arg_parser().parse_args()

    if args.appid == 'highlight':
        app = HighlightApp()
        app.run()
    elif args.appid == 'sml':
        app = SMLApp()
        app.run()

if __name__ == '__main__':
    main()

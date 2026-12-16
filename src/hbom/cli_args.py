# argument_parser.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

import argparse

def arg_parser():
    parser = argparse.ArgumentParser(
        description='A document generator for printed circuit assemblies')
    subparsers = parser.add_subparsers(title='subcommands', required=True)

    # BOM highlighter
    hl_parser = subparsers.add_parser('highlight', help='generate highlighted BOM', aliases=['hl'])
    hl_parser.set_defaults(appid='highlight')
    hl_parser.add_argument('BOM', help='CSV formatted BOM file to be highlighted')
    hl_parser.add_argument(
        '-x', '--pick',
        nargs='?',
        help='pick and place file containing part locations')
    hl_parser.add_argument(
        '-o', '--output',
        nargs='?',
        help='output file to write to')
    hl_parser.add_argument(
        '-p', '--pre-header',
        nargs='?', default=0, type=int,
        help='rows before the header (default: 0)')
    hl_parser.add_argument(
        '-y', '--yes',
        action='store_true',
        help='skip unrequired user prompts')

    # Pick file tester
    picktest_parser = subparsers.add_parser(
        'picktest', help='check for pick and place file parsing errors')
    picktest_parser.set_defaults(appid='picktest')
    picktest_parser.add_argument('PICKFILE', help='pick and place file to test')

    # SML setup sheet generator
    sml_parser = subparsers.add_parser('sml', help='generate SML setup sheet')
    sml_parser.set_defaults(appid='sml')
    sml_parser.add_argument('BOM', help='CSV formatted BOM file')
    sml_parser.add_argument(
        '-x', '--pick',
        nargs='?',
        help='pick and place file containing part locations')
    sml_parser.add_argument(
        '-o', '--output',
        nargs='?',
        help='output file to write to')
    sml_parser.add_argument(
        '-p', '--pre-header',
        nargs='?', default=0, type=int,
        help='rows before the header (default: 0)')
    sml_parser.add_argument(
        '-y', '--yes',
        action='store_true',
        help='skip unrequired user prompts')

    return parser

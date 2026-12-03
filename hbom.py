# hbom.py
# Author: Riley Mann
#
# try `hbom -h`
#
# Created on 1 Nov 2026

import argparse
from datetime import datetime
from colorama import Fore
import csv
import json
import os
import re
import sqlite3
import sys

_settings_path = os.path.expanduser('~/.hbom/settings.json')

_default_settings = {
    'dbpath': os.path.expanduser('~/.hbom/saves.db'),
    'headerpatterns': {
        'description': '(component )?desc\\.?(ription)?',
        'part number': 'p(art)?[ /.]?n(um)?\\.?(ber)?',
        'product identifier': '(mfg\\.?|manufacturer) p(art)?[ /.]?n(um)?\\.?(ber)?',
        'reference designator': 'ref\\.?(erence)?( designators?)?',
        'quantity': 'qty\\.?|quantity'
    },
    'highlightcolors': {
        'pthtop': 'rgb("#ffff00")',
        'pthbot': 'aqua',
        'smdtop': 'lime',
        'smdbot': 'rgb("#c958da")',
    },
    'pkgpatterns': {
        'pth': [],
        'smd': []
    },
    'smlgroups': ['CAP', 'RES', 'DIODE,TRNS', 'IC']
}

typ_indent = 2  # typst document indent


# Handle special characters for use in typst content
def typstify(msg):
    codes = ['*', '_', '`', '<', '>', '@', '=', '-', '+', '/', '$', "'", '"', '~', '#']
    msg = msg.replace('\\', '\\\\')
    for code in codes:
        msg = msg.replace(code, '\\' + code)
    return msg


def hbom_template(path, datestr, columns, pre_header_num, refd_col, highlight_colors):
    highlight_styling = ''
    for tag, color in highlight_colors.items():
        highlight_styling += f'#show <{tag}>: it => highlight(fill: {color}, it)\n\n'
    return '''// {}
// Highlighted BOM generated using hbom
// Created on {}

/* Document styling */

#set page(
  paper: "us-letter",
  flipped: true,
  margin: (top: .2in + 2em, rest: .2in),
  header: [`{}` #h(1fr) #datetime.today().display("[month]/[day]/[year]")],
  header-ascent: 1em,
)

#set text(
  font: "DejaVu Sans Mono",
  size: 8pt,
)

#show raw: set text(size: 1.25em)

/* Table styling */

#set table(
  columns: {},
  align: (x, y) => if x == {} and y != {} {{ left }} else {{ center }},
  fill: (_, y) => if y == {} {{ gray }},
  stroke: (_, y) => if y < {} {{ none }} else {{ 1pt + black }},
)

#set table.header(repeat: true)

#set table.cell(breakable: false)

#show table.cell.where(y: {}): strong

/* Reference designator highlighting */

{}/* Content */

#table(
  table.header(
'''.format(
        os.path.basename(path), datestr, os.path.abspath(path), columns, refd_col, pre_header_num,
        pre_header_num, pre_header_num, pre_header_num, highlight_styling)


def sml_template(path, datestr, pca_model, pca_pn):
    return '''// {}
// Surface Mount Loading Table generated using hbom
// Created on {}

/* Document styling */

#set page(
  paper: "us-letter",
  margin: (y: .2in + 2em, rest: .2in),
  header: [`{}` #h(1fr) #datetime.today().display("[month]/[day]/[year]")],
  numbering: "1 of 1",
)

#set text(
  font: "DejaVu Sans Mono",
  size: 9pt,
)

#set heading(numbering: "1.")

#show heading.where(level: 1): set text(size: .8em)

#set enum(numbering: "a.")

#show raw: set text(size: 1.25em)

/* Templates */

#let initial-box = place(
  top + right,
  rect(width: 2.5in)[
    #v(1em)

    QTY Run:#box(width: 1fr, line(length: 100%))

    Initial:#box(width: 1fr, line(length: 100%))
  ]
)

#let sml-table(..component-groups) = {{
  set table.cell(breakable: false)
  let blank-row = table.cell(colspan: 10, stroke: none, v(1em))
  show table.cell.where(y: 0): strong
  show table.cell.where(y: 1): strong
  let counter = 0
  let hand-counter = 0
  table(
    columns: 10,
    align: (x, y) => if x == 5 and y > 1 {{ left }} else {{ center }},
    fill: (x, y) => if x > 6 and y < 2 {{ gray }} else {{ none }},
    table.header(
      table.cell(rowspan: 2, align: horizon)[P/N],
      table.cell(rowspan: 2, align: horizon)[FD],
      table.cell(rowspan: 2, align: horizon)[Comp],
      table.cell(rowspan: 2, align: horizon)[FD TYPE],
      table.cell(rowspan: 2, align: horizon)[C.TYPE],
      table.cell(rowspan: 2, align: horizon)[Locations],
      table.cell(rowspan: 2, align: horizon)[QTY],
      table.cell(colspan: 3)[Component Change Verify],
      box(width: .75in)[P/N], box(width: .75in)[Value], [Initial],
    ),
    ..(for (i, group) in component-groups.pos().enumerate() {{
      let rows = for comp in group {{
        let fdtype = comp.at("fdtype", default: "")
        let hand-placed = fdtype == "hand"
        (
          comp.at("pn", default: ""),
          comp.at("fd", default: ""),
          if comp.at("load", default: true) {{
            if not hand-placed {{
              counter += 1
              [#counter]
            }} else {{
              hand-counter += 1
              [H#hand-counter]
            }}
          }} else {{ [] }},
          if not hand-placed {{ fdtype }} else {{ "" }},
          comp.at("pkg", default: ""),
          comp.at("ref", default: "").split(regex("[\\s]*,[\\s]*")).map(box).join([,]),
          comp.at("qty", default: ""),
          comp.at("newpn", default: ""),
          comp.at("value", default: ""),
          comp.at("initial", default: ""),
        )
      }}
      if i < component-groups.len() - 1 {{ (..rows, blank-row) }}
      else {{ rows }}
    }}),
  )
}}

/* Content */

*Model: {}*

*P/N: {}*

#initial-box
'''.format(
        os.path.basename(path), datestr, os.path.abspath(path), typstify(pca_model),
        typstify(pca_pn))


# BOM Generator parent object
# contains methods for file interaction and the CLI
class BOMGenerator:
    def __init__(self, bom_path, pick_path, output_path, pre_header_num, skip_prompts):
        self._bom_path = bom_path
        self._pick_path = pick_path
        self._output_path = output_path
        self._skip_prompts = skip_prompts

        self._settings = self.__settings_init(_settings_path)
        self._db = self.__database_init()

        # Check if files exist
        files_exist = True
        if not os.path.isfile(self._bom_path):
            print(f"{Fore.RED}BOM file '{self._bom_path}' not found{Fore.RESET}")
            files_exist = False
        if self._pick_path:
            if not os.path.isfile(self._pick_path):
                print(f"{Fore.RED}pick and place file '{self._pick_path}' not found{Fore.RESET}")
                files_exist = False
        if not files_exist:
            self._close()

        self._pretable, self._header, self._table = self.__read_bom(pre_header_num)
        self._index = {}  # for column indices
        self._required_cols = []

        self._current_row = None

    def __settings_init(self, settings_path):
        settings = _default_settings.copy()

        # Create a new settings file if it doesn't exist
        if not os.path.isfile(settings_path):
            print(f"creating new settings file '{Fore.CYAN}{settings_path}{Fore.RESET}'")
            dir = os.path.dirname(settings_path)
            if dir:
                os.makedirs(dir, exist_ok=True)
            with open(settings_path, 'w') as f:
                json.dump(settings, f, indent=4 * ' ')

        # Otherwise, retrieve existing settings
        else:
            print(f"loading settings from '{Fore.CYAN}{settings_path}{Fore.RESET}'")
            with open(settings_path, 'r') as f:
                local_settings = json.load(f)

                def dict_update(old, new):
                    for key, value in new.items():
                        if key not in old:
                            raise Exception(f'invalid setting "{key}" in \'{_settings_path}\'')
                        if type(new[key]) is not type(old[key]):
                            raise Exception('in \'{}\', "{}" should be type {}'.format(
                                _settings_path, key, type(old[key])))
                        if type(old[key]) is dict:
                            dict_update(old[key], new[key])
                        else:
                            old[key] = new[key]
                dict_update(settings, local_settings)

        return settings

    def __database_init(self):
        # Connect to database
        print(f"connecting to database '{Fore.CYAN}{self._settings['dbpath']}{Fore.RESET}'")
        db = sqlite3.connect(self._settings['dbpath'])

        # Create pkgmem table
        try:
            db.execute('''
                CREATE TABLE pkgmem (
                    id TEXT NOT NULL UNIQUE,
                    desc TEXT,
                    pkg TEXT,
                    pkgtype TEXT
                )''')
            print(f"created new table '{Fore.YELLOW}pkgmem{Fore.RESET}' in database")
        except sqlite3.OperationalError:
            pass

        # Create feedmem table
        try:
            db.execute('''
                CREATE TABLE feedmem (
                    pkg TEXT NOT NULL UNIQUE,
                    feedtype TEXT
                )''')
            print(f"created new table '{Fore.YELLOW}feedmem{Fore.RESET}' in database")
        except sqlite3.OperationalError:
            pass

        return db

    def __read_bom(self, pre_header_num):
        pretable = []
        header = []
        table = []

        print(f"reading '{Fore.CYAN}{self._bom_path}{Fore.RESET}'...")
        with open(self._bom_path, 'r') as bom_file:
            bom_reader = csv.reader(bom_file)
            for i, row in enumerate(bom_reader):
                # Pretable
                if i < pre_header_num:
                    pretable.append(row)

                # Header
                elif i == pre_header_num:
                    header = row

                # Rest of the table
                else:
                    table.append(row)
        print(f"finished reading '{Fore.CYAN}{self._bom_path}{Fore.RESET}'")

        return pretable, header, table

    def _close(self):
        print('exit')
        self._db.close()
        sys.exit()

    def _bool_prompt(self, prompt, optional=False):
        while True:
            ans = input("{} {}[y/n]{}{} ('q' to quit): ".format(
                prompt,
                Fore.GREEN, Fore.RESET,
                " ('none' to skip)" if optional else ''))
            if ans.lower() in ['q', 'quit']:
                self._close()
            if optional and ans.lower() in ['', 'none']:
                return None
            if ans.lower() in ['y', 'yes']:
                return True
            if ans.lower() in ['n', 'no']:
                return False
            print(f"{Fore.RED}invalid answer{Fore.RESET} '{ans}'")

    def _num_prompt(self, prompt, n, optional=False):
        while True:
            ans = input("{} {}[0-{}]{}{} ('q' to quit): ".format(
                prompt,
                Fore.GREEN, n - 1, Fore.RESET,
                " ('none' to skip)" if optional else ''))
            if ans.lower() in ['q', 'quit']:
                self._close()
            if optional and ans.lower() in ['', 'none']:
                return None
            try:
                ans_int = int(ans)
                if ans_int in range(n):
                    return ans_int
            except ValueError:
                pass
            print(f"{Fore.RED}invalid option{Fore.RESET} '{ans}'")

    def _options_prompt(self, prompt, options, optional=False):
        options = [option.lower() for option in options]
        while True:
            ans = input("{} {}{}{}{} ('q' to quit): ".format(
                prompt,
                Fore.GREEN, options, Fore.RESET,
                " ('none' to skip)" if optional else ''))
            if ans.lower() in ['q', 'quit']:
                self._close()
            if optional and ans.lower() in ['', 'none']:
                return None
            if ans.lower() in options:
                return ans.lower()
            print(f"{Fore.RED}invalid option{Fore.RESET} '{ans}'")

    def _open_prompt(self, prompt, optional=False):
        ans = input("{}{} ('q' to quit): ".format(
            prompt,
            " ('none' to skip)" if optional else ''))
        if ans.lower() in ['q', 'quit']:
            self._close()
        if optional and ans.lower() in ['', 'none']:
            return None
        return ans

    def _index_columns(self):
        print('selecting columns...')

        # Automatically locate columns using header names
        for j, name in enumerate(self._header):
            patterns = self._settings['headerpatterns']
            for key in self._required_cols:
                if key in patterns:
                    if re.fullmatch(patterns[key], name, re.IGNORECASE):
                        if key not in self._index:
                            self._index[key] = j
                            print(f"found the {key} column: [{Fore.YELLOW}{name}{Fore.RESET}]")

        # Manually select any required columns not already found
        for key in self._required_cols:
            if key in self._index:
                continue
            print(f"couldn't find the {key} column")
            for j, name in enumerate(self._header):
                print(f'{Fore.GREEN}{j}{Fore.RESET}: [{Fore.YELLOW}{name}{Fore.RESET}]')
            self._index[key] = self._num_prompt(f'Select the {key} column', len(self._header))
            print(f'selected [{Fore.YELLOW}{self._header[self._index[key]]}{Fore.RESET}]')

        print('finished selecting columns')

    def _print_row(self, row):
        for key, value in zip(self._header, row):
            print(f'[{key}]: {Fore.YELLOW}{value}{Fore.RESET}')

    def _determine_pkgtype(self, row):
        print('determining package type...')
        pid = row[self._index['product identifier']]
        desc = row[self._index['description']]

        # First, try searching the description
        if desc:
            for pkgtype, patterns in self._settings['pkgpatterns'].items():
                for pattern in patterns + [pkgtype]:
                    if re.search('(^|\\s|,)' + pattern + '($|\\s|,)', desc, re.IGNORECASE):
                        print("description '{}' matches {} package type".format(
                            Fore.YELLOW + desc + Fore.RESET,
                            Fore.YELLOW + pkgtype + Fore.RESET))
                        return pkgtype

        # Next, try the database
        if pid:
            result = self._db.execute('''
                SELECT pkgtype
                FROM pkgmem
                WHERE id = '{}' AND pkgtype IS NOT NULL
                '''.format(pid)).fetchone()
            if result:
                pkgtype = result[0]
                print("found '{}' in database as {} package type".format(
                    Fore.YELLOW + pid + Fore.RESET,
                    Fore.YELLOW + pkgtype + Fore.RESET))
                return pkgtype

        # Lastly, prompt the user
        pkgtype = None
        print('unable to determine package type for the following:')
        self._print_row(row)
        if not self._skip_prompts:
            pkgtype = self._options_prompt(
                'Give a package type',
                [key for key in self._settings['pkgpatterns']], optional=True)
            print(f'selected {Fore.YELLOW}{pkgtype}{Fore.RESET}')

            # Save decision to database
            if pkgtype is not None and pid:
                prompt = "Save '{}' as {} to database?".format(
                    Fore.YELLOW + pid + Fore.RESET,
                    Fore.YELLOW + pkgtype + Fore.RESET)
                if self._bool_prompt(prompt):
                    try:
                        self._db.execute('''
                            INSERT INTO pkgmem (id, desc, pkgtype)
                            VALUES ('{}', '{}', '{}')
                            '''.format(pid, desc, pkgtype))
                    except sqlite3.IntegrityError:
                        self._db.execute('''
                            UPDATE pkgmem
                            SET pkgtype = '{}'
                            WHERE id = '{}'
                            '''.format(pkgtype, pid))
                    self._db.commit()
                    print("saved '{}' | '{}' as {} to database".format(
                        Fore.YELLOW + pid + Fore.RESET,
                        Fore.YELLOW + desc + Fore.RESET,
                        Fore.YELLOW + pkgtype + Fore.RESET))
        return pkgtype

    def _determine_pkg(self, row):
        print('determining package...')
        pid = row[self._index['product identifier']]
        desc = row[self._index['description']]

        # First, try searching the description
        if desc:
            for pkgtype, patterns in self._settings['pkgpatterns'].items():
                for pattern in patterns:
                    m = re.search('(^|\\s|,)' + pattern + '($|\\s|,)', desc, re.IGNORECASE)
                    if m:
                        pkg = m.group(0)
                        pkg = re.sub("^[\\s,]+", '', pkg)
                        pkg = re.sub('[\\s,]+$', '', pkg)
                        print("found package '{}' in the description".format(
                            Fore.YELLOW + pkg + Fore.RESET))
                        return pkg

        # Next, try the database
        if pid:
            result = self._db.execute('''
                SELECT pkg
                FROM pkgmem
                WHERE id = '{}' AND pkg IS NOT NULL
                '''.format(pid)).fetchone()
            if result:
                pkg = result[0]
                if pkg:
                    print("found '{}' in database as '{}' package".format(
                        Fore.YELLOW + pid + Fore.RESET,
                        Fore.YELLOW + pkg + Fore.RESET))
                    return pkg

        # Lastly, prompt the user
        pkg = None
        print('unable to determine package for the following:')
        self._print_row(row)
        if not self._skip_prompts:
            pkg = self._open_prompt('Enter a package:', optional=True)
            print(f"entered '{Fore.YELLOW}{pkg}{Fore.RESET}'")

            # Save to database
            if pkg is not None and pid is not None:
                prompt = "Save '{}' as '{}' to database?".format(
                    Fore.YELLOW + pid + Fore.RESET,
                    Fore.YELLOW + pkg + Fore.RESET)
                if self._bool_prompt(prompt):
                    try:
                        self._db.execute('''
                            INSERT INTO pkgmem (id, desc, pkg)
                            VALUES ('{}', '{}', '{}')
                            '''.format(pid, desc, pkg))
                    except sqlite3.IntegrityError:
                        self._db.execute('''
                            UPDATE pkgmem
                            SET pkg = '{}'
                            WHERE id = '{}'
                            '''.format(pkg, pid))
                    self._db.commit()
                    print("saved '{}' | '{}' as '{}' to database".format(
                        Fore.YELLOW + pid + Fore.RESET,
                        Fore.YELLOW + desc + Fore.RESET,
                        Fore.YELLOW + pkg + Fore.RESET))
        return pkg

    def _determine_faces(self, component_refds):
        print('determining faces...')
        faces = []
        repeat = None

        for i, refd in enumerate(component_refds):
            face = None
            print(f"determining board face for '{Fore.YELLOW}{refd}{Fore.RESET}'...")

            if repeat:
                face = repeat

            # First, try the pick-and-place file
            if face is None and self._pick_path:
                with open(self._pick_path, 'r') as f:
                    look_for_mirror = False
                    for line in f:
                        if re.search('\\bmirror\\b', line):
                            look_for_mirror = True
                        if re.search('(^|\\s|,)' + re.escape(refd) + '(\\s|,)', line):
                            if look_for_mirror:
                                if re.search('\\bm\\b', line):
                                    face = 'bot'
                                else:
                                    face = 'top'
                                break
                            if re.search('\\btop', line, re.IGNORECASE):
                                face = 'top'
                                break
                            if re.search('\\bbot', line, re.IGNORECASE):
                                face = 'bot'
                                break
                if face:
                    print("found '{}' in '{}' on {} face".format(
                        Fore.YELLOW + refd + Fore.RESET,
                        Fore.CYAN + self._pick_path + Fore.RESET,
                        Fore.YELLOW + face + Fore.RESET))

            # Lastly, prompt the user
            if face is None:
                print(f"unable to determine board face for '{Fore.YELLOW}{refd}{Fore.RESET}'.")
                if not self._skip_prompts:
                    options = ['top', 'bot']
                    face = self._options_prompt("Enter face for '{}'".format(
                        Fore.YELLOW + refd + Fore.RESET), options, optional=True)
                    print(f'selected {Fore.YELLOW}{face}{Fore.RESET}')

                    # Ask to repeat the selection
                    if face and i == 0 and len(component_refds) > 1:
                        prompt = 'Are {} all on the same side?'.format(
                            ','.join([Fore.YELLOW + refd + Fore.RESET for refd in component_refds]))
                        if self._bool_prompt(prompt):
                            repeat = face
                            print("repeating '{}' for all ref. designators in the row".format(
                                Fore.YELLOW + face + Fore.RESET))

            # Append reference designator and face
            faces.append(face)

        print('finished determining faces')
        return faces

    def _pca_model_prompt(self):
        print('PCA model...')

        # Select from the pretable
        if self._pretable and not self._skip_prompts:
            options = []
            for row in self._pretable:
                for item in row:
                    if item:
                        options.append(item.lstrip("'"))
            for i, option in enumerate(options):
                print(f"{Fore.GREEN}{i}{Fore.RESET}: '{Fore.YELLOW}{option}{Fore.RESET}'")
            ans = self._num_prompt('Select the PCA model', len(options), optional=True)
            if ans is not None:
                model = options[ans]
                print(f"selected '{Fore.YELLOW}{model}{Fore.RESET}'")
                return model
            print(f'selected {Fore.YELLOW}None{Fore.RESET}')

        # Otherwise, prompt the user
        model = None
        if not self._skip_prompts:
            model = self._open_prompt("Manually enter PCA model", optional=True)
            print(f"entered '{Fore.YELLOW}{model}{Fore.RESET}'")
        return model

    def _pca_pn_prompt(self):
        print('PCA part number...')

        # Select from the pretable
        if self._pretable and not self._skip_prompts:
            options = []
            for row in self._pretable:
                for item in row:
                    if item:
                        options.append(item.lstrip("'"))
            for i, option in enumerate(options):
                print(f"{Fore.GREEN}{i}{Fore.RESET}: '{Fore.YELLOW}{option}{Fore.RESET}'")
            ans = self._num_prompt('Select the PCA part number', len(options), optional=True)
            if ans is not None:
                pn = options[ans]
                print(f"selected '{Fore.YELLOW}{pn}{Fore.RESET}'")
                return pn
            print(f'selected {Fore.YELLOW}None{Fore.RESET}')

        # Otherwise, prompt the user
        pn = None
        if not self._skip_prompts:
            pn = self._open_prompt("Manually enter the PCA part number", optional=True)
            print(f"entered '{Fore.YELLOW}{pn}{Fore.RESET}'")
        return pn

    def _handle_row(self, row):
        pass

    def _generate_typst_document(self):
        return None

    def run(self):
        # Print the header
        print(
            'header:',
            ', '.join([f'[{Fore.YELLOW}{name}{Fore.RESET}]' for name in self._header]))

        # Index the required columns
        self._index_columns()

        # Parse table
        print('parsing table...')
        for i, row in enumerate(self._table):
            rownum = len(self._pretable) + 2 + i
            print(f"\n{Fore.MAGENTA}ROW {rownum}:{Fore.RESET}")
            self._handle_row(row)
        print('\nfinished parsing table')

        # Generate typst document
        output_path = self._generate_typst_document()
        print('done')
        self._db.close()
        return output_path


class HighlightedBOMGenerator(BOMGenerator):
    def __init__(self, bom_path, pick_path, output_path, pre_header_num, skip_prompts):
        super().__init__(bom_path, pick_path, output_path, pre_header_num, skip_prompts)
        self._required_cols = [
            'description',
            'product identifier',
            'reference designator']

    def _handle_row(self, row):
        refds = row[self._index['reference designator']]

        # Highlight reference designators
        if refds:
            print('row contains loaded parts')

            # Find package type: pth or smd
            pkgtype = self._determine_pkgtype(row)

            # Build tagged reference designators list
            refds_list = sorted([item.strip() for item in refds.lstrip("'").split(',')])
            faces = self._determine_faces(refds_list) if pkgtype else [
                None for refd in refds_list]
            tagged = []
            for refd, face in zip(refds_list, faces):
                if pkgtype and face:
                    tagged.append(f'#box[{refd}]<{pkgtype}{face}>')
                    print("tagged '{}' with {}".format(
                        Fore.YELLOW + refd + Fore.RESET,
                        Fore.YELLOW + f'<{pkgtype}{face}>' + Fore.RESET))
                else:
                    tagged.append(f'#box[{refd}]')
                    print(f"'{Fore.YELLOW}{refd}{Fore.RESET}' is untagged")

            # replace the reference designators string
            row[self._index['reference designator']] = ','.join(tagged)

    def _generate_typst_document(self):
        output_path = self._output_path
        if output_path is None:
            output_path = os.path.splitext(
                os.path.basename(self._bom_path))[0] + '_highlighted.typ'

        print(f"writing to '{Fore.CYAN}{output_path}{Fore.RESET}'...")
        dir = os.path.dirname(output_path)
        if dir:
            os.makedirs(dir, exist_ok=True)
        with open(output_path, 'w') as f:
            # Template
            f.write(hbom_template(output_path, datetime.now().strftime("%d %b %Y"),
                    len(self._header), len(self._pretable), self._index['reference designator'],
                    self._settings['highlightcolors']))

            # Fill table
            for row in self._pretable:
                f.write((2 * typ_indent - 1) * ' ')
                for item in row:
                    f.write(f' [{typstify(item)}],')
                f.write('\n')
            f.write((2 * typ_indent - 1) * ' ')
            for item in self._header:
                f.write(f' [{typstify(item)}],')
            f.write('\n' + typ_indent * ' ' + '),\n')
            for row in self._table:
                f.write((typ_indent - 1) * ' ')
                for j, item in enumerate(row):
                    if j != self._index['reference designator'] and type(item) is str:
                        item = typstify(item)
                    f.write(f' [{item}],')
                f.write('\n')
            f.write(')\n')

        print(f"finished writing to '{Fore.CYAN}{output_path}{Fore.RESET}'")
        return output_path


class SMLGenerator(BOMGenerator):
    def __init__(self, bom_path, pick_path, output_path, pre_header_num, skip_prompts):
        super().__init__(bom_path, pick_path, output_path, pre_header_num, skip_prompts)
        self._required_cols = [
            'description',
            'part number',
            'product identifier',
            'reference designator']
        self._sml_components = {face: {} for face in ['top', 'bot']}

    def _determine_feedtype(self, row, pkg):
        print('determining feed type...')
        pid = row[self._index['product identifier']]

        # Try the database using just the package
        if pkg:
            result = self._db.execute('''
                SELECT feedtype
                FROM feedmem
                WHERE pkg = '{}'
                '''.format(pkg)).fetchone()
            if result:
                feedtype = result[0]
                if pkg:
                    print("found feed type '{}' for package '{}' in database".format(
                        Fore.YELLOW + feedtype + Fore.RESET,
                        Fore.YELLOW + pkg + Fore.RESET))
                    return feedtype

        # Try again using the product identifier
        if pid:
            fpid = pid.replace('%', '\\%').replace('_', '\\_')
            result = self._db.execute('''
                SELECT pkg, feedtype
                FROM feedmem
                WHERE pkg LIKE '%,{}' ESCAPE '\\'
                '''.format(fpid)).fetchone()
            if result:
                result_pkg = result[0]
                feedtype = result[1]
                if pkg:
                    print("found feed type '{}' for '{}' in database".format(
                        Fore.YELLOW + feedtype + Fore.RESET,
                        Fore.YELLOW + result_pkg + Fore.RESET))
                    return feedtype

        # Otherwise, prompt the user
        feedtype = None
        print('unable to determine feed type for the following:')
        self._print_row(row)
        print(f'[Package]: {Fore.YELLOW}{pkg}{Fore.RESET}')
        if not self._skip_prompts:
            feedtype = self._open_prompt('Enter a feed type', optional=True)
            print(f"entered '{Fore.YELLOW}{feedtype}{Fore.RESET}'")

            # Save to database
            if feedtype is not None and (pkg is not None or pid is not None):
                if pkg:
                    print("{}{}{}: save for package '{}'".format(
                        Fore.GREEN, 0, Fore.RESET,
                        Fore.YELLOW + pkg + Fore.RESET))
                if pid:
                    print("{}{}{}: save for '{},{}'".format(
                        Fore.GREEN, 1 if pkg else 0, Fore.RESET,
                        Fore.YELLOW + str(pkg) + Fore.RESET,
                        Fore.YELLOW + pid + Fore.RESET))
                prompt = "Select an option to save feed type '{}' to database?".format(
                    Fore.YELLOW + feedtype + Fore.RESET)
                ans = self._num_prompt(prompt, 2 if pkg and pid else 1, optional=True)
                if ans == 0 and pkg is not None:
                    self._db.execute('''
                        INSERT INTO feedmem (pkg, feedtype)
                        VALUES ('{}', '{}')
                        '''.format(pkg, feedtype))
                    self._db.commit()
                    print("saved feed type '{}' for package '{}'".format(
                        Fore.YELLOW + feedtype + Fore.RESET,
                        Fore.YELLOW + pkg + Fore.RESET))
                if (ans == 0 and pkg is None) or ans == 1:
                    self._db.execute('''
                        INSERT INTO feedmem (pkg, feedtype)
                        VALUES ('{},{}', '{}')
                        '''.format(pkg, pid, feedtype))
                    self._db.commit()
                    print("saved feed type '{}' for '{},{}'".format(
                        Fore.YELLOW + feedtype + Fore.RESET,
                        Fore.YELLOW + str(pkg) + Fore.RESET,
                        Fore.YELLOW + pid + Fore.RESET))
        return feedtype

    def _determine_sml_group(self, row):
        print('determining group...')
        pid = row[self._index['product identifier']]
        desc = row[self._index['description']]

        # Compile valid group identifiers
        groups = []
        for smlgroup in self._settings['smlgroups']:
            groups += smlgroup.split(',')

        # Try searching the description
        found = None
        if desc:
            for group in groups:
                m = re.search('^' + group + '(\\s|,)', desc, re.IGNORECASE)
                if m:
                    print("found group '{}' in the description".format(
                        Fore.YELLOW + group.lower() + Fore.RESET))
                    found = group.lower()
                    break

        # Otherwise, prompt the user
        if found is None:
            print('unable to determine the component group for the following:')
            self._print_row(row)
            if not self._skip_prompts:
                print('component groups:')
                for i, name in enumerate(groups):
                    print(f"{Fore.GREEN}{i}{Fore.RESET}: {Fore.YELLOW}{name}{Fore.RESET}")
                ans = self._num_prompt(
                    "Enter a group for PID: '{}', DESC: '{}'".format(
                        Fore.YELLOW + pid + Fore.RESET,
                        Fore.YELLOW + desc + Fore.RESET),
                    len(groups) + 1, optional=True)
                if ans is not None:
                    found = groups[ans]
                print(f'selected {Fore.YELLOW}{found}{Fore.RESET}')

        # Return an SML group
        if found:
            for smlgroup in self._settings['smlgroups']:
                m = re.search('(^|,)' + found + '($|,)', smlgroup, re.IGNORECASE)
                if m:
                    print(f"grouping with '{Fore.YELLOW}{smlgroup}{Fore.RESET}'")
                    return smlgroup
        return None

    def _handle_row(self, row):
        refds = row[self._index['reference designator']]
        if not refds:
            print('no loaded parts')
            return
        print('row contains loaded parts')

        # Split reference designators
        refds_list = sorted([item.strip() for item in refds.lstrip("'").split(',')])

        # Check for existing rows with the same part number
        pn = row[self._index['part number']]
        print("checking existing rows for part number '{}'...".format(
            Fore.YELLOW + pn + Fore.RESET))
        found_existing = False
        group = None
        pkg = None
        fdtype = None
        feedtype = None
        for face in self._sml_components:
            for existing_group in self._sml_components[face]:
                for existing_row in self._sml_components[face][existing_group]:
                    if existing_row['pn'] != pn:
                        continue
                    found_existing = True
                    print("found matching part number in '{}' face '{}' group".format(
                        Fore.YELLOW + face + Fore.RESET,
                        Fore.YELLOW + existing_group + Fore.RESET))
                    group = existing_group
                    if pkg is None and existing_row['pkg'] is not None:
                        pkg = existing_row['pkg']
                        print("using existing package '{}'".format(
                            Fore.YELLOW + pkg + Fore.RESET))
                    if fdtype is None and existing_row['fdtype'] is not None:
                        fdtype = existing_row['fdtype']
                        print("using existing feedtype '{}'".format(
                            Fore.YELLOW + fdtype + Fore.RESET))

                    # Prune duplicate reference designators
                    for refd in existing_row['ref']:
                        if refd in refds_list:
                            print(f"removing duplicate reference designator '{refd}'")
                            refds_list.remove(refd)
        if found_existing:
            print('finished checking existing rows')
        else:
            print('no existing rows matched')
        if len(refds_list) == 0:
            print('no new parts')
            return

        # Determine package type: pth or smd
        if not found_existing:
            if self._determine_pkgtype(row) != 'smd':
                print('not smd')
                return

        # Determine faces
        faces = self._determine_faces(refds_list)

        has_faces = False
        refds_per_face = {face: [] for face in ['top', 'bot']}
        for refd, face in zip(refds_list, faces):
            if face is None:
                continue
            refds_per_face[face].append(refd)
            has_faces = True
        if not has_faces:
            print('not located on any face')
            return

        # Determine package
        if pkg is None:
            pkg = self._determine_pkg(row)

        # Determine feed type
        if feedtype is None:
            feedtype = self._determine_feedtype(row, pkg)

        # Determine SML group
        if group is None:
            group = self._determine_sml_group(row)

        # Lastly, update the table
        for face in ['top', 'bot']:
            if len(refds_per_face[face]) == 0:
                continue
            if group not in self._sml_components[face]:
                self._sml_components[face][group] = []

            # Update existing row if exists
            for existing_row in self._sml_components[face][group]:
                if existing_row['pn'] != pn:
                    continue
                if existing_row['fdtype'] is None:
                    existing_row['fdtype'] = fdtype
                if existing_row['pkg'] is None:
                    existing_row['pkg'] = pkg
                existing_row['ref'] = sorted(existing_row['ref'] + refds_per_face[face])
                existing_row['qty'] = len(existing_row['ref'])
                return

            # Otherwise, append a new row
            self._sml_components[face][group].append(
                {
                    'pn': pn,
                    'fd': None,
                    'fdtype': feedtype,
                    'pkg': pkg,
                    'ref': refds_per_face[face],
                    'qty': len(refds_per_face[face])
                })

    def _generate_typst_document(self):
        # Get PCA model
        pca_model = self._pca_model_prompt()

        # Get PCA part number
        pca_pn = self._pca_pn_prompt()

        output_path = self._output_path
        if output_path is None:
            output_path = os.path.splitext(
                os.path.basename(self._bom_path))[0] + '_sml.typ'

        print(f"writing to '{Fore.CYAN}{output_path}{Fore.RESET}'...")
        dir = os.path.dirname(output_path)
        if dir:
            os.makedirs(dir, exist_ok=True)
        with open(output_path, 'w') as f:
            # Template
            model = pca_model if pca_model else ''
            pn = pca_pn if pca_pn else ''
            f.write(sml_template(output_path, datetime.now().strftime("%d %b %Y"), model, pn))

            # Create tables
            first_table = True
            for face in ['top', 'bot']:
                components = self._sml_components[face]
                if not components:
                    continue

                if not first_table:
                    f.write('\n#pagebreak()\n')

                f.write(f'\n= Set-up for {face.upper()} side\n')

                # Room for notes
                f.write('\n#v(5em) // leave room for set-up notes\n')

                # Generate the table
                f.write('\n#sml-table(\n')
                for group in self._settings['smlgroups'] + [None]:
                    if group not in components:
                        continue
                    f.write(typ_indent * ' ' + '(\n')
                    for component in components[group]:
                        typ_keyvals = []
                        for key, value in component.items():
                            if value is None:
                                typ_keyvals.append(f'{key}: ""')
                            elif type(value) is list:
                                fval = ','.join(value)
                                typ_keyvals.append(f'{key}: "{fval}"')
                            else:
                                typ_keyvals.append(f'{key}: "{value}"')
                        f.write(2 * typ_indent * ' ' + '(' + ', '.join(typ_keyvals) + '),\n')
                    f.write(typ_indent * ' ' + '),\n')
                f.write(')\n')
                f.write('\n= Temp. Profile:\n')

                first_table = False

        print(f"finished writing to '{Fore.CYAN}{output_path}{Fore.RESET}'")
        return output_path


# Parse CLI arguments
parser = argparse.ArgumentParser(
    description='A PCA BOM table highlighter tool')
parser.add_argument('BOM', help='BOM file to be highlighted')
parser.add_argument(
    '-x', '--pick',
    nargs='?',
    help='pick and place file')
parser.add_argument(
    '-o', '--output',
    nargs='?',
    help='output file to write to')
parser.add_argument(
    '-p', '--pre-header',
    nargs='?', default=0, type=int,
    help='rows before the header (default: 0)')
parser.add_argument(
    '-y', '--yes',
    action='store_true',
    help='skip unrequired user prompts')
parser.add_argument(
    '--sml',
    action='store_true',
    help='generate SML document')
args = parser.parse_args()

if args.sml:
    app = SMLGenerator(args.BOM, args.pick, args.output, args.pre_header, args.yes)
else:
    app = HighlightedBOMGenerator(args.BOM, args.pick, args.output, args.pre_header, args.yes)
app.run()

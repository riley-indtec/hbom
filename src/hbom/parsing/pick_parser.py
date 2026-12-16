# pic_parser.py
# Author: Riley Mann
#
# Created on 9 Dec 2026

import os
import re
from hbom.parsing.parsing_tools import qsplit


class Pick:
    def __init__(self, path):
        self.path = path

        # For iterator
        self._line_offset = 1

    @property
    def path(self):
        return self._path

    @path.setter
    def path(self, new_path):
        self._path = new_path

        # Properties that get set when the header is parsed
        self._ncol = None
        self._header_loc = None
        self._index = None
        self._splitter = None

    # Pull the table properties from the header
    # - run this before attempting to read any data
    def parse_header(self, header_patterns):
        # Read each line looking for the header
        with open(self._path, 'r') as f:
            for i, line in enumerate(f):
                splitters = [',', '|', '!', None]
                for splitter in splitters:
                    try:
                        colnames = qsplit(line, splitter)
                    except ValueError:
                        continue

                    # Build a column index
                    index = {}
                    for j, colname in enumerate(colnames):
                        for key, pattern in header_patterns.items():
                            if re.fullmatch('[#\\s\'"]*' + pattern + '[\\s\'"]*',
                                colname, re.IGNORECASE):
                                index[key] = j

                    # Check for required columns
                    if 'reference designator' not in index:
                        continue
                    if 'face' not in index and 'mirror' not in index:
                        continue
                    if 'x' not in index:
                        continue
                    if 'y' not in index:
                        continue
                    if 'rotation' not in index:
                        continue

                    # Successfully parsed the header
                    self._ncol = len(colnames)
                    self._header_loc = i
                    self._index = index
                    self._splitter = splitter
                    return True
                if re.search('\\$PART_SECTION_BEGIN\\$', line):  # special headerless pick file
                    self._ncol = 7
                    self._header_loc = i
                    self._index = {
                        'designator': 0,
                        'face': 5,
                        'x': 3,
                        'y': 4,
                        'rotation': 2
                    }
                    self._splitter = None
                    return True
        return False

    def read_units(self):
        if self._path is None:
            return None

        # Search the file for patterns and return the matching units
        unit_patterns = {
            'mil': 'mi(ls?)?',
            'mm': '(mm|millimet(er|re)s?)'
        }
        with open(self._path, 'r') as f:
            for line in f:
                for units, pattern in unit_patterns.items():
                    if re.search('unit.*\\b' + pattern + '\\b', line, re.IGNORECASE):
                        return units

        # Otherwise, return None
        return None

    def _parse_row(self, line):
        try:
            row = qsplit(line, self._splitter)
        except ValueError:
            return None

        # Return None is the length is not correct
        if len(row) != self._ncol:
            return None

        # Clean up elements in row
        for i in range(len(row)):
            # remove whitespace
            row[i] = re.sub('^[\\s#]*', '', row[i])
            row[i] = re.sub('\\s*$', '', row[i])

            # remove outer quotes
            m = re.search('"(.*)"', row[i])
            if m:
                row[i] = m.group(1)
            m = re.search("'(.*)'", row[i])
            if m:
                row[i] = m.group(1)

        # Parse face
        face = None
        if 'face' in self._index:
            if re.search('^top', row[self._index['face']], re.IGNORECASE):
                face = 'top'
            if re.search('^bot', row[self._index['face']], re.IGNORECASE):
                face = 'bot'
        elif 'mirror' in self._index:
            if row[self._index['mirror']].lower() != 'm':
                face = 'top'
            else:
                face = 'bot'

        # Parse x, y, and rotation
        x = None
        try:
            x = float(row[self._index['x']])
        except ValueError:
            pass
        y = None
        try:
            y = float(row[self._index['y']])
        except ValueError:
            pass
        rotation = None
        try:
            rotation = float(row[self._index['rotation']])
        except ValueError:
            pass

        return {
            'reference designator': row[self._index['reference designator']],
            'face': face,
            'x': x,
            'y': y,
            'rotation': rotation,
        }

    def get_data(self, refd):
        if self._index is None:
            return None

        # Find the matching row in the table
        with open(self._path, 'r') as f:
            for i, line in enumerate(f):
                # Skip to the start of the table
                if i <= self._header_loc:
                    continue

                # Stop searching when the end of the table is reached
                if re.search('\\$PART_SECTION_END\\$', line):
                    return

                # Parse a new row
                result = self._parse_row(line)
                if result is None:
                    continue
                if refd != result['reference designator']:
                    continue
                return {key: val for key, val in result.items() if key != 'reference designator'}

        # Reached EOF
        return None

    def __iter__(self):
        self._line_offset = 1
        return self

    def __next__(self):
        if self._index is None:
            raise StopIteration
        
        # Find the next row in the table
        with open(self._path, 'r') as f:
            for i, line in enumerate(f):
                # Skip until the correct line
                if i < self._header_loc + self._line_offset:
                    continue
                
                # Stop iteration when the end of the table is reached
                if re.search('\\$PART_SECTION_END\\$', line):
                    raise StopIteration

                # Parse a new row
                self._line_offset += 1
                result = self._parse_row(line)
                if result is not None:
                    return result

        # Reached EOF
        raise StopIteration


class PickTester(Pick):
    def __init__(self, path):
        super().__init__(path)

    def _parse_row_errors(self, line):
        try:
            row = qsplit(line, self._splitter)
        except ValueError:
            return 'unenclosed quotes'

        if len(row) != self._ncol:
            return 'incorrect column count'

        # Otherwise, no errors
        return None

    def __next__(self):
        if self._index is None:
            raise StopIteration

        # Find the next row in the table
        with open(self._path, 'r') as f:
            for i, line in enumerate(f):
                # Skip until the correct line
                if i < self._header_loc + self._line_offset:
                    continue
                
                # Stop iteration when the end of the table is reached
                if re.search('\\$PART_SECTION_END\\$', line):
                    raise StopIteration

                # Parse a new row
                self._line_offset += 1
                err = self._parse_row_errors(line)
                if err is not None:
                    return {'line number': i + 1, 'error': err}

        # Reached EOF
        raise StopIteration

# sml_parser.py
# Author: Riley Mann
#
# Created on 10 Dec 2026

import os
import re

class SMLParser:
    def __init__(self, path):
        self.path = path

    def find_tables(self):
        if self.path is None:
            return []

        tables = []
        with open(self.path, 'r') as f:
            # Find table name
            tablename = None
            line = f.readline()
            while line:
                m = re.search('^=.*\\s+(\\S+)\\s+side', line, re.IGNORECASE)
                if m:
                    tablename = m.group(1)
                    break
                line = f.readline()

            # Find the start of the table
            x = f.tell()
            line = f.readline()
            while line:
                if re.search('^#sml-table\\(', line):
                    break
                x = f.tell()
                line = f.readline()
            f.seek(x)

            # Find the end of the table
            print('\nTABLE')
            start, n = SMLParser._find_code_chunk(f)
            f.seek(start)
            print(f.read(n))

            print('\nGROUP')
            f.seek(start)
            f.read(1)
            start, n = SMLParser._find_code_chunk(f)
            f.seek(start)
            print(f.read(n))

            print('\nROW')
            f.seek(start)
            f.read(1)
            start, n = SMLParser._find_code_chunk(f)
            f.seek(start)
            print(f.read(n))
        return tables

    def _find_code_chunk(f):
        chunk_delimiters = (',', ':')  # other than space characters
        typ_blocks = {
            'str': ('"', '"'),
            'label': ('<', '>'),
            'math': ('$', '$'),
            'lang': ('```', '```'),
            'raw': ('`', '`'),
            'code': ('{', '}'),
            'content': ('[', ']'),
            'arrdict': ('(', ')'),
        }
        inescapable_blocks = ('lang', 'raw')
        innermost_blocks = ('str', 'label', 'math', 'lang', 'raw')
        uncommentable_blocks = ('str', 'lang', 'raw')
        loupe_n = 3

        # Loupe object for looking through a file
        class Loupe:
            def __init__(self, file):
                self.f = file
                self.text = ''
                self.x = 0

            def expand(self, amount):
                self.text += self.f.read(amount)

            def move(self, amount):
                self.text = self.text[amount:] + self.f.read(amount)
                self.x += amount

            def see(self, msg):
                if self.text[:len(msg)] == msg:
                    return True
                return False

        # Scan text for a chunk
        start = None
        loupe = Loupe(f)
        loupe.expand(loupe_n)
        comment = False
        blockcomment = False
        block_queue = []
        while loupe:
            current_block = block_queue[-1] if len(block_queue) > 0 else None
            if comment:
                if loupe.see('\n'):
                    comment = False
                    loupe.move(1)
                    continue
            elif blockcomment:
                if loupe.see('*/'):
                    blockcomment = False
                    loupe.move(2)
                    continue
            else:
                if loupe.see('\\') and current_block not in inescapable_blocks:
                    loupe.move(2)
                    continue
                if loupe.see('//') and current_block not in uncommentable_blocks:
                    comment = True
                    loupe.move(2)
                    continue
                elif loupe.see('/*') and current_block not in uncommentable_blocks:
                    blockcomment = True
                    loupe.move(2)
                    continue
                else:
                    # Try exiting a block
                    if len(block_queue) > 0:
                        _, exitcode = typ_blocks[block_queue[-1]]
                        if loupe.see(exitcode):
                            exited_block = block_queue.pop()
                            loupe.move(len(exitcode))
                            if len(block_queue) == 0:
                                return start, loupe.x
                            continue

                    # Otherwise, try entering a block
                    if current_block not in innermost_blocks:
                        success = False
                        for blockname, syntax in typ_blocks.items():
                            entercode, _ = syntax
                            if loupe.see(entercode):
                                block_queue.append(blockname)
                                if len(block_queue) == 1:
                                    start = f.tell() - len(loupe.text.encode('utf-8'))
                                    loupe.x = 0
                                loupe.move(len(entercode))
                                success = True
                                break
                        if success:
                            continue

            # If nothing was caught move the loupe one character
            loupe.move(1)

        return None

    def _find_code_chunk_new(f):
        delimiters = (',', ':')  # other than spaces and comments
        typ_blocks = {
            'str': ('"', '"'),
            'label': ('<', '>'),
            'math': ('$', '$'),
            'lang': ('```', '```'),
            'raw': ('`', '`'),
            'code': ('{', '}'),
            'content': ('[', ']'),
            'arrdict': ('(', ')'),
        }
        inescapable_blocks = ('lang', 'raw')
        innermost_blocks = ('str', 'label', 'math', 'lang', 'raw')
        uncommentable_blocks = ('str', 'lang', 'raw')
        loupe_n = 3

        # Loupe object for looking through a file
        class Loupe:
            def __init__(self, file):
                self.f = file
                self.text = ''
                self.x = 0

            def expand(self, amount):
                self.text += self.f.read(amount)

            def move(self, amount):
                self.text = self.text[amount:] + self.f.read(amount)
                self.x += amount

            def see(self, msg):
                if self.text[:len(msg)] == msg:
                    return True
                return False

        # Scan text for a chunk
        handle_escapes = True
        handle_comments = True
        start = None
        loupe = Loupe(f)
        loupe.expand(loupe_n)
        in_comment = False
        in_blockcomment = False
        block_queue = []
        while loupe:
            # Handle comment exiting
            if in_comment:
                if loupe.see('\n'):
                    in_comment = False
                loupe.move(1)
                continue
            if in_blockcomment:
                if loupe.see('*/'):
                    blockcomment = False
                    loupe.move(2)
                else:
                    loupe.move(1)
                continue

            # Handle comments:
            if handle_comments:
                if loupe.see('//'):
                    in_comment = True
                    loupe.move(2)
                    continue
                if loupe.see('/*'):
                    in_blockcomment = True
                    loupe.move(2)
                    continue

            # Skip leading spaces and delimiters
            if start is None:
                if loupe.text[0].isspace():
                    loupe.move(1)
                    continue
                found_delimiter = False
                for delimiter in delimiters:
                    if loupe.see(delimiter):
                        loupe.move(len(delimiter))
                        found_delimiter = True
                        break
                if found_delimiter:
                    continue

            # Ignore escape characters and the following character
            if handle_escapes:
                if loupe.see('\\'):
                    if start is None:
                        start = f.tell() - len(loupe.text.encode('utf-8'))
                        loupe.x = 0
                    loupe.move(2)
                current_block = block_queue[-1] if len(block_queue) > 0 else None

                # Try exiting a block
                if len(block_queue) > 0:
                    _, exitcode = typ_blocks[block_queue[-1]]
                    if loupe.see(exitcode):
                        exited_block = block_queue.pop()
                        loupe.move(len(exitcode))
                        if len(block_queue) == 0:
                            return start, loupe.x
                        continue

                # Otherwise, try entering a block
                if current_block not in innermost_blocks:
                    success = False
                    for blockname, syntax in typ_blocks.items():
                        entercode, _ = syntax
                        if loupe.see(entercode):
                            block_queue.append(blockname)
                            if len(block_queue) == 1:
                                start = f.tell() - len(loupe.text.encode('utf-8'))
                                loupe.x = 0
                            loupe.move(len(entercode))
                            success = True
                            break
                    if success:
                        continue

            # If nothing was caught move the loupe one character
            loupe.move(1)

        return None

    class _Table:
        def __init__(self, path, name, start, stop):
            self._path = path
            self._name = name
            self._start = start
            self._stop = stop

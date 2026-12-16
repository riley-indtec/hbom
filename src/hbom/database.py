# database.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

import sqlite3

class Database:
    def __init__(self, path):
        self._db = self._database_init(path)

    def _database_init(self, path):
        # Connect to database
        print(f"connecting to database '{colorize(path, 'path')}'")
        db = sqlite3.connect(path)

        # Create pkgmem table
        try:
            db.execute('''
                CREATE TABLE pkgmem (
                    id TEXT NOT NULL UNIQUE,
                    desc TEXT,
                    pkg TEXT,
                    pkgtype TEXT
                )''')
            print(f"created new table '{colorize('pkgmem', 'value')}' in database")
        except sqlite3.OperationalError:
            pass

        # Create feedmem table
        try:
            db.execute('''
                CREATE TABLE feedmem (
                    pkg TEXT NOT NULL UNIQUE,
                    feedtype TEXT
                )''')
            print(f"created new table '{colorize('feedmem', 'value')}' in database")
        except sqlite3.OperationalError:
            pass

        return db

    def close(self):
        self._db.close()

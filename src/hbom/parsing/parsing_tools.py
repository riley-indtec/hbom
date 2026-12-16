# parsing_tools.py
# Author: Riley Mann
#
# Created on 10 Dec 2026

# Split a string at delimiter characters while keeping quoted text intact
# - if no delimiter is passed, text is split on whitespace
# - raises a ValueError for unenclosed quotes
def qsplit(line, delim=None):
    valid_quotes = ['"', "'"]  # characters that start and end quotes
    result = []
    word = ''
    escaped = False
    in_quote = None

    # Loop through the each character
    for c in line:
        # Append escaped characters
        if escaped:
            word += c
            escaped = False
            continue

        # Handle escapes
        if c == '\\':
            escaped = True
            continue

        if in_quote is not None:
            if c == in_quote:
                in_quote = None
            else:
                word += c
        else:
            if c in valid_quotes:
                in_quote = c
            elif delim is not None and c == delim:
                result.append(word)
                word = ''
            elif delim is None and c.isspace():
                if word != '':
                    result.append(word)
                    word = ''
            else:
                word += c

    # Fail if quote is incomplete
    if in_quote is not None:
        raise ValueError

    # Append the last word
    if delim is not None or word != '':
        result.append(word)

    return result


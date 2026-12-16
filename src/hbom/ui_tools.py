# ui.py
# Author: Riley Mann
#
# Created on 15 Dec 2026

from colorama import Fore

def color_as(s, mode=None):
    colormap = {
        'error': Fore.RED,
        'path': Fore.CYAN,
        'answer': Fore.GREEN,
        'value': Fore.YELLOW,
        'special': Fore.MAGENTA,
    }
    if mode is None:
        return s
    return f'{colormap[mode]}{s}{Fore.RESET}'

''' UI Prompts '''

def bool_prompt(prompt, optional=False):
    while True:
        ans = input("{} {}{} ('q' to quit): ".format(
            prompt,
            color_as('[y/n]', 'answer'),
            " ('none' to skip)" if optional else ''))
        if ans.lower() in ['q', 'quit']:
            self._close()
        if optional and ans.lower() in ['', 'none']:
            return None
        if ans.lower() in ['y', 'yes']:
            return True
        if ans.lower() in ['n', 'no']:
            return False
        print(f"{color_as('invalid answer', 'error')} '{ans}'")

def num_prompt(prompt, n, optional=False):
    while True:
        ans = input("{} {}{} ('q' to quit): ".format(
            prompt,
            color_as(f'[0-{n - 1}]', 'answer'),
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
        print(f"{color_as('invalid answer', 'error')} '{ans}'")

def options_prompt(prompt, options, optional=False):
    options = [option.lower() for option in options]
    while True:
        ans = input("{} {}{} ('q' to quit): ".format(
            prompt,
            color_as(options, 'answer'),
            " ('none' to skip)" if optional else ''))
        if ans.lower() in ['q', 'quit']:
            self._close()
        if optional and ans.lower() in ['', 'none']:
            return None
        if ans.lower() in options:
            return ans.lower()
        print(f"{color_as('invalid option', 'error')} '{ans}'")

def open_prompt(prompt, optional=False):
    ans = input("{}{} ('q' to quit): ".format(
        prompt,
        " ('none' to skip)" if optional else ''))
    if ans.lower() in ['q', 'quit']:
        self._close()
    if optional and ans.lower() in ['', 'none']:
        return None
    return ans

if __name__ == '__main__':
    ans = bool_prompt('bool prompt test', optional=True)
    print('answered', ans)

    ans = num_prompt('num prompt test', 4, optional=True)
    print('answered', ans)

    ans = options_prompt('options prompt test', ['thing one', 'thing two'], optional=True)
    print('answered', ans)

    ans = open_prompt('open prompt test', optional=True)
    print('answered', ans)

import curses

from core.engine import Engine


def main(stdscr) -> None:
    Engine(stdscr)


if __name__ == "__main__":
    curses.wrapper(main)
from __future__ import annotations

import time
import random
import curses

from core.board import Board
from tui.renderer import TUI

# sets the target update rate for both rendering and gravity
TICK: float = 1.0 / 60.0
# follows the standard points for clearing one through four rows
LINE_SCORES = {1: 40, 2: 100, 3: 300, 4: 1200}
# limits the input queue to commands the game understands
VALID_KEYS = frozenset("adsjkqrp")


class Engine:
    score: int
    board: Board
    ticks: int
    timer: int
    level: int
    lines_cleared: int
    piece_bag: list[str]
    next_tick_time: float
    renderer: TUI
    stdscr: curses.window

    def __init__(self, stdscr: curses.window) -> None:
        self.stdscr = stdscr

        curses.curs_set(0)
        self.stdscr.nodelay(True)
        self.stdscr.keypad(True)

        self.renderer = TUI(stdscr)

        self.restart()
        self.run()

    @property
    def time(self) -> float:
        return self.ticks * TICK

    def restart(self) -> None:
        self.score = 0
        self.board = Board()
        self.ticks = 0
        self.level = 0
        self.timer = 0
        self.lines_cleared = 0
        self.next_tick_time = time.perf_counter() + TICK

        # shuffling a full bag prevents long runs without a particular piece
        self.piece_bag = []
        self.fill_bag()

        self.start_timer()
        self.board.spawn_piece(self.grab_piece())

    def add_score(self, lines: int) -> None:
        self.score += LINE_SCORES.get(lines, 0) * (self.level + 1)

    def get_input(self) -> list[str]:
        inputs: list[str] = []

        # drains every queued keystroke so quick inputs are not lost between frames
        while (key := self.stdscr.getch()) != -1:
            command = chr(key)
            if command in VALID_KEYS:
                inputs.append(command)

        return inputs

    def wait(self) -> None:
        now = time.perf_counter()

        if not hasattr(self, "next_tick_time"):
            self.next_tick_time = now + TICK

        sleep_time = self.next_tick_time - now

        if sleep_time > 0:
            time.sleep(sleep_time)
        else:
            # drops missed frames instead of trying to replay a long delay
            self.next_tick_time = now

        self.next_tick_time += TICK
        self.ticks += 1

    def render(self) -> None:
        self.renderer.render(
            self.board.board,
            self.next_piece(),
            self.score,
            self.level,
            self.time,
        )

    def game_over(self) -> None:
        self.renderer.game_over(
            self.board.board,
            self.next_piece(),
            self.score,
            self.level,
            self.time,
        )

        while True:
            key = self.stdscr.getch()

            if key == ord("q"):
                raise SystemExit

            if key == ord("r"):
                self.restart()
                return

            time.sleep(TICK)

    def fill_bag(self) -> None:
        self.piece_bag = ["O", "I", "T", "L", "J", "S", "Z"]
        random.shuffle(self.piece_bag)

    def next_piece(self) -> str:
        if not self.piece_bag:
            self.fill_bag()
        return self.piece_bag[-1]

    def pause(self) -> None:
        self.renderer.pause(
            self.board.board,
            self.next_piece(),
            self.score,
            self.level,
            self.time,
        )

        while True:
            key = self.stdscr.getch()

            if key == ord("q"):
                raise SystemExit

            if key == ord("r"):
                self.restart()
                return

            if key == ord("p"):
                # restarts the frame schedule so resuming feels immediate
                self.next_tick_time = time.perf_counter() + TICK
                return

            time.sleep(TICK)

    def grab_piece(self) -> str:
        if not self.piece_bag:
            self.fill_bag()

        piece = self.piece_bag.pop()

        if not self.piece_bag:
            self.fill_bag()

        return piece

    def handle_level(self, lines: int) -> None:
        # increases a level each time the running total crosses ten lines
        if self.lines_cleared // 10 < (self.lines_cleared + lines) // 10:
            if self.level <= 20:
                self.level += 1
        self.lines_cleared += lines

    def handle_input(self, inputs: list[str]) -> bool:
        soft_dropped = False

        for cmd in inputs:
            if cmd == "r":
                self.restart()
                return False
            elif cmd == "p":
                self.pause()
                return False

            elif cmd == "q":
                raise SystemExit

            elif cmd == "s":
                # moves down twice to make a soft drop feel responsive
                if self.board.lower_piece():
                    self.score += 1
                    soft_dropped = True

                    if self.board.lower_piece():
                        self.score += 1

            elif cmd == "a":
                self.board.move_piece_left()

            elif cmd == "d":
                self.board.move_piece_right()

            elif cmd == "j":
                self.board.rotate_piece_left()

            elif cmd == "k":
                self.board.rotate_piece_right()

        return soft_dropped

    def start_timer(self) -> None:
        self.timer += max(3, 48 - self.level * 7)

    def run(self) -> None:
        while True:
            inputs = self.get_input()
            soft_dropped = False

            if inputs:
                soft_dropped = self.handle_input(inputs)

            if self.timer <= 0:
                if not soft_dropped:
                    if not self.board.lower_piece():
                        self.board.lock_board()

                        lines = self.board.clear_rows()
                        if lines:
                            self.handle_level(lines)
                            self.add_score(lines)

                        self.board.spawn_piece(self.grab_piece())
                        if self.board.game_over():
                            self.game_over()

                self.start_timer()
            else:
                self.timer -= 1

            self.render()
            self.wait()

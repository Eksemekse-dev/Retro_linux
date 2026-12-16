"""On-screen keyboard drawn over an X11 program."""
from __future__ import annotations

from .screen import HEIGHT, WIDTH

ENTER, BACKSPACE, TAB = 0xFF0D, 0xFF08, 0xFF09
PAGES = (
    ("1234567890", "qwertyuiop", "asdfghjkl-", "zxcvbnm./:"),
    ("!@#$%^&*()", "QWERTYUIOP", "ASDFGHJKL_", "ZXCVBNM,?="),
    ("1234567890", "+-*/=<>[]{", "}|\\'\";:`~ ", "@.,!?&#%$_"),
)
# label, keysym (None switches the page), width in columns
BOTTOM = (("ABC/!?", None, 2), ("Spacja", 0x20, 3), ("Usuń", BACKSPACE, 2),
          ("Tab", TAB, 1), ("Enter", ENTER, 2))
KEY_W, KEY_H = 62, 40
TOP = HEIGHT - 5 * KEY_H - 34
LEFT = (WIDTH - 10 * KEY_W) // 2


class Keyboard:
    def __init__(self) -> None:
        self.visible = False
        self.page = self.row = self.column = 0

    def keys(self, row: int) -> list:
        if row < 4:
            return [(c, ord(c), 1) for c in PAGES[self.page][row]]
        return list(BOTTOM)

    def press(self, button: str, send) -> None:
        """Handle a button while visible; send(keysym) types into the program."""
        if button in ("up", "down"):
            old = self.row
            self.row = (self.row + (1 if button == "down" else -1)) % 5
            # Stay under the same place on the screen across the wide keys.
            if old == 4:
                self.column = sum(k[2] for k in BOTTOM[:self.column])
            if self.row == 4:
                column, self.column = self.column, 0
                while column >= BOTTOM[self.column][2]:
                    column -= BOTTOM[self.column][2]
                    self.column += 1
        elif button in ("left", "right"):
            self.column = (self.column + (1 if button == "right" else -1)) % len(self.keys(self.row))
        elif button == "a":
            keysym = self.keys(self.row)[self.column][1]
            if keysym is None:
                self.page = (self.page + 1) % len(PAGES)
            else:
                send(keysym)
        elif button == "b":
            send(BACKSPACE)
        elif button == "x":
            send(0x20)
        elif button == "start":
            send(ENTER)
        elif button in ("l1", "r1"):
            self.page = (self.page + (1 if button == "r1" else -1)) % len(PAGES)

    def draw(self, screen) -> None:
        back, key, chosen = (16, 18, 28), (52, 58, 90), (255, 184, 60)
        screen.fill(back, 0, TOP, WIDTH, HEIGHT - TOP)
        for row in range(5):
            x = LEFT
            for column, (label, _, span) in enumerate(self.keys(row)):
                selected = row == self.row and column == self.column
                bg = chosen if selected else key
                fg = (20, 20, 28) if selected else (235, 236, 242)
                y = TOP + 4 + row * KEY_H
                screen.fill(bg, x + 2, y + 2, span * KEY_W - 4, KEY_H - 4)
                text_x = x + (span * KEY_W - screen.font.width(label, "normal")) // 2
                screen.text(text_x, y + 6, label, fg, bg)
                x += span * KEY_W
        screen.text(LEFT, HEIGHT - 28, "A wpisz  B usuń  Start Enter  Menu+Y schowaj",
                    (140, 146, 170), back, max_width=WIDTH - LEFT)

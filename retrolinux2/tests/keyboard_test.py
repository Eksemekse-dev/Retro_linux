import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))
from retroui import keyboard
from retroui.screen import Screen


class KeyboardTest(unittest.TestCase):
    def test_typing_with_the_pad(self):
        typed = []
        board = keyboard.Keyboard()
        board.press("a", typed.append)            # "1"
        board.press("right", typed.append)
        board.press("a", typed.append)            # "2"
        board.press("b", typed.append)            # backspace
        board.press("start", typed.append)        # enter
        self.assertEqual(typed, [ord("1"), ord("2"), keyboard.BACKSPACE, keyboard.ENTER])

    def test_pages_and_bottom_row(self):
        typed = []
        board = keyboard.Keyboard()
        board.press("r1", typed.append)
        board.press("a", typed.append)
        self.assertEqual(typed, [ord("!")])
        for _ in range(4):
            board.press("down", typed.append)
        board.press("a", typed.append)            # page switch key
        self.assertEqual(board.page, 2)
        for _ in range(12):                        # wraps around every row
            board.press("down", typed.append)
            board.press("right", typed.append)
            board.press("up", typed.append)
        self.assertEqual(len(typed), 1)

    def test_draws_without_error(self):
        screen = Screen.__new__(Screen)
        screen.pixels = bytearray(640 * 480 * 4)
        from retroui.screen import Font
        screen.font = Font()
        board = keyboard.Keyboard()
        board.draw(screen)
        self.assertTrue(any(screen.pixels))


if __name__ == "__main__":
    unittest.main()

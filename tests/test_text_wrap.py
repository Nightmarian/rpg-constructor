import unittest

from editor.text_wrap import wrap_text


def measure(text):
    return len(text) * 10


class WrapText(unittest.TestCase):

    def test_short_text_stays_on_one_line(self):
        self.assertEqual(wrap_text('1. Дверь (3, 4)', measure, 200), ['1. Дверь (3, 4)'])

    def test_long_text_goes_to_next_lines_by_words(self):
        lines = wrap_text('1. Очень длинное название события (3, 4)', measure, 150, 5)
        self.assertGreater(len(lines), 1)
        self.assertTrue(all(measure(line) <= 150 for line in lines))
        self.assertEqual(' '.join(lines), '1. Очень длинное название события (3, 4)')

    def test_long_word_is_split_by_letters(self):
        lines = wrap_text('Абвгдеёжзийклмнопрстуфх', measure, 100, 5)
        self.assertTrue(all(measure(line) <= 100 for line in lines))
        self.assertEqual(''.join(lines), 'Абвгдеёжзийклмнопрстуфх')

    def test_too_many_lines_end_with_ellipsis(self):
        lines = wrap_text('слово ' * 40, measure, 100, 3)
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[-1].endswith('\u2026'))
        self.assertTrue(all(measure(line) <= 100 for line in lines))

    def test_empty_text(self):
        self.assertEqual(wrap_text('', measure, 100), [''])

    def test_tiny_width_does_not_hang(self):
        self.assertTrue(wrap_text('Абв', measure, 1, 3))


if __name__ == '__main__':
    unittest.main()

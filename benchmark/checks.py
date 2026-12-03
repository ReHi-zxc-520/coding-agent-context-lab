"""Independent acceptance tests executed in a fresh interpreter by grade.py."""
import importlib.util
import sys
import unittest


class Windowed(unittest.TestCase):
    def test_empty_tuple(self):
        self.assertEqual(list(candidate.windowed((), 2)), [])

    def test_empty_single_pass_iterator(self):
        self.assertEqual(list(candidate.windowed(iter(()), 5, "x", 3)), [])

    def test_zero_width(self):
        self.assertEqual(list(candidate.windowed((), 0)), [()])
        self.assertEqual(list(candidate.windowed([1], 0)), [()])

    def test_short_nonempty_input(self):
        self.assertEqual(list(candidate.windowed(iter([8]), 3, "!")), [(8, "!", "!")])

    def test_last_window(self):
        self.assertEqual(list(candidate.windowed(range(4), 3, "x", 2)), [(0, 1, 2), (2, 3, "x")])

    def test_lazy_and_one_shot(self):
        consumed = []
        def stream():
            for i in range(6):
                consumed.append(i)
                yield i
        result = candidate.windowed(stream(), 2)
        self.assertEqual(consumed, [])
        self.assertEqual(next(result), (0, 1))
        self.assertEqual(consumed, [0, 1])

    def test_invalid_arguments(self):
        for width, step in [(-1, 1), (2, 0)]:
            with self.subTest(width=width, step=step), self.assertRaises(ValueError):
                list(candidate.windowed([], width, step=step))


class FalsyError(Exception):
    def __bool__(self):
        return False


class BadRepr:
    def __repr__(self):
        raise RuntimeError("unexpected repr")


class Singleton(unittest.TestCase):
    def test_short_uses_supplied_instance(self):
        expected = FalsyError("missing")
        with self.assertRaises(FalsyError) as result:
            candidate.one([], too_short=expected)
        self.assertIs(result.exception, expected)

    def test_long_uses_supplied_instance(self):
        expected = FalsyError("extra")
        for fn in [candidate.one, candidate.only]:
            with self.subTest(fn=fn.__name__):
                with self.assertRaises(FalsyError) as result:
                    fn([1, 2], too_long=expected)
                self.assertIs(result.exception, expected)

    def test_no_repr_for_custom_error(self):
        expected = KeyError("more than one")
        for fn in [candidate.one, candidate.only]:
            with self.subTest(fn=fn.__name__):
                with self.assertRaises(KeyError) as result:
                    fn(iter([BadRepr(), BadRepr()]), too_long=expected)
                self.assertIs(result.exception, expected)

    def test_default_error_message(self):
        for fn in [candidate.one, candidate.only]:
            with self.subTest(fn=fn.__name__):
                with self.assertRaises(ValueError) as result:
                    fn([1, 2])
                self.assertEqual(str(result.exception), "Expected exactly one item in iterable, but got 1, 2, and perhaps more.")
        with self.assertRaisesRegex(ValueError, "too few items"):
            candidate.one([])

    def test_nonerror_results(self):
        value = object()
        self.assertIs(candidate.one(iter([value])), value)
        self.assertIs(candidate.only([value]), value)
        self.assertIs(candidate.only([], default=value), value)
        self.assertIsNone(candidate.only([]))

    def test_stops_after_second_element(self):
        def stream():
            yield 4
            yield 7
            self.fail("third element consumed")
        with self.assertRaises(ValueError):
            candidate.only(stream())


if __name__ == "__main__":
    task, source = sys.argv[1:]
    spec = importlib.util.spec_from_file_location("candidate", source)
    candidate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase({"windowed": Windowed, "singleton": Singleton}[task])
    sys.exit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)

"""Run Paydence's complete repeatable validation suite."""

import unittest

from qa_randomized import run_qa


if __name__ == "__main__":
    tests = unittest.defaultTestLoader.discover(".", pattern="test*.py")
    result = unittest.TextTestRunner(verbosity=2).run(tests)
    qa_summary = run_qa()
    raise SystemExit(0 if result.wasSuccessful() and qa_summary["tests_failed"] == 0 else 1)

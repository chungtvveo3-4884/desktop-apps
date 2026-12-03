#!/usr/bin/env python3
"""Run the Seller Toolkit test suite and print a one-line summary.

Usage: python3 tests/run_tests.py
Exit code 0 only when every test passes.
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

loader = unittest.TestLoader()
suite = loader.discover(HERE, pattern="test_*.py")
runner = unittest.TextTestRunner(verbosity=1)
result = runner.run(suite)
print(f"\n{result.testsRun} tests, "
      f"{len(result.failures)} failures, {len(result.errors)} errors, "
      f"{len(result.skipped)} skipped")
sys.exit(0 if result.wasSuccessful() else 1)

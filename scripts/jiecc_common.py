#!/usr/bin/env python
# coding: utf-8
"""Helpers shared by the scripts that run jiecc.

  repo_root()          the repository root (the parent of scripts/)
  resolve_jiecc(path)  the jiecc executable: --jiecc PATH, then the JIECC
                       environment variable, then jiecc / jiecc.exe on PATH
  error_lines(text)    the "error:" lines of jiecc in a compile or run output
  MAX_JOBS             the upper limit of jiecc processes run at the same time

jiecc reports an error as "<file>:<line>.<column>: error: ..." (the file is
empty for an error that is not in a file, as in ":0.0: error: ..."), and a
usage error as "jiecc.exe: error: ..." (or jiecc, jiepp). error_lines() matches only these
forms, so a failure message of a test that happens to contain "error: " is
not taken for an error of jiecc. JiecUnit prints the location of a failure
as "<file>:<line>:", without a column. The file part must not start with a
space and must not contain a quote or ": ", so that a value in a failure
message ("    Which is: 'a.iec:1.0: error: x'") is not taken for a file; a
line of a test message that is exactly in the jiecc form still is.

Run this file with --self-test to check error_lines().
"""
import os
import re
import shutil
import sys

# Upper limit (and default) of the number of jiecc processes run at the same
# time. More concurrent jiecc processes made the antivirus scan of each new
# process overload the OS.
MAX_JOBS = 4

_ERROR_LINE_RE = re.compile(
    r'^(?:(?:(?!\s)(?:(?!: )[^\'"])+)?:\d+\.\d+|jie(?:cc|pp)(?:\.exe)?): error: ')


def repo_root():
    # type: () -> str
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _locate(value):
    # type: (str) -> str
    """The absolute path of an executable given as a path or a command name,
    or None. A relative path becomes absolute, because the scripts run jiecc
    from the repository root."""
    if os.path.isfile(value):
        return os.path.abspath(value)
    found = shutil.which(value)
    return os.path.abspath(found) if found else None


def resolve_jiecc(explicit):
    # type: (str) -> str
    """Return the jiecc executable, or exit with code 2 when it is not found.

    An explicit path (--jiecc) or the JIECC environment variable that does
    not name an executable is an error; it does not fall back to PATH."""
    for value, source in ((explicit, '--jiecc'),
                          (os.environ.get('JIECC'), 'the JIECC environment variable')):
        if value:
            found = _locate(value)
            if found:
                return found
            print('error: jiecc executable not found at {!r} (from {}).'.format(value, source),
                  file=sys.stderr)
            sys.exit(2)
    found = shutil.which('jiecc') or shutil.which('jiecc.exe')
    if found:
        return found
    print('error: jiecc executable not found. '
          'Specify it with --jiecc PATH, set the JIECC environment variable, '
          'or add jiecc to PATH.', file=sys.stderr)
    sys.exit(2)


def error_lines(text):
    # type: (str) -> list
    """The lines of text that report an error of jiecc (or its preprocessor)."""
    return [line for line in text.splitlines() if _ERROR_LINE_RE.match(line)]


def self_test():
    # type: () -> int
    errors = [
        # Taken from the output of Jiecc 9.6.0.
        "rt_div.iec:3.0: error: 0x40014002: (DIV 1 p.y); DIVISION_BY_ZERO",
        "rt_undef.iec:3.0: error: 0x40010801: later; UNDEFINED_SYMBOL",
        "src/jiecunit_config.iec:26.0: error: PP91: 'JiecUnit: the maximum number of tests is 512.'",
        "inc_err.iec:1.0: error: PP11: No such file or directory; 'nope.iec'",
        ":0.0: error: 0x50000007: 'jiepp.exe failed with exit code 1'; EXTERNAL_TOOL_ERROR",
        ":0.0: error: 0x50000001: 'nonexist.iec'; FILE_ERROR",
        "jiecc.exe: error: unrecognized arguments: --bogus",
        "C:\\work dir\\test\\test.iec:12.3: error: 0x44000004: ';'; INVALID_SYNTAX",
    ]
    not_errors = [
        "test/test.iec:9: Failure",
        "\t\trel_error: lreal;",
        "Fatal error: program 'test_twice' is already registered.",
        "Expected: has substring 'x: error: y'",
        "The absolute error must not be negative, but -0.5 was given.",
        "message: error: value 1.0 is out of range",
        "[  ERROR ] test_x",
        "    Which is: 'a.iec:1.0: error: x'",
        "  'a.iec:1.0: error: x'",
        "Expected: ('a.iec:1.0: error: x') <> (s), actual: 'x' vs 'x'",
        "message: a.iec:1.0: error: x",
    ]
    failed = [line for line in errors if not error_lines(line)]
    failed += [line for line in not_errors if error_lines(line)]
    for line in failed:
        print('FAIL: error_lines() misjudged: {!r}'.format(line))
    if failed:
        return 1
    print('OK: jiecc_common self-test passed.')
    return 0


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        sys.exit(self_test())
    print('usage: python scripts/jiecc_common.py --self-test', file=sys.stderr)
    sys.exit(2)

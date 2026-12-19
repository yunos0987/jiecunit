#!/usr/bin/env python
# coding: utf-8
"""Verify that every public assertion macro accepts an optional message argument.

For each public macro pair NAME / NAME_MSG declared in jiecunit.iec, this script
checks with the jiecc preprocessor (`jiecc -E`) that:

  NAME(v1..vK)             expands exactly like NAME_MSG(v1..vK, '')
  NAME(v1..vK, message)    expands exactly like NAME_MSG(v1..vK, message)

so the deprecated _MSG form and the new optional-message form stay equivalent.
It also verifies that:

  * every public assertion macro (EXPECT_*, ASSERT_*, FAIL, ADD_FAILURE) of
    jiecunit.iec is checked: it has a NAME_MSG alias, is listed in
    _NO_MSG_ALIAS_MACROS, or is listed in _NO_MESSAGE_MACROS (it takes no
    message argument), so a new macro cannot be left out unnoticed,

  * the expansion reports the call site's own source line (via __LINE__),
    not some other line,
  * the expansion passes the source text of each value argument, in order
    (NAME(v1, v2) passes <x>_text:='v1' and then <y>_text:='v2'), so that a
    failure shows each expression next to its own value, and
  * a wrong argument count is rejected, through one of three negative-case
    groups, guarded by a fourth positive-control group that is not itself
    counted among the negative cases verified:
      - _EXCESS_CASES: too many trailing arguments expands to the deliberate
        JIECUNIT_ASSERTION_TAKES_<lo>_OR_<hi>_ARGUMENTS syntax error.
      - _MISSING_CASES: too few required arguments is rejected by the
        preprocessor itself with a `PP34: Argument count mismatch` error.
      - _EMPTY_CASES: no arguments at all is accepted by the preprocessor
        but fails to compile with `jiecc -c`, reporting `INVALID_SYNTAX`.
      - _COMPILE_CONTROL: a positive control (a valid call using the same
        wrapper as _EMPTY_CASES) that must compile successfully; if it does
        not, every _EMPTY_CASES probe is skipped rather than verified,
        since a broken wrapper could otherwise make _EMPTY_CASES pass for
        the wrong reason.

Each jiecc run (6 in all) is bounded by --timeout (default: 300 seconds). A
run that times out is killed together with the processes jiecc started
(jiepp; see scripts/jiecc_common.py) and fails the check.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

# The sibling modules in scripts/ are imported by name; make that work also
# for "python -m scripts.<name>" and "python -I scripts/<name>.py".
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jiecc_common  # noqa: E402

_DEF_RE = re.compile(r'^\{#define\s+([A-Za-z_][A-Za-z0-9_]*)_MSG\(([^)]*)\)')
_TEXT_RE = re.compile(r"\w+_text:=(?:JiecTest_indexedText\(array_text:=)?'([^']*)'")

# Public assertion macros added without a deprecated NAME_MSG alias: (name,
# number of value arguments[, number of source texts]). Each is checked like
# a pair, against itself with an explicit empty message, and for the order of
# its source texts (the first arguments; by default all of them).
_NO_MSG_ALIAS_MACROS = [
    ('EXPECT_DOUBLE_EQ', 2),
    ('EXPECT_FLOAT_EQ', 2),
    ('ASSERT_DOUBLE_EQ', 2),
    ('ASSERT_FLOAT_EQ', 2),
    ('ASSERT_NO_FATAL_FAILURE', 1),
    ('EXPECT_NO_FATAL_FAILURE', 1),
    ('EXPECT_NEAR_ARRAY', 4, (0, 1, 3)),
    ('ASSERT_NEAR_ARRAY', 4, (0, 1, 3)),
    ('EXPECT_FLOAT_EQ_ARRAY', 3, 2),
    ('ASSERT_FLOAT_EQ_ARRAY', 3, 2),
    ('EXPECT_DOUBLE_EQ_ARRAY', 3, 2),
    ('ASSERT_DOUBLE_EQ_ARRAY', 3, 2),
    ('EXPECT_STR_CONTAINS', 2),
    ('ASSERT_STR_CONTAINS', 2),
    ('EXPECT_EQ', 2),
    ('ASSERT_EQ', 2),
    ('EXPECT_EQ_ARRAY_SINT', 3, 2),
    ('EXPECT_EQ_ARRAY_INT', 3, 2),
    ('EXPECT_EQ_ARRAY_DINT', 3, 2),
    ('EXPECT_EQ_ARRAY_LINT', 3, 2),
    ('EXPECT_EQ_ARRAY_INT32', 3, 2),
    ('EXPECT_EQ_ARRAY_INT64', 3, 2),
    ('EXPECT_EQ_ARRAY_USINT', 3, 2),
    ('EXPECT_EQ_ARRAY_UINT', 3, 2),
    ('EXPECT_EQ_ARRAY_UDINT', 3, 2),
    ('EXPECT_EQ_ARRAY_ULINT', 3, 2),
    ('EXPECT_EQ_ARRAY_UINT32', 3, 2),
    ('EXPECT_EQ_ARRAY_UINT64', 3, 2),
    ('EXPECT_EQ_ARRAY_REAL', 3, 2),
    ('EXPECT_EQ_ARRAY_LREAL', 3, 2),
    ('EXPECT_EQ_ARRAY_FLOAT', 3, 2),
    ('EXPECT_EQ_ARRAY_DOUBLE', 3, 2),
    ('EXPECT_EQ_ARRAY_BOOL', 3, 2),
    ('EXPECT_EQ_ARRAY_BYTE', 3, 2),
    ('EXPECT_EQ_ARRAY_WORD', 3, 2),
    ('EXPECT_EQ_ARRAY_DWORD', 3, 2),
    ('EXPECT_EQ_ARRAY_LWORD', 3, 2),
    ('EXPECT_EQ_ARRAY_BIT32', 3, 2),
    ('EXPECT_EQ_ARRAY_BIT64', 3, 2),
    ('EXPECT_EQ_ARRAY_TIME', 3, 2),
    ('EXPECT_EQ_ARRAY_DATE', 3, 2),
    ('EXPECT_EQ_ARRAY_TOD', 3, 2),
    ('EXPECT_EQ_ARRAY_DT', 3, 2),
    ('EXPECT_EQ_ARRAY_STRING', 3, 2),
    ('ASSERT_EQ_ARRAY_SINT', 3, 2),
    ('ASSERT_EQ_ARRAY_INT', 3, 2),
    ('ASSERT_EQ_ARRAY_DINT', 3, 2),
    ('ASSERT_EQ_ARRAY_LINT', 3, 2),
    ('ASSERT_EQ_ARRAY_INT32', 3, 2),
    ('ASSERT_EQ_ARRAY_INT64', 3, 2),
    ('ASSERT_EQ_ARRAY_USINT', 3, 2),
    ('ASSERT_EQ_ARRAY_UINT', 3, 2),
    ('ASSERT_EQ_ARRAY_UDINT', 3, 2),
    ('ASSERT_EQ_ARRAY_ULINT', 3, 2),
    ('ASSERT_EQ_ARRAY_UINT32', 3, 2),
    ('ASSERT_EQ_ARRAY_UINT64', 3, 2),
    ('ASSERT_EQ_ARRAY_REAL', 3, 2),
    ('ASSERT_EQ_ARRAY_LREAL', 3, 2),
    ('ASSERT_EQ_ARRAY_FLOAT', 3, 2),
    ('ASSERT_EQ_ARRAY_DOUBLE', 3, 2),
    ('ASSERT_EQ_ARRAY_BOOL', 3, 2),
    ('ASSERT_EQ_ARRAY_BYTE', 3, 2),
    ('ASSERT_EQ_ARRAY_WORD', 3, 2),
    ('ASSERT_EQ_ARRAY_DWORD', 3, 2),
    ('ASSERT_EQ_ARRAY_LWORD', 3, 2),
    ('ASSERT_EQ_ARRAY_BIT32', 3, 2),
    ('ASSERT_EQ_ARRAY_BIT64', 3, 2),
    ('ASSERT_EQ_ARRAY_TIME', 3, 2),
    ('ASSERT_EQ_ARRAY_DATE', 3, 2),
    ('ASSERT_EQ_ARRAY_TOD', 3, 2),
    ('ASSERT_EQ_ARRAY_DT', 3, 2),
    ('ASSERT_EQ_ARRAY_STRING', 3, 2),
]
# Public assertion macros that take no message argument, so they are neither
# a NAME / NAME_MSG pair nor in _NO_MSG_ALIAS_MACROS: (name, reason).
_NO_MESSAGE_MACROS = [
    ('EXPECT_FATAL_FAILURE', 'its second argument is the expected text of the failure'),
    ('EXPECT_NONFATAL_FAILURE', 'its second argument is the expected text of the failure'),
]
# The public assertion macros of jiecunit.iec; each must be checked above or
# listed in _NO_MESSAGE_MACROS (see _check_registration).
_PUBLIC_ASSERTION_RE = re.compile(r'^\{#define\s+((?:EXPECT|ASSERT)_[A-Z0-9_]*|FAIL|ADD_FAILURE)\(')

_MESSAGE = "'a, b (c)'"
_VALUES = ['v1', 'v2', 'v3', 'v4']

# [M5] Too-many-argument probes: (expression, lo, hi).
# lo/hi are the correct min/max *total* argument counts for the macro under
# test, and must match the (lo, hi) pair the macro's _JIECUNIT_BAD_ARGC_ call
# reports. These all preprocess successfully and expand to the sentinel.
_EXCESS_CASES = [
    ("EXPECT_TRUE(a, b, c)", 1, 2),
    ("EXPECT_EQ_INT(1, 2, 3, 4)", 2, 3),
    ("EXPECT_EQ_INT(1, 1, 2, 3, 4, 5)", 2, 3),
    ("EXPECT_EQ_INT(1, 2, 3, 4, 5, 6, 7, 8, 9)", 2, 3),
    ("EXPECT_EQ_INT(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16)", 2, 3),
    ("EXPECT_EQ_INT(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18)", 2, 3),
    ("EXPECT_NEAR(1.0, 2.0, 0.1, 'm', 9)", 3, 4),
    ("FAIL('a', 'b')", 0, 1),
    ("FAIL('a', 'b', 'c', 'd')", 0, 1),
    ("ADD_FAILURE('a', 'b')", 0, 1),
]

# [M7] Too-few-argument probes. The public macros declare their required
# parameters by name, so jiecc rejects these in the preprocessor itself (PP34)
# and each one needs its own `jiecc -E` run that is expected to fail.
_MISSING_CASES = [
    "EXPECT_EQ_INT(1)",
    "EXPECT_NEAR(1.0, 2.0)",
]

# [M8] Empty-argument probes. `EXPECT_TRUE()` passes one empty argument, which
# satisfies the preprocessor but expands to `actual:=,`, so it is caught by
# `jiecc -c` at the call site instead.
_EMPTY_CASES = [
    "EXPECT_TRUE()",
    "EXPECT_FALSE()",
]

# [M8] Positive control: the same wrapper with a valid call must compile, so a
# broken wrapper cannot make _EMPTY_CASES pass for the wrong reason.
_COMPILE_CONTROL = "EXPECT_FALSE(b)"


def _collect_pairs(header):
    pairs = []
    with open(header, encoding='utf-8') as f:
        for line in f:
            m = _DEF_RE.match(line)
            if m:
                name = m.group(1)
                params = [p.strip() for p in m.group(2).split(',') if p.strip()]
                pairs.append((name, len(params) - 1))
    return pairs


def _check_registration(header, pairs):
    """Return the problems of the lists of checked macros: a public assertion
    macro of jiecunit.iec that no list covers (it would not be checked at
    all), and a listed name that jiecunit.iec does not define."""
    defined = set()
    with open(header, encoding='utf-8') as f:
        for line in f:
            m = _PUBLIC_ASSERTION_RE.match(line)
            if m:
                defined.add(m.group(1))
    paired = {name for name, _ in pairs}
    paired |= {name + '_MSG' for name in paired}
    listed = {entry[0] for entry in _NO_MSG_ALIAS_MACROS}
    no_message = {name for name, _ in _NO_MESSAGE_MACROS}
    problems = []
    for name in sorted(defined - paired - listed - no_message):
        problems.append(
            '{}: public assertion macro is not checked; add it to _NO_MSG_ALIAS_MACROS '
            '(or to _NO_MESSAGE_MACROS if it takes no message argument)'.format(name))
    for name in sorted((listed | no_message) - defined):
        problems.append('{}: listed in this script but not defined in jiecunit.iec'.format(name))
    for name in sorted((listed | no_message) & paired):
        problems.append('{}: has a _MSG alias, so it must not be listed in this script'.format(name))
    return problems


def _probe_source(pairs, negatives):
    # type: (list, list) -> tuple
    """Build the probe source. Returns (text, line_of_key) where line_of_key
    maps each probe key to the 1-based source line of its expression."""
    lines = ['{#include <jiecunit.iec>}']
    line_of_key = {}

    def _emit(key, expr):
        lines.append('PROBE_BEGIN_{}'.format(key))
        lines.append(expr)
        line_of_key[key] = len(lines)  # 1-based line number of expr
        lines.append('PROBE_END_{}'.format(key))

    for i, (name, arity) in enumerate(pairs):
        args = ', '.join(_VALUES[:arity])
        for kind, expr in (
                ('new_no_msg', '{}({})'.format(name, args)),
                ('old_no_msg', '{}({}{}'.format(name + '_MSG', args + ', ' if args else '', "''") + ')'),
                ('new_msg', '{}({}{})'.format(name, args + ', ' if args else '', _MESSAGE)),
                ('old_msg', '{}({}{})'.format(name + '_MSG', args + ', ' if args else '', _MESSAGE))):
            _emit('{}_{}'.format(i, kind), expr)

    for i, (name, arity) in enumerate(e[:2] for e in _NO_MSG_ALIAS_MACROS):
        args = ', '.join(_VALUES[:arity])
        for kind, expr in (
                ('no_msg', '{}({})'.format(name, args)),
                ('empty_msg', '{}({}{})'.format(name, args + ', ' if args else '', "''"))):
            _emit('x{}_{}'.format(i, kind), expr)

    for j, (expr, lo, hi) in enumerate(negatives):
        _emit('neg_{}'.format(j), expr)

    return '\n'.join(lines) + '\n', line_of_key


def _split_blocks(text):
    blocks = {}
    key = None
    buf = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('PROBE_BEGIN_'):
            key = s[len('PROBE_BEGIN_'):]
            buf = []
        elif s.startswith('PROBE_END_'):
            if key is not None:
                blocks[key] = '\n'.join(x for x in (b.strip() for b in buf) if x)
            key = None
        elif key is not None:
            buf.append(line)
    return blocks


class JieccTimeout(Exception):
    """A jiecc run did not end within --timeout (it has been killed together
    with jiepp)."""


def _run_jiecc(cmd, timeout):
    # type: (list, int) -> subprocess.CompletedProcess
    """Run jiecc with stdout and stderr read apart (as text). A run that does
    not end within timeout is killed together with the processes it started
    (jiepp), and raises JieccTimeout: its partial output must not be judged."""
    out, err, code = jiecc_common.run(cmd, timeout, stderr=subprocess.PIPE)
    if code is None:
        raise JieccTimeout('{} timed out after {}s'.format(subprocess.list2cmdline(cmd), timeout))
    return subprocess.CompletedProcess(cmd, code, _text(out), _text(err))


def _text(raw):
    # type: (bytes) -> str
    """Decode like subprocess.run(text=True, encoding='utf-8', errors='replace')."""
    text = (raw or b'').decode('utf-8', errors='replace')
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _run_jiecc_preprocess(jiecc, root, probe_path, timeout):
    return _run_jiecc(
        [jiecc, '-E', probe_path, '-I', root, '-I', os.path.join(root, 'sys')], timeout)


def _write(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def _run_jiecc_compile(jiecc, root, path, out_xml, timeout):
    return _run_jiecc(
        [jiecc, '-c', path, '-I', root, '-I', os.path.join(root, 'sys'),
         '-o', out_xml], timeout)


# Line number the probed expression sits on in each generated probe file.
_MISSING_PROBE_LINE = 2
_EMPTY_PROBE_LINE = 3


def _compile_probe(expr):
    """A minimal compilable test whose assertion sits on _EMPTY_PROBE_LINE."""
    return ('{#include <jiecunit.iec>}\n'
            'TEST_S(t)\n'
            '%s;\n'
            'EOT();\n'
            'END_TEST_S\n' % expr)


def _check_missing_cases(jiecc, root, tmpdir, timeout):
    """[M7] Too few arguments must be rejected by the preprocessor (PP34)."""
    out = []
    for j, expr in enumerate(_MISSING_CASES):
        path = os.path.join(tmpdir, 'missing_{}.iec'.format(j))
        _write(path, '{#include <jiecunit.iec>}\n%s\n' % expr)
        proc = _run_jiecc_preprocess(jiecc, root, path, timeout)
        where = ':{}.'.format(_MISSING_PROBE_LINE)
        if proc.returncode == 0:
            out.append('{}: expected `jiecc -E` to fail, but it succeeded'.format(expr))
        elif 'PP34' not in proc.stderr:
            out.append('{}: expected PP34 in stderr, got: {}'.format(
                expr, proc.stderr.strip()[:200]))
        elif where not in proc.stderr:
            out.append('{}: expected the error to point at line {}, got: {}'.format(
                expr, _MISSING_PROBE_LINE, proc.stderr.strip()[:200]))
    return out


def _check_empty_cases(jiecc, root, tmpdir, timeout):
    """[M8] An empty argument list must still fail at the call site.

    Returns (control_error, failures). control_error is None when the
    _COMPILE_CONTROL call compiled successfully; otherwise it is a
    description of why it did not, and failures is empty because every
    _EMPTY_CASES probe is skipped (not verified) rather than risking a
    false pass caused by a broken wrapper.
    """
    control = os.path.join(tmpdir, 'control.iec')
    _write(control, _compile_probe(_COMPILE_CONTROL))
    proc = _run_jiecc_compile(jiecc, root, control,
                              os.path.join(tmpdir, 'control.xml'), timeout)
    if proc.returncode != 0:
        control_error = 'control {}: expected `jiecc -c` to succeed, got: {}'.format(
            _COMPILE_CONTROL, proc.stderr.strip()[:200])
        return control_error, []

    out = []
    where = ':{}.'.format(_EMPTY_PROBE_LINE)
    for j, expr in enumerate(_EMPTY_CASES):
        path = os.path.join(tmpdir, 'empty_{}.iec'.format(j))
        _write(path, _compile_probe(expr))
        proc = _run_jiecc_compile(jiecc, root, path,
                                  os.path.join(tmpdir, 'empty_{}.xml'.format(j)), timeout)
        if proc.returncode == 0:
            out.append('{}: expected `jiecc -c` to fail, but it succeeded'.format(expr))
        elif 'INVALID_SYNTAX' not in proc.stderr:
            out.append('{}: expected INVALID_SYNTAX in stderr, got: {}'.format(
                expr, proc.stderr.strip()[:200]))
        elif where not in proc.stderr:
            out.append('{}: expected the error to point at line {}, got: {}'.format(
                expr, _EMPTY_PROBE_LINE, proc.stderr.strip()[:200]))
    return None, out


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--jiecc', default=None,
                        help='Path to the jiecc executable. '
                             'Falls back to the JIECC environment variable, '
                             'then to jiecc/jiecc.exe on PATH.')
    parser.add_argument('--timeout', type=int, default=300,
                        help='Timeout in seconds for each jiecc run (default: 300). '
                             'A run that times out is killed together with jiepp '
                             'and fails the check.')
    args = parser.parse_args()
    jiecc = jiecc_common.resolve_jiecc(args.jiecc)
    root = jiecc_common.repo_root()
    header = os.path.join(root, 'jiecunit.iec')

    pairs = _collect_pairs(header)
    if not pairs:
        print('error: no NAME_MSG macro pairs found in jiecunit.iec', file=sys.stderr)
        return 2
    registration_problems = _check_registration(header, pairs)
    if registration_problems:
        for problem in registration_problems:
            print('FAIL (registration) ' + problem)
        return 1

    probe_text, expr_line_of_key = _probe_source(pairs, _EXCESS_CASES)

    tmpdir = tempfile.mkdtemp(prefix='jiecunit_check_macros_')
    probe = os.path.join(tmpdir, 'probe.iec')
    try:
        with open(probe, 'w', encoding='utf-8', newline='\n') as f:
            f.write(probe_text)
        proc = _run_jiecc_preprocess(jiecc, root, probe, args.timeout)
        if proc.returncode != 0 or 'error:' in proc.stderr:
            print(proc.stdout[-2000:])
            print(proc.stderr[-2000:], file=sys.stderr)
            print('error: jiecc -E failed.', file=sys.stderr)
            return 1
        blocks = _split_blocks(proc.stdout)
        missing_failures = _check_missing_cases(jiecc, root, tmpdir, args.timeout)
        control_error, empty_failures = _check_empty_cases(jiecc, root, tmpdir, args.timeout)
    except JieccTimeout as e:
        print('error: {}.'.format(e), file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    failures = []
    line_check_failures = []
    line_checked = 0

    # [M6] __LINE__ verification: check the expansion's own line:=N marker
    # against the probe source's actual line number, before normalizing it
    # away for the equivalence comparison below.
    _LINE_RE = re.compile(r'line:=(\d+)')

    def _check_line(key):
        nonlocal line_checked
        body = blocks.get(key)
        if body is None:
            return
        m = _LINE_RE.search(body)
        if not m:
            return
        line_checked += 1
        actual = int(m.group(1))
        expected = expr_line_of_key[key]
        if actual != expected:
            line_check_failures.append(
                '{}: line:={} but the call site is on line {}'.format(key, actual, expected))

    for i, (name, arity) in enumerate(pairs):
        for kind in ('new_no_msg', 'old_no_msg', 'new_msg', 'old_msg'):
            _check_line('{}_{}'.format(i, kind))

    expected_line_checked = 4 * len(pairs)
    if line_checked != expected_line_checked:
        line_check_failures.append(
            'expected to verify __LINE__ for {} call sites but only found a '
            'line:= marker in {} (some probe blocks were missing one)'.format(
                expected_line_checked, line_checked))

    # Source texts: every value argument's text, in argument order.
    text_failures = []
    text_checked = 0
    for key, name, arity in (
            [('{}_new_no_msg'.format(i), n, a) for i, (n, a) in enumerate(pairs)]
            + [('{}_old_msg'.format(i), n + '_MSG', a) for i, (n, a) in enumerate(pairs)]
            + [('x{}_no_msg'.format(i), e[0], e[-1]) for i, e in enumerate(_NO_MSG_ALIAS_MACROS)]):
        body = blocks.get(key)
        if body is None:
            text_failures.append('{}: probe block missing'.format(name))
            continue
        texts = _TEXT_RE.findall(body)
        text_checked += 1
        # arity is the number of leading arguments with a text, or the
        # indexes of the arguments with a text.
        expected_texts = [_VALUES[i] for i in arity] if isinstance(arity, tuple) else _VALUES[:arity]
        if texts != expected_texts:
            text_failures.append('{}: source texts {} but expected {}'.format(
                name, texts, expected_texts))
    failures.extend('(source text) ' + f for f in text_failures)

    for i, (name, arity) in enumerate(e[:2] for e in _NO_MSG_ALIAS_MACROS):
        new = blocks.get('x{}_no_msg'.format(i))
        old = blocks.get('x{}_empty_msg'.format(i))
        if not new or not old:
            failures.append('{}: probe block missing or empty'.format(name))
            continue
        if _LINE_RE.sub('line:=#', new) != _LINE_RE.sub('line:=#', old):
            failures.append('{} (omitted message != empty message):\n  no msg: {}\n  empty: {}'.format(
                name, new.replace('\n', ' '), old.replace('\n', ' ')))

    for i, (name, arity) in enumerate(pairs):
        for kind in ('no_msg', 'msg'):
            new = blocks.get('{}_new_{}'.format(i, kind))
            old = blocks.get('{}_old_{}'.format(i, kind))
            if new is None or old is None:
                failures.append('{}: probe block missing ({})'.format(name, kind))
                continue
            if not new.strip() or not old.strip():
                failures.append('{}: probe block empty ({})'.format(name, kind))
                continue
            new_norm = _LINE_RE.sub('line:=#', new)
            old_norm = _LINE_RE.sub('line:=#', old)
            if new_norm != old_norm:
                failures.append('{} ({}):\n  new: {}\n  old: {}'.format(
                    name, kind, new.replace('\n', ' '), old.replace('\n', ' ')))

    # [M5] Negative (wrong-argument-count) cases.
    negative_failures = []
    for j, (expr, lo, hi) in enumerate(_EXCESS_CASES):
        key = 'neg_{}'.format(j)
        body = blocks.get(key)
        if body is None:
            negative_failures.append('{}: probe block missing'.format(expr))
            continue
        expected_marker = 'JIECUNIT_ASSERTION_TAKES_{}_OR_{}_ARGUMENTS'.format(lo, hi)
        if expected_marker not in body:
            negative_failures.append(
                '{}: expected {!r} in expansion, got: {}'.format(
                    expr, expected_marker, body.replace('\n', ' ')))

    negative_failures.extend(missing_failures)
    negative_failures.extend(empty_failures)

    total_neg = len(_EXCESS_CASES) + len(_MISSING_CASES) + len(_EMPTY_CASES)
    skipped = len(_EMPTY_CASES) if control_error else 0
    verified = total_neg - skipped

    if failures or line_check_failures or negative_failures or control_error:
        for f in failures:
            print('FAIL (equivalence) ' + f)
        for f in line_check_failures:
            print('FAIL (__LINE__) ' + f)
        if control_error:
            print('FAIL (control) ' + control_error)
        for f in negative_failures:
            print('FAIL (negative case) ' + f)
        print('{} of {} macros mismatched; {} __LINE__ mismatches; '
              '{} of {} negative cases failed.'.format(
                  len(failures), len(pairs), len(line_check_failures),
                  len(negative_failures), total_neg))
        if control_error:
            print('control failed; {} of {} negative cases verified, '
                  '{} skipped.'.format(verified, total_neg, skipped))
        return 1

    print('OK: every public assertion macro is checked or listed as taking no message '
          '({} without a message).'.format(len(_NO_MESSAGE_MACROS)))
    print('OK: {} macro pairs verified (optional message == _MSG form).'.format(len(pairs)))
    print('OK: {} expansions pass the source texts in argument order '
          '({} macros without a _MSG alias).'.format(text_checked, len(_NO_MSG_ALIAS_MACROS)))
    print('OK: {} __LINE__ call sites verified.'.format(line_checked))
    print('OK: {} of {} negative (wrong argument count) cases verified '
          '({} too many -> sentinel, {} too few -> PP34, {} empty -> '
          'compile error).'.format(
              total_neg, total_neg, len(_EXCESS_CASES), len(_MISSING_CASES),
              len(_EMPTY_CASES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python
# coding: utf-8
"""Compile and run the JiecUnit test suites with jiecc.

Compiles each suite for every requested target (to catch vendor-specific
compile errors) and, separately, interprets and runs each suite with the
jiecc jier interpreter (`jiecc --run`), parsing its stdout summary lines
to determine pass/fail/skip counts. It also runs scripts/check_macro_expansion.py
to verify that the optional-message assertion macros stay equivalent to their
deprecated *_MSG aliases, and scripts/check_golden.py to compare the output of
the cases under test/golden/ with their expected output (the format of
failures, the runner's handling of skips, timeouts and so on); the golden
phase also runs the --self-test of scripts/jiecunit_to_junit.py,
scripts/jiecc_common.py (including the timeout of a process tree), this
script and scripts/check_golden.py. --junit-dir
DIR writes the JUnit XML of each run to DIR/<suite>.xml.

JiecUnit requires Jiecc 9.4.0 or later (src/jiecunit_config.iec stops the
preprocessor with {#error} on older compilers). The exit code of
`jiecc --run` reflects the test result (JiecUnitMain calls halt after the
summary: 0 when every test passed, 1 on failures or a fatal registration
error). This script judges a run by its stdout summary lines and
additionally fails a run whose exit code is not 0.

The compile phase runs up to --jobs jiecc processes at the same time
(default and maximum: 4); the run and macro-check phases run one at a time,
and scripts/check_golden.py runs its cases up to 4 at a time.
Every compile and run passes -Werror and -Wundef.

An interpreted run whose UNDEFINED_SYMBOL error is only visible in the
output text is still possible, so this script also treats any error line of
jiecc ("<file>:<line>.<column>: error: ...", see scripts/jiecc_common.py) in
the compile/run output as a failure, independent of the process exit code.

The macro-check and golden phases run by default; pass --skip-macro-check or
--skip-golden to disable them. --compile-only and --run-only both skip these
two phases as well, since they are neither a compile nor a run step.

--max-cycles only bounds a run that never reaches the test summary: a run
normally stops earlier, when JiecUnitMain calls halt after the summary.
Note that jier runs only about 50 cycles a second, so the default of 100000
cycles would take about 33 minutes: a run that does not stop is in practice
ended by --timeout (default: 600 seconds) first.

--timeout bounds each jiecc process (a compile, a run, and each jiecc run
of the two scripts above, which get the value too). The whole of
scripts/check_macro_expansion.py is bounded by 10 times the value, and
scripts/check_golden.py by 20 times; each --self-test run by 120 seconds. A
process that times out is killed together with the processes it started
(jiecc starts jiepp; see scripts/jiecc_common.py), and a run that times out
still writes its JUnit XML (with --junit-dir) from the output read so far.

Usage:
  python scripts/run_tests.py
  python scripts/run_tests.py --jiecc /path/to/jiecc.exe
  python scripts/run_tests.py test/test.iec --targets OMRON,STD
  python scripts/run_tests.py --compile-only
  python scripts/run_tests.py --compile-only --jobs 2
  python scripts/run_tests.py --run-only --max-cycles 500
  python scripts/run_tests.py --skip-macro-check --skip-golden
  python scripts/run_tests.py --run-only --junit-dir build/junit
"""
import argparse
import concurrent.futures
import os
import re
import shutil
import sys
import tempfile

# The sibling modules in scripts/ are imported by name; make that work also
# for "python -m scripts.<name>" and "python -I scripts/<name>.py".
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jiecc_common  # noqa: E402
import jiecunit_to_junit  # noqa: E402

_DEFAULT_SUITES = ['test/test.iec', 'samples/sample.iec']
_DEFAULT_TARGETS = ['OMRON', 'KEYENCE', 'CODESYS', 'MITSUBISHI', 'STD']

# Warning flags passed to every compile and run. -Wundef is accepted by
# jiecc 9.4.0 and later, which JiecUnit requires anyway.
_WARNING_FLAGS = ['-Werror', '-Wundef']

# Bound of each --self-test run of the golden phase, in seconds. The self-test
# of jiecc_common.py waits for a timeout, up to about 17 seconds.
_SELF_TEST_TIMEOUT = 120

# The bound of scripts/check_macro_expansion.py is --timeout times this: it
# runs jiecc 6 times, each bounded by --timeout.
_MACRO_CHECK_TIMEOUT_FACTOR = 10

_RE_TESTS_RAN = re.compile(r'^\[========\] (\d+) tests ran\.')
_RE_PASSED = re.compile(r'^\[ PASSED \] (\d+) tests\.')
_RE_SKIPPED = re.compile(r'^\[ SKIPPED\] (\d+) tests\.')
_RE_FAILED_LINE = re.compile(r'\[ FAILED \]')
_RE_ERROR_LINE = re.compile(r'\[  ERROR \]')


def _suite_stem(suite):
    # type: (str) -> str
    return os.path.splitext(os.path.basename(suite))[0]


def output_stems(suites):
    # type: (list) -> dict
    """Map each suite to the name used for its compiled XML file.

    The name is the suite file name without the extension, so that the files
    of suites with different names are named <stem>.<target>.xml. When two
    different suites have the same file name in different directories (such as
    a/test.iec and b/test.iec), compiling them in parallel into one directory
    would write the same file; those suites use their path without the
    extension instead, with each path separator (and drive colon) replaced by
    "__" (for example a__test). A name made that way can be the name of
    another suite (a__test.iec next to a/test.iec and b/test.iec): the suite
    that keeps its file name keeps the name, and "__2", "__3", ... is added
    to the others, in the order of their paths, until no two different
    suites have the same name."""
    normalized = {}
    for suite in suites:
        normalized[suite] = os.path.normpath(suite)
    owners = {}
    for suite, path in normalized.items():
        owners.setdefault(_suite_stem(suite), set()).add(path)
    by_path = {}
    derived = set()
    for suite, path in normalized.items():
        stem = _suite_stem(suite)
        if len(owners[stem]) > 1:
            stem = re.sub(r'[\\/:]+', '__', os.path.splitext(path)[0]).strip('_')
            derived.add(path)
        by_path[path] = stem
    used = set()
    # The suites that keep their file name come first, so that they keep it.
    for path in sorted(by_path, key=lambda p: (p in derived, p)):
        stem = by_path[path]
        number = 1
        while stem in used:
            number += 1
            stem = '{}__{}'.format(by_path[path], number)
        used.add(stem)
        by_path[path] = stem
    return {suite: by_path[path] for suite, path in normalized.items()}


def compile_suite(jiecc, root, suite, target, outdir, timeout, flags, stem=None):
    # type: (str, str, str, str, str, int, list, str) -> tuple
    out_xml = os.path.join(outdir, '{}.{}.xml'.format(stem or _suite_stem(suite), target))
    cmd = [
        jiecc, '-c', suite,
        '-I', root,
        '-I', os.path.join(root, 'sys'),
        '-t', target,
        '-o', out_xml,
    ] + list(flags)
    raw, _, code = jiecc_common.run(cmd, timeout, cwd=root)
    if code is None:
        return False, 'timed out after {}s'.format(timeout)
    output = raw.decode('utf-8', errors='replace') if raw else ''
    # Older jiecc could exit 0 while still reporting an error (e.g. PP34
    # during -c), so the output is checked regardless of the exit code.
    error_lines = jiecc_common.error_lines(output)
    if code != 0:
        return False, output.strip() or 'exit code {}'.format(code)
    if error_lines:
        return False, (
            'exit code 0 but output contains jiecc error line(s) (jiecc can '
            'emit an XML file despite a preprocessing error):\n'
            + '\n'.join(error_lines))
    return True, ''


def write_junit(suite, output, junit_dir, stem=None):
    # type: (str, str, str, str) -> str
    """Write the JUnit XML of a run to <junit_dir>/<stem>.xml.

    stem is the name from output_stems(), so that two suites with the same
    file name in different directories do not write the same file; without
    it the suite file name without the extension is used.

    Returns '' on success, or a description of the problem (the XML could not
    be written, or the converter found a problem with the run)."""
    stem = stem or _suite_stem(suite)
    try:
        os.makedirs(junit_dir, exist_ok=True)
        xml, problems = jiecunit_to_junit.convert(output, stem)
        with open(os.path.join(junit_dir, stem + '.xml'), 'w',
                  encoding='utf-8', newline='\n') as f:
            f.write(xml)
    except Exception as e:  # report it as a failed run instead of a traceback
        return 'junit: could not write the XML: {}'.format(e)
    return '; '.join('junit: ' + p for p in problems)


def run_suite(jiecc, root, suite, max_cycles, timeout, flags, junit_dir=None, stem=None):
    # type: (str, str, str, int, int, list, str, str) -> tuple
    cmd = [
        jiecc, '--run', suite,
        '-I', root,
        '-I', os.path.join(root, 'sys'),
        '--max-cycles', str(max_cycles),
    ] + list(flags)
    raw, _, code = jiecc_common.run(cmd, timeout, cwd=root)
    output = raw.decode('utf-8', errors='replace') if raw else ''
    if code is None:
        # The JUnit XML of a timed out run is written from the output read
        # until the timeout.
        detail = 'timed out after {}s'.format(timeout)
        if junit_dir:
            junit_problem = write_junit(suite, output, junit_dir, stem)
            if junit_problem:
                detail += '\n' + junit_problem
        return False, detail
    lines = output.splitlines()
    if junit_dir:
        junit_problem = write_junit(suite, output, junit_dir, stem)
        if junit_problem:
            return False, junit_problem + '\n' + output

    error_lines = jiecc_common.error_lines(output)
    if error_lines:
        return False, 'output contains jiecc error line(s):\n' + '\n'.join(error_lines)

    ran = None
    passed = None
    skipped = 0
    for line in lines:
        m = _RE_TESTS_RAN.match(line)
        if m:
            ran = int(m.group(1))
            continue
        m = _RE_PASSED.match(line)
        if m:
            passed = int(m.group(1))
            continue
        m = _RE_SKIPPED.match(line)
        if m:
            skipped = int(m.group(1))
            continue

    if ran is None:
        return False, 'no "[========] N tests ran." line found in output:\n' + output
    if passed is None:
        return False, 'no "[ PASSED ] N tests." line found in output:\n' + output
    if any(_RE_FAILED_LINE.search(line) for line in lines):
        return False, 'output contains "[ FAILED ]":\n' + output
    if any(_RE_ERROR_LINE.search(line) for line in lines):
        return False, 'output contains "[  ERROR ]":\n' + output
    if passed + skipped != ran:
        return False, 'passed ({}) + skipped ({}) != ran ({})'.format(passed, skipped, ran)
    # jiecc --run exits 1 when a test failed (JiecUnitMain calls halt).
    if code != 0:
        return False, 'exit code {}:\n'.format(code) + output

    summary = '{} ran, {} passed, {} skipped'.format(ran, passed, skipped)
    return True, summary


def run_macro_check(jiecc, root, timeout):
    # type: (str, str, int) -> tuple
    script = os.path.join(root, 'scripts', 'check_macro_expansion.py')
    # timeout bounds each of its jiecc runs; the bound of the whole script
    # leaves room for all of them (6 runs), so that its own timeout reports
    # which run hung.
    cmd = [sys.executable, script, '--jiecc', jiecc, '--timeout', str(timeout)]
    raw, _, code = jiecc_common.run(cmd, timeout * _MACRO_CHECK_TIMEOUT_FACTOR, cwd=root)
    if code is None:
        return False, 'timed out after {}s'.format(timeout * _MACRO_CHECK_TIMEOUT_FACTOR)
    output = raw.decode('utf-8', errors='replace') if raw else ''
    if code != 0:
        return False, output.strip() or 'exit code {}'.format(code)
    ok_lines = [line for line in output.strip().splitlines() if line.startswith('OK:')]
    if ok_lines:
        return True, '; '.join(ok_lines)
    return True, output.strip().splitlines()[-1] if output.strip() else ''


def run_golden(jiecc, root, timeout):
    # type: (str, str, int) -> tuple
    # The JUnit converter and the error line check are tested here too: both
    # depend on the output format.
    for name in ('jiecunit_to_junit.py', 'jiecc_common.py', 'run_tests.py', 'check_golden.py'):
        raw, _, code = jiecc_common.run(
            [sys.executable, os.path.join(root, 'scripts', name), '--self-test'],
            _SELF_TEST_TIMEOUT, cwd=root)
        if code is None:
            return False, '{} --self-test timed out after {}s'.format(name, _SELF_TEST_TIMEOUT)
        if code != 0:
            return False, ((raw or b'').decode('utf-8', errors='replace').strip()
                           or '{} --self-test failed'.format(name))
    script = os.path.join(root, 'scripts', 'check_golden.py')
    cmd = [sys.executable, script, '--jiecc', jiecc, '--timeout', str(timeout)]
    raw, _, code = jiecc_common.run(cmd, timeout * 20, cwd=root)
    if code is None:
        return False, 'timed out after {}s'.format(timeout * 20)
    output = raw.decode('utf-8', errors='replace') if raw else ''
    if code != 0:
        return False, output.strip() or 'exit code {}'.format(code)
    lines = output.strip().splitlines()
    return True, lines[-1] if lines else ''


def self_test():
    # type: () -> int
    failed = []
    stems = output_stems(['test/test.iec', 'samples/sample.iec'])
    if stems != {'test/test.iec': 'test', 'samples/sample.iec': 'sample'}:
        failed.append('names without a collision changed: {!r}'.format(stems))
    stems = output_stems(['a/test.iec', 'b/test.iec', 'samples/sample.iec'])
    if len(set(stems.values())) != 3:
        failed.append('same file names in different directories collide: {!r}'.format(stems))
    if stems['a/test.iec'] != 'a__test' or stems['samples/sample.iec'] != 'sample':
        failed.append('unexpected names: {!r}'.format(stems))
    stems = output_stems(['test/test.iec', 'test/../test/test.iec'])
    if len(set(stems.values())) != 1 or stems['test/test.iec'] != 'test':
        failed.append('the same suite written twice must keep its name: {!r}'.format(stems))
    # A name made from the path must not be the name of another suite.
    stems = output_stems(['a/test.iec', 'b/test.iec', 'a__test.iec'])
    if len(set(stems.values())) != 3 or stems['a__test.iec'] != 'a__test' or stems['b/test.iec'] != 'b__test':
        failed.append('a name made from the path collides with another suite: {!r}'.format(stems))
    # The JUnit files of two suites with the same file name must not overwrite
    # each other.
    stems = output_stems(['a/test.iec', 'b/test.iec'])
    junit_dir = tempfile.mkdtemp(prefix='jiecunit_selftest_')
    try:
        for suite in sorted(stems):
            write_junit(suite, '', junit_dir, stems[suite])
        written = sorted(os.listdir(junit_dir))
        if written != ['a__test.xml', 'b__test.xml']:
            failed.append('JUnit files of suites with the same file name: {!r}'.format(written))
    finally:
        shutil.rmtree(junit_dir, ignore_errors=True)
    for line in failed:
        print('FAIL: ' + line)
    if failed:
        return 1
    print('OK: run_tests self-test passed.')
    return 0


def main():
    # type: () -> int
    if sys.argv[1:] == ['--self-test']:
        return self_test()
    parser = argparse.ArgumentParser(
        description='Compile and run the JiecUnit test suites with jiecc. '
                     'A run is judged by its stdout summary lines and also '
                     'fails when jiecc exits with a nonzero code (jiecc --run '
                     'exits 1 on test failures). Any error line of jiecc '
                     '("<file>:<line>.<column>: error: ..." or "jiecc: error: ...", '
                     'see scripts/jiecc_common.py) in the '
                     'compile/run output also fails the check, regardless of '
                     'the exit code. Compiles and runs pass -Werror and -Wundef. '
                     'Requires Jiecc 9.4.0 or later.')
    parser.add_argument('suites', nargs='*', default=_DEFAULT_SUITES,
                        help='Test suite files, relative to the repository root '
                             '(default: {})'.format(', '.join(_DEFAULT_SUITES)))
    parser.add_argument('--jiecc', default=None,
                        help='Path to the jiecc executable. '
                             'Falls back to the JIECC environment variable, '
                             'then to jiecc/jiecc.exe on PATH.')
    parser.add_argument('--max-cycles', type=int, default=100000,
                        help='Maximum scan cycles for jiecc --run (default: 100000). '
                             'A run normally stops earlier, at the halt after the '
                             'test summary. jier runs about 50 cycles a second, so '
                             'a run that does not stop is in practice ended by '
                             '--timeout first.')
    parser.add_argument('--targets', default=','.join(_DEFAULT_TARGETS),
                        help='Comma-separated list of compile targets '
                             '(default: {})'.format(','.join(_DEFAULT_TARGETS)))
    parser.add_argument('--outdir', default=None,
                        help='Directory for compiled XML output. '
                             'Default: a temporary directory, removed on exit.')
    parser.add_argument('--compile-only', action='store_true',
                        help='Only compile the suites; do not run them.')
    parser.add_argument('--run-only', action='store_true',
                        help='Only run the suites; do not compile them.')
    parser.add_argument('--skip-macro-check', action='store_true',
                        help='Skip the scripts/check_macro_expansion.py phase '
                             '(also skipped automatically when --compile-only '
                             'or --run-only is given).')
    parser.add_argument('--skip-golden', action='store_true',
                        help='Skip the scripts/check_golden.py phase '
                             '(also skipped automatically when --compile-only '
                             'or --run-only is given).')
    parser.add_argument('--junit-dir', default=None,
                        help='Also write the JUnit XML of each run to DIR/<suite>.xml '
                             '(scripts/jiecunit_to_junit.py).')
    parser.add_argument('--timeout', type=int, default=600,
                        help='Timeout in seconds for each jiecc invocation (default: 600)')
    parser.add_argument('--jobs', type=int, default=jiecc_common.MAX_JOBS,
                        help='Number of jiecc processes the compile phase runs at '
                             'the same time, 1 to {0} (default: {0}). The run '
                             'and macro-check phases always run one at a '
                             'time.'.format(jiecc_common.MAX_JOBS))
    args = parser.parse_args()

    if args.compile_only and args.run_only:
        print('error: --compile-only and --run-only are mutually exclusive.', file=sys.stderr)
        return 2
    if not 1 <= args.jobs <= jiecc_common.MAX_JOBS:
        print('error: --jobs must be between 1 and {}.'.format(jiecc_common.MAX_JOBS), file=sys.stderr)
        return 2

    jiecc = jiecc_common.resolve_jiecc(args.jiecc)
    root = jiecc_common.repo_root()
    targets = [t.strip() for t in args.targets.split(',') if t.strip()]
    # An empty list would compile nothing and still report success.
    if not args.run_only and not targets:
        print('error: --targets must name at least one target.', file=sys.stderr)
        return 2

    outdir = args.outdir
    cleanup_outdir = False
    if outdir is None:
        outdir = tempfile.mkdtemp(prefix='jiecunit_run_tests_')
        cleanup_outdir = True
    else:
        os.makedirs(outdir, exist_ok=True)

    results = []
    all_ok = True

    do_compile = not args.run_only
    do_run = not args.compile_only
    do_macro_check = not args.run_only and not args.compile_only and not args.skip_macro_check
    do_golden = not args.run_only and not args.compile_only and not args.skip_golden

    flags = list(_WARNING_FLAGS)

    try:
        if do_compile:
            jobs = [(suite, target) for suite in args.suites for target in targets]
            stems = output_stems(args.suites)
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs)
            try:
                futures = [
                    pool.submit(compile_suite, jiecc, root, suite, target, outdir,
                                args.timeout, flags, stems[suite])
                    for suite, target in jobs]
                # Collect in submission order so the table order does not
                # depend on which compile finishes first.
                for (suite, target), future in zip(jobs, futures):
                    ok, detail = future.result()
                    results.append(('compile', suite, target, ok, detail))
                    all_ok = all_ok and ok
            finally:
                # On Ctrl-C (or any other exception) do not start the queued
                # compiles; only the ones already running finish.
                pool.shutdown(wait=True, cancel_futures=True)

        if do_run:
            run_stems = output_stems(args.suites)
            for suite in args.suites:
                ok, detail = run_suite(jiecc, root, suite, args.max_cycles, args.timeout, flags,
                                       args.junit_dir, run_stems[suite])
                results.append(('run', suite, '-', ok, detail))
                all_ok = all_ok and ok

        if do_macro_check:
            ok, detail = run_macro_check(jiecc, root, args.timeout)
            results.append(('macro-check', 'jiecunit.iec', '-', ok, detail))
            all_ok = all_ok and ok

        if do_golden:
            ok, detail = run_golden(jiecc, root, args.timeout)
            results.append(('golden', 'test/golden', '-', ok, detail))
            all_ok = all_ok and ok
    finally:
        if cleanup_outdir:
            shutil.rmtree(outdir, ignore_errors=True)

    print('{:<11} {:<24} {:<12} {:<6} {}'.format('PHASE', 'SUITE', 'TARGET', 'OK', 'DETAIL'))
    for phase, suite, target, ok, detail in results:
        status = 'OK' if ok else 'FAIL'
        first_line = detail.splitlines()[0] if detail else ''
        print('{:<11} {:<24} {:<12} {:<6} {}'.format(phase, suite, target, status, first_line))
        if not ok and detail:
            for line in detail.splitlines()[1:]:
                print('         ' + line)

    if all_ok:
        print('All checks passed.')
        return 0
    else:
        print('One or more checks failed.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

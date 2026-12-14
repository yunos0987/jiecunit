#!/usr/bin/env python
# coding: utf-8
"""Run the golden-output cases under test/golden/ with jiecc and compare.

Each case is a file test/golden/<name>.iec. The script interprets it with
`jiecc --run` (from the repository root, so __FILE__ is the repository-relative
path), and compares the combined stdout/stderr and the exit code with
test/golden/<name>.out.

Before the comparison the output is normalized so that it does not depend on
the machine:
  - an elapsed-time suffix such as "(123us)" becomes "(<time>)" (jier
    prints "(n/a)", which is kept as it is),
  - the absolute repository path becomes "<root>",
  - backslashes inside paths that end with ".iec" become slashes.

A case can pass extra jiecc arguments on its FIRST line (a "golden-args"
comment on any other line is reported as an error):
  // golden-args: --max-cycles 50
The default arguments are: --max-cycles 1000 -Werror -Wundef.
The word -Wno-error in golden-args is not passed to jiecc: it removes -Werror
from the default arguments (-Werror wins over --allow-narrowing).
A case whose preprocessing is expected to fail is written the same way; its
.out file records the error text and the nonzero exit code.

Files in subdirectories of test/golden/ are not cases; cases can include them.

The cases run up to --jobs jiecc processes at the same time (default and
maximum: 4, as in scripts/run_tests.py); the results are reported in the
order of the cases.

To add a case, write test/golden/<name>.iec, run this script with --update and
the case path, and review the new .out file (git diff) before committing it.
The .out files contain source line numbers, so editing a case usually needs
--update as well. A run that times out is never written by --update.

Usage:
  python scripts/check_golden.py
  python scripts/check_golden.py --update            # rewrite every .out
  python scripts/check_golden.py test/golden/x.iec   # only the given cases
"""
import argparse
import concurrent.futures
import difflib
import glob
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time

# The sibling modules in scripts/ are imported by name; make that work also
# for "python -m scripts.<name>" and "python -I scripts/<name>.py".
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jiecc_common  # noqa: E402

_DEFAULT_ARGS = ['--max-cycles', '1000', '-Werror', '-Wundef']
_ARGS_RE = re.compile(r'^\s*//\s*golden-args:(.*)$')
_TIME_RE = re.compile(r'\(\d+[a-z]+\)')
_PATH_RE = re.compile(r'[\w.:/\\-]+\.iec')

# Upper limit (and default) of --jobs; the same limit as scripts/run_tests.py.
_MAX_JOBS = jiecc_common.MAX_JOBS

# The jiecc processes that are running, so that Ctrl-C can stop them instead
# of waiting for each of them to finish (up to --timeout).
_running = set()
_running_lock = threading.Lock()
_stopping = False


# After a case is killed, how long to wait for the rest of its output. A
# process that is not in the killed tree can still hold the pipe open.
_DRAIN_TIMEOUT = 5


def _popen(cmd, **kwargs):
    # type: (list, ...) -> subprocess.Popen
    """Popen with stdout/stderr in one pipe, in a process group of its own on
    POSIX so that _kill_tree can stop the children of the process too."""
    if os.name != 'nt':
        kwargs['start_new_session'] = True
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            **kwargs)


def _kill_tree(proc):
    # type: (subprocess.Popen) -> None
    """Kill the process and everything it started (jiecc starts jiepp).

    Killing only the process leaves its children running, and a child that
    keeps the output pipe open would block the read of the output."""
    if os.name == 'nt':
        try:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=_DRAIN_TIMEOUT)
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


def _communicate(proc, timeout):
    # type: (subprocess.Popen, int) -> tuple
    """Return (output, exit code or None when timed out). Never waits longer
    than timeout plus twice _DRAIN_TIMEOUT (taskkill on Windows, then the
    rest of the output)."""
    try:
        raw, _ = proc.communicate(timeout=timeout)
        return raw, proc.returncode
    except subprocess.TimeoutExpired:
        pass
    _kill_tree(proc)
    try:
        raw, _ = proc.communicate(timeout=_DRAIN_TIMEOUT)
    except subprocess.TimeoutExpired as e:
        # Something outside the killed tree still holds the pipe: use what
        # was read so far. The pipe is not closed here: on Windows close()
        # waits for the thread that is reading it.
        raw = e.output
    return raw, None


def _stop_running():
    # type: () -> None
    global _stopping
    with _running_lock:
        _stopping = True
        procs = list(_running)
    for proc in procs:
        _kill_tree(proc)


def _case_args(path):
    # type: (str) -> list
    with open(path, encoding='utf-8') as f:
        lines = f.read().splitlines()
    for line in lines[1:]:
        if _ARGS_RE.match(line):
            raise ValueError('"golden-args" must be on the first line of the case')
    m = _ARGS_RE.match(lines[0]) if lines else None
    extra = shlex.split(m.group(1)) if m else []
    args = list(_DEFAULT_ARGS)
    if any(a == '--max-cycles' or a.startswith('--max-cycles=') for a in extra):
        i = args.index('--max-cycles')
        del args[i:i + 2]
    if '-Wno-error' in extra:
        extra = [a for a in extra if a != '-Wno-error']
        args.remove('-Werror')
    return args + extra


def normalize(text, root):
    # type: (str, str) -> str
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    for r in {root, root.replace('\\', '/')}:
        text = text.replace(r, '<root>')
    text = _PATH_RE.sub(lambda m: m.group(0).replace('\\', '/'), text)
    text = _TIME_RE.sub('(<time>)', text)
    return text


def run_case(jiecc, root, path, timeout):
    # type: (str, str, str, int) -> tuple
    """Return (normalized output ending with the exit code line, recordable).

    A run that timed out is not recordable: --update must not store it.
    """
    rel = os.path.relpath(path, root).replace('\\', '/')
    cmd = [jiecc, '--run', rel, '-I', root, '-I', os.path.join(root, 'sys')] + _case_args(path)
    recordable = True
    proc = _popen(cmd, cwd=root)
    with _running_lock:
        _running.add(proc)
        if _stopping:
            _kill_tree(proc)
    try:
        raw, code = _communicate(proc, timeout)
        if code is None:
            code = 'timeout after {}s'.format(timeout)
            recordable = False
    finally:
        with _running_lock:
            _running.discard(proc)
    raw = raw or b''
    text = normalize(raw.decode('utf-8', errors='replace'), root)
    if text and not text.endswith('\n'):
        text += '\n'
    return text + '[exit code: {}]\n'.format(code), recordable


def _run_case_or_error(jiecc, root, path, timeout):
    # type: (str, str, str, int) -> tuple
    """run_case, with a problem of the case returned as the third element
    instead of raised, so that one broken case does not hide the results of
    the others (it is still reported as a failure)."""
    try:
        actual, recordable = run_case(jiecc, root, path, timeout)
    except Exception as e:
        return None, False, e
    return actual, recordable, None


_GRANDCHILD_CODE = (
    'import subprocess, sys, time\n'
    'grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])\n'
    'print(grandchild.pid, flush=True)\n'
    'time.sleep(60)\n')


def _pid_alive(pid):
    # type: (int) -> bool
    if os.name == 'nt':
        out = subprocess.run(['tasklist', '/FI', 'PID eq {}'.format(pid), '/NH'],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return str(pid) in out.stdout.decode('utf-8', errors='replace').split()
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def self_test():
    # type: () -> int
    """A case that starts a long-running child that keeps the output pipe
    open must end at the timeout (the child killed with it), not when the
    child ends."""
    timeout = 2
    # The bound of _communicate, plus room for a loaded machine (starting
    # Python and taskkill can take seconds). A run without the kill of the
    # tree waits 60s, so the check still tells the two apart.
    margin = 2 * _DRAIN_TIMEOUT + 5
    start = time.time()
    proc = _popen([sys.executable, '-c', _GRANDCHILD_CODE])
    try:
        raw, code = _communicate(proc, timeout)
        # Measured before the cleanup below, which is not part of a case.
        elapsed = time.time() - start
    finally:
        _kill_tree(proc)
    if code is not None:
        print('FAIL: the case was not reported as timed out (exit code {}).'.format(code))
        return 1
    if elapsed > timeout + margin:
        print('FAIL: the timed out case took {:.1f}s (timeout {}s).'.format(elapsed, timeout))
        return 1
    words = (raw or b'').decode('utf-8', errors='replace').split()
    if not words or not words[0].isdigit():
        print('FAIL: the case did not report the process id of its child: {!r}'.format(raw))
        return 1
    deadline = time.time() + 3
    while _pid_alive(int(words[0])) and time.time() < deadline:
        time.sleep(0.1)
    if _pid_alive(int(words[0])):
        print('FAIL: the child of the case is still running (process id {}).'.format(words[0]))
        return 1
    print('OK: check_golden self-test passed.')
    return 0


def main():
    # type: () -> int
    if sys.argv[1:] == ['--self-test']:
        return self_test()
    parser = argparse.ArgumentParser(description='Compare jiecc --run output of '
                                     'test/golden/*.iec with the .out files.')
    parser.add_argument('cases', nargs='*', help='Case files (default: test/golden/*.iec)')
    parser.add_argument('--jiecc', default=None, help='Path to jiecc (default: JIECC env, then PATH)')
    parser.add_argument('--update', action='store_true', help='Rewrite the .out files')
    parser.add_argument('--timeout', type=int, default=300, help='Timeout per case in seconds')
    parser.add_argument('--jobs', type=int, default=_MAX_JOBS,
                        help='Number of cases run at the same time, 1 to {0} '
                             '(default: {0})'.format(_MAX_JOBS))
    args = parser.parse_args()
    if not 1 <= args.jobs <= _MAX_JOBS:
        print('error: --jobs must be between 1 and {}.'.format(_MAX_JOBS), file=sys.stderr)
        return 2

    root = jiecc_common.repo_root()
    jiecc = jiecc_common.resolve_jiecc(args.jiecc)
    cases = [os.path.abspath(c) for c in args.cases] or sorted(
        glob.glob(os.path.join(root, 'test', 'golden', '*.iec')))
    if not cases:
        print('error: no golden cases found.', file=sys.stderr)
        return 2

    failed = []
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs)
    try:
        futures = [pool.submit(_run_case_or_error, jiecc, root, path, args.timeout)
                   for path in cases]
        # Report in the order of the cases, not in the order they finish.
        results = [future.result() for future in futures]
    except BaseException:
        # On Ctrl-C (or any other exception) do not start the queued cases,
        # and stop the running ones instead of waiting for them.
        pool.shutdown(wait=False, cancel_futures=True)
        _stop_running()
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    for path, (actual, recordable, error) in zip(cases, results):
        expected_path = os.path.splitext(path)[0] + '.out'
        name = os.path.relpath(path, root).replace('\\', '/')
        if error is not None:
            failed.append(name)
            print('FAIL: {} ({})'.format(name, error))
            continue
        if args.update:
            if not recordable:
                failed.append(name)
                print('FAIL: {} (timed out; not written)'.format(name))
                sys.stdout.write(actual)
                continue
            with open(expected_path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(actual)
            print('updated: {}'.format(name))
            continue
        if not os.path.isfile(expected_path):
            failed.append(name)
            print('FAIL: {} (no .out file; run with --update)'.format(name))
            continue
        with open(expected_path, encoding='utf-8') as f:
            expected = f.read()
        if expected != actual:
            failed.append(name)
            print('FAIL: {}'.format(name))
            sys.stdout.writelines(difflib.unified_diff(
                expected.splitlines(True), actual.splitlines(True),
                fromfile=name + ' (expected)', tofile=name + ' (actual)'))
    if not args.cases:
        for out in sorted(glob.glob(os.path.join(root, 'test', 'golden', '*.out'))):
            if not os.path.isfile(os.path.splitext(out)[0] + '.iec'):
                name = os.path.relpath(out, root).replace('\\', '/')
                failed.append(name)
                print('FAIL: {} has no matching .iec case'.format(name))
    if args.update:
        if failed:
            print('{} golden cases could not be updated.'.format(len(failed)))
            return 1
        print('Review the changes with git diff before committing.')
        return 0
    if failed:
        print('{} of {} golden cases differ.'.format(len(failed), len(cases)))
        return 1
    print('OK: {} golden cases matched.'.format(len(cases)))
    return 0


if __name__ == '__main__':
    sys.exit(main())

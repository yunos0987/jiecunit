#!/usr/bin/env python
# coding: utf-8
"""Helpers shared by the scripts that run jiecc.

  repo_root()          the repository root (the parent of scripts/)
  resolve_jiecc(path)  the jiecc executable: --jiecc PATH, then the JIECC
                       environment variable, then jiecc / jiecc.exe on PATH
  error_lines(text)    the "error:" lines of jiecc in a compile or run output
  MAX_JOBS             the upper limit of jiecc processes run at the same time
  popen(cmd, ...)      start a process whose children kill_tree() can stop
  kill_tree(proc)      kill a process and the processes it started
  communicate(proc, timeout)
                       wait for the output and the exit code; on a timeout,
                       kill the tree and return the output read so far
  run(cmd, timeout, ...)
                       popen() and communicate()
  DRAIN_TIMEOUT        how long communicate() waits for the rest of the
                       output after a kill

jiecc starts jiepp (its preprocessor), and scripts/run_tests.py starts the
other scripts. Killing only the started process leaves its children running,
and a child that keeps the output pipe open blocks the read of the output
until it ends (subprocess.run(timeout=...) has this problem). So the scripts
start every jiecc and Python child with popen() and wait with communicate()
(or both with run()): a timeout kills the whole tree, and the wait for the
rest of the output is bounded by DRAIN_TIMEOUT.

jiecc reports an error as "<file>:<line>.<column>: error: ..." (the file is
empty for an error that is not in a file, as in ":0.0: error: ..."), and a
usage error as "jiecc.exe: error: ..." (or jiecc, jiepp). error_lines() matches only these
forms, so a failure message of a test that happens to contain "error: " is
not taken for an error of jiecc. JiecUnit prints the location of a failure
as "<file>:<line>:", without a column. The file part must not start with a
space and must not contain a quote or ": ", so that a value in a failure
message ("    Which is: 'a.iec:1.0: error: x'") is not taken for a file; a
line of a test message that is exactly in the jiecc form still is.

Run this file with --self-test to check error_lines(), and that communicate()
ends at the timeout and kills a grandchild that keeps the output pipe open.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import time

# Upper limit (and default) of the number of jiecc processes run at the same
# time. More concurrent jiecc processes made the antivirus scan of each new
# process overload the OS.
MAX_JOBS = 4

# After a timeout kills a process tree, how long to wait for the rest of the
# output. A process that is not in the killed tree can still hold the pipe
# open.
DRAIN_TIMEOUT = 5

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


def popen(cmd, **kwargs):
    # type: (list, ...) -> subprocess.Popen
    """subprocess.Popen, by default with stdout and stderr in one pipe (pass
    stderr=subprocess.PIPE to read them apart). On POSIX the process starts
    in a session (and process group) of its own, so that kill_tree() can stop
    its children too."""
    kwargs.setdefault('stdout', subprocess.PIPE)
    kwargs.setdefault('stderr', subprocess.STDOUT)
    if os.name != 'nt':
        kwargs['start_new_session'] = True
    return subprocess.Popen(cmd, **kwargs)


def kill_tree(proc):
    # type: (subprocess.Popen) -> None
    """Kill the process and everything it started (jiecc starts jiepp).

    On Windows taskkill /T finds the children through the process that
    started them; on POSIX the process group made by popen() is killed."""
    if os.name == 'nt':
        try:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=DRAIN_TIMEOUT)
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


def communicate(proc, timeout):
    # type: (subprocess.Popen, float) -> tuple
    """Return (stdout, stderr, exit code) of a process started by popen(),
    with the exit code None when it timed out (stderr is None when it shares
    the pipe of stdout).

    On a timeout the tree of the process is killed and the output read so
    far is returned. Never waits longer than timeout plus twice DRAIN_TIMEOUT
    (taskkill on Windows, then the rest of the output). On Ctrl-C (or any
    other exception) the tree is killed too: on POSIX it does not get the
    signal of the terminal, because popen() starts it in a session of its
    own."""
    try:
        out, err = proc.communicate(timeout=timeout)
        return out, err, proc.returncode
    except subprocess.TimeoutExpired:
        pass
    except BaseException:
        kill_tree(proc)
        raise
    kill_tree(proc)
    try:
        out, err = proc.communicate(timeout=DRAIN_TIMEOUT)
    except subprocess.TimeoutExpired as e:
        # Something outside the killed tree still holds the pipe: use what
        # was read so far (on Windows nothing: the reading threads keep it
        # until the pipe closes). The pipe is not closed here: on Windows
        # close() waits for the thread that is reading it.
        out, err = e.output, e.stderr
    return out, err, None


def run(cmd, timeout, **kwargs):
    # type: (list, float, ...) -> tuple
    """Start cmd with popen(cmd, **kwargs) and return communicate(): (stdout,
    stderr, exit code or None when it timed out)."""
    return communicate(popen(cmd, **kwargs), timeout)


_GRANDCHILD_CODE = (
    'import subprocess, sys, time\n'
    'grandchild = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])\n'
    'print(grandchild.pid, flush=True)\n'
    'time.sleep(60)\n')


def _pid_alive(pid):
    # type: (int) -> bool
    if os.name == 'nt':
        out = subprocess.run(['tasklist', '/FI', 'PID eq {}'.format(pid), '/NH'],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=30)
        return str(pid) in out.stdout.decode('utf-8', errors='replace').split()
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _self_test_timeout():
    # type: () -> list
    """A process that starts a long-running child that keeps the output pipe
    open must end at the timeout (the child killed with it), not when the
    child ends. Returns the problems found."""
    timeout = 2
    # The bound of communicate(), plus room for a loaded machine (starting
    # Python and taskkill can take seconds). A run without the kill of the
    # tree waits 60s, so the check still tells the two apart.
    margin = 2 * DRAIN_TIMEOUT + 5
    start = time.time()
    proc = popen([sys.executable, '-c', _GRANDCHILD_CODE])
    try:
        raw, _, code = communicate(proc, timeout)
        # Measured before the cleanup below, which is not part of the wait.
        elapsed = time.time() - start
    finally:
        kill_tree(proc)
    if code is not None:
        return ['the process was not reported as timed out (exit code {}).'.format(code)]
    if elapsed > timeout + margin:
        return ['the timed out process took {:.1f}s (timeout {}s).'.format(elapsed, timeout)]
    words = (raw or b'').decode('utf-8', errors='replace').split()
    if not words or not words[0].isdigit():
        return ['the process did not report the process id of its child: {!r}'.format(raw)]
    deadline = time.time() + 3
    while _pid_alive(int(words[0])) and time.time() < deadline:
        time.sleep(0.1)
    if _pid_alive(int(words[0])):
        return ['the child of the timed out process is still running '
                '(process id {}).'.format(words[0])]
    return []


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
    timeout_problems = _self_test_timeout()
    for problem in timeout_problems:
        print('FAIL: ' + problem)
    if failed or timeout_problems:
        return 1
    print('OK: jiecc_common self-test passed.')
    return 0


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        sys.exit(self_test())
    print('usage: python scripts/jiecc_common.py --self-test', file=sys.stderr)
    sys.exit(2)

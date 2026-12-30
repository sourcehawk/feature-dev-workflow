#!/usr/bin/env python3
"""Runs a command under a memory reservation that every project of the user shares.

Usage: bounded_run.py [--memory SIZE] [--limit SIZE] [--cpus N] [--exclusive NAME]... [--measure] [--label NAME] -- COMMAND...
       bounded_run.py --measure-rows N,N,... [--memory SIZE] [--limit SIZE] [--exclusive NAME]... [--label NAME] -- COMMAND...
       bounded_run.py --check [--memory SIZE]...

--memory is the budget: the memory that the command holds in the queue. The
command can use more for a time. --limit is the hard cap: where it is
available, the kernel stops the command when it needs more. Except for a
measurement without the hard cap, a run without --memory has a budget of
2048M, or of its --limit when that is less. A run without --limit has a limit
of twice its budget. Neither is ever more than the memory of the queue.

The exit code is the exit code of the command. Exit code 125 means that this
script failed before the command gave a result. Exit code 75 with the line
below means that the budget did not fit in the free memory while the script
found no other bounded command running, so nothing in the queue could free
it, and the command did not start. The script printed one line in a fixed form:

  bounded-run: no-memory budget=<n>M free=<n>M headroom=<n>M fits=<n>M

A command can also exit 75 by itself, without the line.

free is the free memory less the unused budgets of the running commands.
fits is the largest budget whose memory, with its own headroom, is free now,
or 0M. It does not count slots or the line.

When the kernel stopped a process of the command, the script prints one of
these lines. The exit code can be any code, because the command can hide the
stop of a process that it started:

  bounded-run: over-limit budget=<n>M limit=<n>M next-budget=<n>M|- next-limit=<n>M|-
  bounded-run: machine-full budget=<n>M limit=<n>M

over-limit means that the command needed more than its limit. The next sizes
are the --memory and the --limit for the next run, or '-' when the limit was
already the memory of the queue. machine-full means that the machine had no
memory left while the command was below its limit.

A stop signal to this script (SIGHUP, SIGINT, SIGQUIT, or SIGTERM) stops the
command, and then this script ends by the same signal. So a Ctrl-C at the
terminal, which reaches the shell too, stops a line of joined commands; a
signal sent to this script alone does not stop the shell. A caller that reads
the exit status reads 128 plus the signal.

A run without --cpus gets half of the processors of the machine, rounded
down and at least 1. The command reads its processors in BOUNDED_RUN_CPUS,
and the hard cap, where it is available, holds the command to them.

The command reads its limit in BOUNDED_RUN_MEMORY_MIB, or, where the hard cap
is not available, the smaller of its budget and its limit.

Each run prints the budget and the limit that fit what it used. A measurement
also prints one row line on the error stream, in a fixed form:

  bounded-run: row label=NAME cpus=N budget=<n>M limit=<n>M average=<n>M|- peak=<n>M held=<n>M|- exact=yes|no exit=CODE

budget and limit are the suggested ones. The budget follows the average, or
the peak without the hard cap or when average is '-', and the limit follows
the peak. When the limit stopped the command, they are the next sizes, or the
sizes of this run when the next sizes are '-'. When the command line names
BOUNDED_RUN_MEMORY_MIB and the limit did not stop the command, they are never
more than the limit of the run under the hard cap. held is the sampled peak
of the memory that the kernel cannot take back at once under the hard cap,
or '-' without it.
average is the average of the samples of that memory, or of all memory of
the command without the hard cap.
A '-' in place of the label or of cpus stands for an option that the call did
not give. --measure-rows measures the command at each processor limit of the
list, the largest first. The largest runs with --memory and --limit. Without
--memory, the largest runs with the default budget where the hard cap is
available, and alone in the queue where it is not. A row that its limit
stopped runs again with the next sizes. Each smaller one runs with the
suggested sizes of the one before it, or with the sizes of the one before it
when that run did not exit 0 or the kernel stopped a process of it. A row
that stops with the no-memory line ends the list with exit code 75.
Otherwise the exit code is the first exit code that is not 0.

--check runs no command and holds no lock when it returns. Its exit code is 0.
It prints the state of the queue at that moment, one held line for each
running bounded command where the hard cap is available, one waiting line
for each bounded command that waits for memory, and one line for each
--memory, in the order given:

  bounded-run: check slots=N slot=<n>M free-slots=N|- free=<n>M|- unused=<n>M|- cpus=N cpus-used=N|- cpus-headroom=N cpus-free=N|- line=free|busy fits=<n>M|-
  bounded-run: check held unit=NAME budget=<n>M|- limit=<n>M|- used=<n>M|- cpus=N|- age=Ns|- dir=PATH|- command=TEXT|-
  bounded-run: check waiting unit=NAME for=memory budget=<n>M slots=N age=Ns dir=PATH|- command=TEXT|-
  bounded-run: check budget=<n>M slots=N headroom=<n>M starts=yes|no

A '-' stands for a value that the check cannot read or count here. used is
the memory that the kernel cannot take back at once. unused is the part of
their budgets that the running commands do not use now. A held line with
budget=0M can be a process that a command left behind when it ended. cpus is
the processors of the machine. cpus-used is the sum of the processors that
the running bounded commands may use, and the cpus of a held line is the
part of one command. cpus-headroom is the processors kept for the programs
outside the queue, a tenth of cpus rounded up. cpus-free is cpus less
cpus-headroom and cpus-used, and at least 0. starts=yes means that a run of
that budget would start now. It is not a reservation. fits is the largest
budget whose memory, with its own headroom, is free now, in steps of 256M,
or 0M when none is; it does not count slots or the line. A waiting line is
a command that holds its slots and waits for memory.

A normal call sets none of the environment variables below. A person can
set the tuning values in the profile of the shell, so that every session
on the machine uses the same values. The tests of this script set the
rest, and so do its maintainers when they look for a fault of the script.

Do not set one of them for a single call. A call with its own slot size,
reserve, or lock directory does not share the queue with the other
sessions of the machine, and a call with no cap can take the memory of
all of them.

Tuning values, with their defaults:

  BOUNDED_RUN_SLOT_MIB             size of one memory slot; set it, also to 256, for all sessions or for none (default 256)
  BOUNDED_RUN_RESERVE_MIB          memory that the queue never gives out
  BOUNDED_RUN_MEMORY_WAIT_SECONDS  time between two lines of the wait for free memory (default 300)

Values for the tests of this script, and for its maintainers:

  BOUNDED_RUN_TOTAL_MIB            memory of the machine, in place of the measured value
  BOUNDED_RUN_FREE_MIB             free memory for the wait, in place of the measured free memory less the unused budgets
  BOUNDED_RUN_POLL_SECONDS         time between two tries for the slots (default 2)
  BOUNDED_RUN_SAMPLE_SECONDS       time between two memory samples (default 1)
  BOUNDED_RUN_LOCK_DIR             directory of the lock files, as an absolute path
  BOUNDED_RUN_NO_CAP               when set, do not apply the hard cap
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import random
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
from typing import Callable, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple

try:
    import ctypes
except ImportError:
    ctypes = None

PREFIX = "bounded-run"
EXIT_WRAPPER = 125
EXIT_NO_MEMORY = 75
ACTIVE_VARIABLE = "BOUNDED_RUN_ACTIVE"
MEMORY_VARIABLE = "BOUNDED_RUN_MEMORY_MIB"
VALUE_OPTIONS = ("--memory", "--limit", "--cpus", "--exclusive", "--measure-rows", "--label")
SLOT_MIB = 256
# Wrappers of version 0.12.0 and older can run now too. They lock one slot file for each 2048 MiB.
SLOT_FILE_MIB = 2048
MINIMUM_RESERVE_MIB = 2048
MINIMUM_HEADROOM_MIB = 1024
DEFAULT_BUDGET_MIB = 2048
LIMIT_FACTOR = 2
POLL_SECONDS = 2.0
LINE_SECONDS = 300.0
MEMORY_WAIT_SECONDS = 300.0
SAMPLE_SECONDS = 1.0
SCOPE_WAIT_SECONDS = 5.0
MARGIN_EXACT = 0.25
MARGIN_APPROXIMATE = 0.5
CACHE_FLOOR_DIVISOR = 4
BUDGET_STEP_MIB = 256
HELD_COMMAND_CHARACTERS = 200
PR_SET_PDEATHSIG = 1
# The largest score there is: when the machine has no memory left, the kernel stops the process with the highest score first.
OOM_SCORE = 1000
USAGE = (
    "usage: bounded_run.py [--memory SIZE] [--limit SIZE] [--cpus N] [--exclusive NAME]... [--measure] [--label NAME] -- COMMAND...\n"
    "       bounded_run.py --measure-rows N,N,... [--memory SIZE] [--limit SIZE] [--exclusive NAME]... [--label NAME] -- COMMAND...\n"
    "       bounded_run.py --check [--memory SIZE]..."
)
# The exit codes of a run that a stop signal to the wrapper ended: 128 plus SIGHUP, SIGINT, SIGQUIT, or SIGTERM.
STOP_CODES = frozenset(128 + int(signum) for signum in (signal.SIGHUP, signal.SIGINT, signal.SIGQUIT, signal.SIGTERM))


# The first stop signal that reached the wrapper in this run of main.
_stopped_by: List[int] = []


def _note_stop(signum: int) -> None:
    if not _stopped_by:
        _stopped_by.append(int(signum))


def exit_as(code: int) -> None:
    """Ends the process with the exit code, or, when a stop signal reached the wrapper, by that signal.

    A shell stops a line of joined commands only when the command that runs dies from the signal and the shell
    got the signal too, as with a Ctrl-C at the terminal. A caller that reads the status of a death by signal
    reads 128 plus the signal.
    """
    if _stopped_by:
        signum = _stopped_by[0]
        sys.stdout.flush()
        sys.stderr.flush()
        if signum == signal.SIGQUIT:
            # The default action of SIGQUIT also writes a core file.
            try:
                resource.setrlimit(resource.RLIMIT_CORE, (0, resource.getrlimit(resource.RLIMIT_CORE)[1]))
            except (ValueError, OSError):
                pass
        signal.signal(signum, signal.SIG_DFL)
        os.kill(os.getpid(), signum)
    sys.exit(code)


class WrapperError(Exception):
    """A failure of the wrapper, not of the command."""


def log(message: str) -> None:
    sys.stderr.write("%s: %s\n" % (PREFIX, message))
    sys.stderr.flush()


def parse_size_mib(text: str) -> int:
    parts = re.match(r"^(\d+)([GgMm]?)$", text.strip())
    if parts is None:
        raise WrapperError("cannot read the size '%s'; use a form such as 6G or 4096M" % text)
    value = int(parts.group(1))
    if parts.group(2) in ("G", "g"):
        value *= 1024
    if value <= 0:
        raise WrapperError("the size '%s' must be more than zero" % text)
    return value


def physical_memory_mib() -> int:
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // (1024 * 1024)
    except (ValueError, OSError):
        pass
    try:
        done = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=10)
        return int(done.stdout.strip()) // (1024 * 1024)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        raise WrapperError("cannot read the memory of the machine: %s" % error)


def _limits_upward(root: str, path: str, name: str) -> List[Tuple[int, str]]:
    found = []
    relative = path.strip("/")
    while True:
        directory = os.path.join(root, relative)
        try:
            with open(os.path.join(directory, name)) as handle:
                found.append((int(handle.read().strip()), directory))
        except (OSError, ValueError):
            pass
        if not relative:
            return found
        relative = os.path.dirname(relative)


def _cgroup_limits(proc_root: str, cgroup_root: str) -> List[Tuple[int, str, str, str]]:
    """Returns the memory limit in bytes of each level of the cgroup of this process, with the directory of
    that level and the names of its use file and of the inactive file cache line in its memory.stat."""
    try:
        with open(os.path.join(proc_root, "self", "cgroup")) as handle:
            text = handle.read()
    except (OSError, ValueError):
        return []
    limits: List[Tuple[int, str, str, str]] = []
    for line in text.splitlines():
        parts = line.strip().split(":", 2)
        if len(parts) != 3:
            continue
        if parts[0] == "0" and parts[1] == "":
            for limit, directory in _limits_upward(cgroup_root, parts[2], "memory.max"):
                limits.append((limit, directory, "memory.current", "inactive_file"))
        elif "memory" in parts[1].split(","):
            for limit, directory in _limits_upward(os.path.join(cgroup_root, "memory"), parts[2], "memory.limit_in_bytes"):
                limits.append((limit, directory, "memory.usage_in_bytes", "total_inactive_file"))
    return limits


def cgroup_limit_mib(proc_root: str = "/proc", cgroup_root: str = "/sys/fs/cgroup") -> Optional[int]:
    """Returns the smallest memory limit of the cgroup of this process and of its parents, or None."""
    limits = _cgroup_limits(proc_root, cgroup_root)
    return min(limits)[0] // (1024 * 1024) if limits else None


def _level_available(limit: int, directory: str, use_name: str, inactive_name: str) -> Optional[int]:
    try:
        with open(os.path.join(directory, use_name)) as handle:
            use = int(handle.read().strip())
        with open(os.path.join(directory, "memory.stat")) as handle:
            stat_text = handle.read()
    except (OSError, ValueError):
        return None
    # The kernel takes back the inactive file cache when the cgroup reaches its limit, so that cache is not use.
    for line in stat_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == inactive_name and parts[1].isdigit():
            return max(0, limit - max(0, use - int(parts[1]))) // (1024 * 1024)
    return None


def cgroup_available_mib(proc_root: str = "/proc", cgroup_root: str = "/sys/fs/cgroup") -> Optional[int]:
    """Returns the smallest free memory of the cgroup of this process and of its parents: the limit of a
    level less the use at that level. Returns None when the use at the smallest limit cannot be read."""
    limits = _cgroup_limits(proc_root, cgroup_root)
    if not limits:
        return None
    smallest = _level_available(*min(limits))
    if smallest is None:
        return None
    others = [_level_available(*level) for level in limits]
    return min([smallest] + [value for value in others if value is not None])


def total_memory_mib(
    proc_root: str = "/proc", cgroup_root: str = "/sys/fs/cgroup",
    read_physical: Callable[[], int] = physical_memory_mib,
) -> int:
    """Returns the physical memory, or the memory limit of the cgroup of this process when that is smaller."""
    physical = read_physical()
    # Cgroup version 1 writes a number near 2**63 when the cgroup has no limit.
    limit = cgroup_limit_mib(proc_root, cgroup_root)
    return physical if limit is None else min(physical, limit)


def default_reserve_mib(total_mib: int) -> int:
    return max(MINIMUM_RESERVE_MIB, total_mib // 4)


def headroom_mib(total_mib: int, budget_mib: int, queue_mib: int) -> int:
    """Returns the memory that the wait for free memory keeps free beside the budget for the programs outside the queue.

    The budget and the headroom together never need more than queue_mib, so a budget of the whole queue gets no headroom.
    """
    # The reserve of the queue already keeps memory for the programs outside it.
    return max(0, min(max(MINIMUM_HEADROOM_MIB, total_mib // 10), queue_mib - budget_mib))


def slot_count(total_mib: int, slot_mib: int, reserve_mib: int, slots_per_file: int = 1) -> int:
    count = max(1, (total_mib - reserve_mib) // slot_mib)
    # An older wrapper that holds the whole queue, to run alone, locks full files only, so a slot after them would be free beside it.
    return count if count < slots_per_file else count - count % slots_per_file


def queue_mib(total_mib: int, slot_mib: int, reserve_mib: int, slots_per_file: int = 1) -> int:
    """Returns the most memory that the commands of the queue hold together."""
    after_reserve = total_mib - reserve_mib
    if after_reserve >= slot_mib * slots_per_file:
        return slot_count(total_mib, slot_mib, reserve_mib, slots_per_file) * slot_mib
    if after_reserve > 0:
        return after_reserve
    return max(1, min(total_mib, slot_mib * slots_per_file))


def slots_needed(budget_mib: int, slot_mib: int, count: int) -> int:
    return min(count, max(1, -(-budget_mib // slot_mib)))


def default_budget_mib(queue_mib: int) -> int:
    return min(DEFAULT_BUDGET_MIB, queue_mib)


class Settings:
    def __init__(self, environ: Mapping[str, str], read_total: Callable[[], int] = total_memory_mib) -> None:
        self.slot_mib = int(_number(environ, "BOUNDED_RUN_SLOT_MIB", SLOT_MIB))
        # Older wrappers read the variable too, and then lock one slot file for each slot of that size.
        self.slots_per_file = 1 if environ.get("BOUNDED_RUN_SLOT_MIB") else SLOT_FILE_MIB // SLOT_MIB
        total = environ.get("BOUNDED_RUN_TOTAL_MIB")
        self.total_mib = int(_number(environ, "BOUNDED_RUN_TOTAL_MIB", 0)) if total else read_total()
        self.reserve_mib = int(_number(environ, "BOUNDED_RUN_RESERVE_MIB", default_reserve_mib(self.total_mib)))
        self.poll_seconds = _number(environ, "BOUNDED_RUN_POLL_SECONDS", POLL_SECONDS)
        self.memory_wait_seconds = _number(environ, "BOUNDED_RUN_MEMORY_WAIT_SECONDS", MEMORY_WAIT_SECONDS)
        self.sample_seconds = _number(environ, "BOUNDED_RUN_SAMPLE_SECONDS", SAMPLE_SECONDS)
        self.no_cap = bool(environ.get("BOUNDED_RUN_NO_CAP"))
        free = environ.get("BOUNDED_RUN_FREE_MIB")
        self.free_mib = int(_number(environ, "BOUNDED_RUN_FREE_MIB", 0)) if free else None
        if self.slot_mib <= 0:
            raise WrapperError("BOUNDED_RUN_SLOT_MIB must be more than zero")
        # A loop that sleeps for zero seconds never ends its wait and takes a full processor.
        if self.poll_seconds <= 0:
            raise WrapperError("BOUNDED_RUN_POLL_SECONDS must be more than zero")
        if self.sample_seconds <= 0:
            raise WrapperError("BOUNDED_RUN_SAMPLE_SECONDS must be more than zero")


def _number(environ: Mapping[str, str], name: str, fallback: float) -> float:
    text = environ.get(name)
    if text is None or text == "":
        return fallback
    try:
        value = float(text)
    except ValueError:
        raise WrapperError("cannot read %s='%s'; use a number" % (name, text))
    if not math.isfinite(value):
        raise WrapperError("cannot read %s='%s'; use a number" % (name, text))
    if value < 0:
        raise WrapperError("%s must not be less than zero" % name)
    return value


def lock_directory(environ: Mapping[str, str], uid: int) -> str:
    override = environ.get("BOUNDED_RUN_LOCK_DIR")
    if override:
        if not os.path.isabs(override):
            raise WrapperError("cannot use BOUNDED_RUN_LOCK_DIR='%s'; use an absolute path" % override)
        return override
    runtime = environ.get("XDG_RUNTIME_DIR")
    if runtime and os.path.isabs(runtime):
        return os.path.join(runtime, PREFIX)
    login_directory = "/run/user/%d" % uid
    try:
        if os.stat(login_directory).st_uid == uid:
            return os.path.join(login_directory, PREFIX)
    except OSError:
        pass
    return "/tmp/%s-%d" % (PREFIX, uid)


def ensure_lock_directory(path: str, uid: int) -> None:
    try:
        os.makedirs(path, mode=0o700, exist_ok=True)
        info = os.lstat(path)
    except OSError as error:
        raise WrapperError("cannot use the lock directory %s: %s" % (path, error))
    if not stat.S_ISDIR(info.st_mode):
        raise WrapperError("the lock directory %s is not a directory" % path)
    if info.st_uid != uid:
        raise WrapperError("the lock directory %s belongs to a different user" % path)
    if stat.S_IMODE(info.st_mode) & 0o077:
        try:
            os.chmod(path, 0o700)
        except OSError as error:
            raise WrapperError("cannot use the lock directory %s: %s" % (path, error))


def repository_id(directory: str) -> str:
    root = os.path.realpath(directory)
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=directory, capture_output=True, text=True, timeout=10,
            env=dict(os.environ, LC_ALL="C", LANGUAGE="C"),
        )
        if done.returncode == 0 and done.stdout.strip():
            root = os.path.realpath(os.path.join(directory, done.stdout.strip()))
        elif "not a git repository" not in done.stderr:
            # A fault of git in a worktree must not give that worktree a lock of its own.
            lines = done.stderr.strip().splitlines()
            raise WrapperError("cannot find the repository of %s: %s" % (directory, lines[0] if lines else "git gave no answer"))
    except FileNotFoundError:
        # A machine with no git has no worktrees, so the directory names the repository.
        pass
    except (OSError, subprocess.TimeoutExpired) as error:
        # The directory in place of the repository gives each worktree a lock of its own.
        raise WrapperError("cannot find the repository of %s: %s" % (directory, error))
    return hashlib.sha256(root.encode("utf-8")).hexdigest()[:12]


def exclusive_file_name(repository: str, name: str) -> str:
    if re.match(r"^[A-Za-z0-9._-]+$", name) is None:
        raise WrapperError("cannot use the name '%s'; use letters, digits, '.', '_' and '-'" % name)
    return "exclusive-%s-%s.lock" % (repository, name)


def run_file_name(unit: str) -> str:
    """Returns the name of the file that a bounded command holds locked while it runs. The file holds its budget in MiB."""
    return "run-%s.lock" % unit


def running_budget_mib(directory: str, unit: str) -> Optional[int]:
    """Returns the budget of a bounded command, or None when its run file gives none, as with an older wrapper.

    Returns 0 without a run file: the command ended, and a process that it left behind can still run in its scope.
    """
    text = _read_text(os.path.join(directory, run_file_name(unit)))
    if text is None:
        return 0
    return int(text) if text.endswith("\n") and text.strip().isdigit() else None


class Reservation:
    def __init__(self, descriptors: Sequence[int]) -> None:
        self.descriptors = list(descriptors)

    def release(self) -> None:
        for descriptor in self.descriptors:
            os.close(descriptor)
        self.descriptors = []


def _open_lock_file(path: str) -> int:
    try:
        return os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    except OSError as error:
        raise WrapperError("cannot open %s: %s" % (path, error.strerror if error.strerror else error))


def _is_the_file_at(path: str, descriptor: int) -> bool:
    try:
        return os.path.samestat(os.stat(path), os.fstat(descriptor))
    except OSError:
        return False


def _refresh(descriptor: int) -> None:
    # A cleaner of a temporary directory deletes a file by its age, also while a lock is held on it.
    try:
        os.utime(descriptor)
    except (OSError, TypeError, NotImplementedError):
        pass


def _lock(path: str, wait: bool, shared: bool = False) -> Optional[int]:
    """Locks the file that the path names now. Returns None when wait is false and the lock is held."""
    kind = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
    while True:
        descriptor = _open_lock_file(path)
        try:
            fcntl.flock(descriptor, kind if wait else kind | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            return None
        except OSError as error:
            os.close(descriptor)
            raise _lock_error(path, error)
        except BaseException:
            os.close(descriptor)
            raise
        # A file that was deleted after the open is locked by this process only: the next caller makes a new one.
        if _is_the_file_at(path, descriptor):
            _refresh(descriptor)
            return descriptor
        os.close(descriptor)


def _try_lock(path: str) -> Optional[int]:
    return _lock(path, wait=False)


def running_commands(directory: str) -> Optional[int]:
    """Returns the number of bounded commands that run now: the run files that a process holds locked.

    Returns None when the directory cannot be read. A run file that no process holds is left over from a
    wrapper that was killed, and is removed.
    """
    try:
        names = os.listdir(directory)
    except OSError:
        return None
    running = 0
    for name in names:
        if not (name.startswith("run-") and name.endswith(".lock")):
            continue
        path = os.path.join(directory, name)
        descriptor = _try_lock(path)
        if descriptor is None:
            running += 1
            continue
        try:
            os.unlink(path)
        except OSError:
            pass
        os.close(descriptor)
    return running


def wait_file_name(unit: str) -> str:
    """Returns the name of the file that a bounded command holds locked while it waits for memory."""
    return "wait-%s.lock" % unit


def write_wait_file(
    directory: str, unit: str, budget_mib: int, slots: int, working: str, command: Sequence[str],
    now: Callable[[], float] = time.time,
) -> int:
    """Writes the wait file of the unit and holds it locked. Returns its descriptor for remove_wait_file.

    The file names the budget, the slots that the command holds, the directory, and the command, for memory_waiters to read.
    It holds no process ID.
    """
    path = os.path.join(directory, wait_file_name(unit))
    partial = path + ".new"
    text = json.dumps({"budget": budget_mib, "slots": slots, "since": now(), "dir": working, "command": list(command)})
    descriptor = _open_lock_file(partial)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        os.write(descriptor, text.encode("utf-8"))
        # A reader takes a wait file that no process holds as one that a killed wrapper left, so the file gets its name only once it is locked and full.
        os.rename(partial, path)
    except OSError as error:
        os.close(descriptor)
        raise WrapperError("cannot write %s: %s" % (path, error.strerror if error.strerror else error))
    return descriptor


def remove_wait_file(directory: str, unit: str, descriptor: int) -> None:
    try:
        os.unlink(os.path.join(directory, wait_file_name(unit)))
    except OSError:
        pass
    os.close(descriptor)


def memory_waiters(directory: str, now: Callable[[], float] = time.time) -> List[str]:
    """Returns one text for each bounded command that waits for memory, as the fields of a check line.

    Returns nothing when the directory cannot be read. A wait file that no process holds is left over from a wrapper
    that was killed, and is removed.
    """
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        return []
    waiters = []
    for name in names:
        if not (name.startswith("wait-") and name.endswith(".lock")):
            continue
        path = os.path.join(directory, name)
        descriptor = _try_lock(path)
        if descriptor is not None:
            try:
                os.unlink(path)
            except OSError:
                pass
            os.close(descriptor)
            continue
        try:
            fields = json.loads(_read_text(path) or "")
            waiters.append("unit=%s for=memory budget=%dM slots=%d age=%ds dir=%s command=%s" % (
                name[len("wait-"):-len(".lock")], fields["budget"], fields["slots"], max(0, int(now() - fields["since"])),
                _one_line(fields["dir"]) or "-", _one_line(" ".join(fields["command"]))[:HELD_COMMAND_CHARACTERS] or "-"))
        except (ValueError, KeyError, TypeError):
            # The waiter removed its file between the lock and the read.
            continue
    return waiters


def _lock_error(path: str, error: OSError) -> WrapperError:
    error_text = error.strerror if error.strerror else str(error)
    return WrapperError("cannot lock %s: %s. The lock directory must be on a filesystem that supports file locks." % (path, error_text))


def _take_slots(
    directory: str, file_index: int, slots: int, wanted: int, slots_per_file: int, only_full: bool = False,
) -> Tuple[List[int], int]:
    """Locks up to wanted free slots of one slot file that has the given number of slots. With only_full, locks all of them or none.

    Returns the descriptors that hold the slots, and the number of slots that they hold. The caller holds the turn lock.
    """
    path = os.path.join(directory, "slot-%03d.lock" % file_index)
    if wanted >= slots:
        # One descriptor for a full file keeps a large reservation below the limit of open files, 256 by default on macOS.
        whole = _try_lock(path)
        if whole is not None:
            return [whole], slots
    if only_full or slots_per_file == 1:
        return [], 0
    # An older wrapper locks this file for all of its memory, so the shared lock and that lock keep each other out.
    shared = _lock(path, wait=False, shared=True)
    if shared is None:
        return [], 0
    held = [shared]
    try:
        for index in range(slots):
            if len(held) - 1 == wanted:
                break
            descriptor = _try_lock(os.path.join(directory, "slot-%03d-%d.lock" % (file_index, index)))
            if descriptor is not None:
                held.append(descriptor)
    except BaseException:
        for descriptor in held:
            os.close(descriptor)
        raise
    if len(held) == 1:
        os.close(shared)
        return [], 0
    return held, len(held) - 1


def _slot_files(count: int, slots_per_file: int) -> List[int]:
    """Returns the number of slots in each slot file. The last file can have fewer than slots_per_file."""
    return [min(slots_per_file, count - first) for first in range(0, count, slots_per_file)]


def _count_free(directory: str, count: int, slots_per_file: int) -> int:
    """Returns the number of free slots. The caller holds the turn lock."""
    free = 0
    for file_index, slots in enumerate(_slot_files(count, slots_per_file)):
        descriptors, taken = _take_slots(directory, file_index, slots, slots, slots_per_file)
        for descriptor in descriptors:
            os.close(descriptor)
        free += taken
    return free


def try_reserve(
    directory: str, count: int, needed: int, exclusive_files: Sequence[str], slots_per_file: int = 1,
) -> Optional[Reservation]:
    """Holds the needed slots of the count slots, and the exclusive names. Returns None, and holds nothing, when one is not free."""
    turn_path = os.path.join(directory, "reserve.lock")
    turn = _lock(turn_path, wait=True)
    held: List[int] = []
    try:
        for name in exclusive_files:
            descriptor = _try_lock(os.path.join(directory, name))
            if descriptor is None:
                return None
            held.append(descriptor)
        # A try that fails only after it took many single slots can pass the limit of open files.
        if _count_free(directory, count, slots_per_file) < needed:
            return None
        missing = needed
        for only_full in (True, False):
            for file_index, slots in enumerate(_slot_files(count, slots_per_file)):
                if missing == 0:
                    break
                descriptors, taken = _take_slots(directory, file_index, slots, missing, slots_per_file, only_full)
                held.extend(descriptors)
                missing -= taken
        if missing:
            return None
        reservation = Reservation(held)
        held = []
        return reservation
    finally:
        for descriptor in held:
            os.close(descriptor)
        os.close(turn)


def _names_free(directory: str, exclusive_files: Sequence[str]) -> bool:
    for name in exclusive_files:
        descriptor = _try_lock(os.path.join(directory, name))
        if descriptor is None:
            return False
        os.close(descriptor)
    return True


def _free_slots(directory: str, count: int, wait: bool = True, slots_per_file: int = 1) -> Optional[int]:
    """Returns the number of free slots, or None when wait is false and a waiter holds the turn lock."""
    turn = _lock(os.path.join(directory, "reserve.lock"), wait=wait)
    if turn is None:
        return None
    try:
        return _count_free(directory, count, slots_per_file)
    finally:
        os.close(turn)


def reserve(
    directory: str, count: int, needed: int, exclusive_files: Sequence[str], poll_seconds: float,
    slots_per_file: int = 1,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    line_seconds: float = LINE_SECONDS,
) -> Reservation:
    """Waits in the line of all waiters, then for the slots and the exclusive names, and holds them.

    Only the waiter at the head of the line tries for slots, so a command that arrives later cannot
    take the slots that the head waits for. The head leaves the line when no slot comes free for
    line_seconds, so a command that never ends cannot stop the whole queue.
    """
    announced: List[bool] = []

    def announce() -> None:
        if not announced:
            log("waiting for %d of %d slot(s)" % (needed, count))
            announced.append(True)

    def pause() -> None:
        sleep(poll_seconds * (0.5 + random.random()))

    line_path = os.path.join(directory, "line.lock")
    behind = False
    while True:
        # A name held by a command that does not end would stop the whole line.
        while not _names_free(directory, exclusive_files):
            announce()
            pause()
        line = _lock(line_path, wait=False)
        if line is None:
            announce()
            if not behind:
                log("waiting behind other commands in the line")
                behind = True
            line = _lock(line_path, wait=True)
        try:
            reservation = None
            most_free = -1
            since = clock()
            while True:
                reservation = try_reserve(directory, count, needed, exclusive_files, slots_per_file)
                if reservation is not None or not _names_free(directory, exclusive_files):
                    break
                free = _free_slots(directory, count, slots_per_file=slots_per_file)
                if free > most_free:
                    most_free, since = free, clock()
                elif clock() - since >= line_seconds:
                    log("no slot came free for %ds; letting the commands behind this one try first" % line_seconds)
                    break
                announce()
                pause()
        finally:
            os.close(line)
        if reservation is not None:
            log("holding %d of %d slot(s)" % (needed, count))
            return reservation
        # The waiters behind this one need a moment to take the line before this one asks again.
        pause()


def parse_meminfo(text: str) -> Optional[int]:
    for line in text.splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return None


def parse_vm_stat(text: str) -> Optional[int]:
    page = None
    pages = 0
    for line in text.splitlines():
        size = re.search(r"page size of (\d+) bytes", line)
        if size is not None:
            page = int(size.group(1))
        counted = re.match(r"^Pages (free|inactive|speculative):\s+(\d+)\.", line)
        if counted is not None:
            pages += int(counted.group(2))
    if page is None:
        return None
    return pages * page // (1024 * 1024)


def available_memory_mib(proc_root: str = "/proc", cgroup_root: str = "/sys/fs/cgroup") -> Optional[int]:
    """Returns the free memory of the machine, or the free memory of the cgroup of this process when that is smaller."""
    try:
        with open(os.path.join(proc_root, "meminfo")) as handle:
            meminfo = handle.read()
    except OSError:
        try:
            done = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return parse_vm_stat(done.stdout)
    found = [value for value in (parse_meminfo(meminfo), cgroup_available_mib(proc_root, cgroup_root)) if value is not None]
    return min(found) if found else None


def memory_fits(budget_mib: int, available: Optional[int], outstanding: Optional[int], headroom_mib: int) -> bool:
    """Returns whether a command of the budget may start. True when the free memory is not known."""
    return available is None or available - (outstanding or 0) - headroom_mib >= budget_mib


def largest_fit_mib(available: int, outstanding: Optional[int], total_mib: int, queue_mib: int) -> int:
    """Returns the largest budget, in steps of BUDGET_STEP_MIB, whose memory with its own headroom is free, or 0."""
    free = available - (outstanding or 0)
    budget = min(queue_mib, max(0, free)) // BUDGET_STEP_MIB * BUDGET_STEP_MIB
    while budget > 0 and not memory_fits(budget, free, None, headroom_mib(total_mib, budget, queue_mib)):
        budget -= BUDGET_STEP_MIB
    return budget


class NoMemory(Exception):
    """The budget does not fit in the free memory, and no bounded command runs that can free it."""

    def __init__(self, available: int, outstanding: Optional[int]) -> None:
        super().__init__("no memory")
        self.available = available
        self.outstanding = outstanding


def wait_for_memory(
    budget_mib: int, interval_seconds: float, poll_seconds: float, headroom_mib: int = 0,
    read_available: Callable[[], Optional[int]] = available_memory_mib,
    read_outstanding: Callable[[], Optional[int]] = lambda: None,
    read_running: Callable[[], Optional[int]] = lambda: None,
    sleep: Callable[[float], None] = time.sleep,
    lock: Callable[[], None] = lambda: None,
    unlock: Callable[[], None] = lambda: None,
    clock: Callable[[], float] = time.monotonic,
    on_wait: Callable[[], None] = lambda: None,
) -> None:
    """Returns when the free memory, less the unused budgets of running commands and the headroom, holds the budget.

    There is no time limit while another bounded command runs, so the call can block for as long as the machine
    is full. Raises NoMemory, with lock released, when none runs, because then nothing in the queue frees memory.
    read_running gives the number of bounded commands that run, or None where it is not known: the call waits.
    Returns at once when the free memory cannot be read. read_outstanding gives None where the unused budgets cannot be counted.
    The call returns with lock held: the caller calls unlock once the new command counts in read_outstanding.
    on_wait is called, with lock released, before each sleep of the wait.
    """
    def read() -> Tuple[Optional[int], Optional[int]]:
        # A running command that grows or shrinks during the reads moves both values. The larger of the two unused
        # counts around the free memory is the one that matches it or errs on the safe side.
        before = read_outstanding()
        available = read_available()
        if available is None:
            return None, None
        after = read_outstanding()
        return available, None if before is None or after is None else max(before, after)

    def state(available: int, outstanding: Optional[int]) -> str:
        counted = "unused running budgets not counted here" if outstanding is None else "%d MiB of running budgets unused" % outstanding
        return "%d MiB free, %s, %d MiB headroom, budget %d MiB" % (available, counted, headroom_mib, budget_mib)

    started = clock()
    next_line: Optional[float] = None
    while True:
        lock()
        available, outstanding = read()
        if available is None:
            log("cannot read the free memory; starting")
            return
        if memory_fits(budget_mib, available, outstanding, headroom_mib):
            log(state(available, outstanding) + "; starting")
            return
        if read_running() == 0:
            # A command ends without the memory lock, so the last one can free its memory after the reads above.
            available, outstanding = read()
            if available is None:
                log("cannot read the free memory; starting")
                return
            if memory_fits(budget_mib, available, outstanding, headroom_mib):
                log(state(available, outstanding) + "; starting")
                return
            unlock()
            raise NoMemory(available, outstanding)
        waited = clock() - started
        if next_line is None or waited >= next_line:
            log(state(available, outstanding) + ("; waiting" if next_line is None else "; still waiting after %ds" % waited))
            next_line = waited + interval_seconds
        unlock()
        on_wait()
        sleep(poll_seconds)


def machine_cpus() -> int:
    return os.cpu_count() or 1


def default_cpus(machine: int) -> int:
    """Returns the processors of a run that gives no --cpus: half of the machine's, rounded down, and at least 1."""
    return max(1, machine // 2)


def cpu_headroom(machine: int) -> int:
    """Returns the processors that a check keeps free for the programs outside the queue: a tenth of the machine's, rounded up."""
    return -(-machine // 10)


def cap_prefix(limit_mib: int, cpus: Optional[int], unit: str, oom_policy: bool = True) -> List[str]:
    prefix = [
        "systemd-run", "--user", "--scope", "--quiet", "--collect", "--unit", unit,
        "-p", "MemoryMax=%dM" % limit_mib,
        "-p", "MemorySwapMax=0",
    ]
    if oom_policy:
        prefix += ["-p", "OOMPolicy=continue"]
    if cpus is not None:
        prefix += ["-p", "CPUQuota=%d%%" % (cpus * 100)]
    return prefix + ["--"]


def probe_cap(
    prefix: Sequence[str], platform: str = sys.platform,
    which: Callable[[str], Optional[str]] = shutil.which,
    run: Callable[..., "subprocess.CompletedProcess"] = subprocess.run,
) -> Optional[str]:
    """Runs a short command under the prefix. Returns None when the prefix does not work here, else the
    text of /proc/self/cgroup inside the probe scope, which can be empty."""
    if not platform.startswith("linux") or which("systemd-run") is None:
        return None
    try:
        done = run(list(prefix) + ["cat", "/proc/self/cgroup"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    output = done.stdout or ""
    # With the memory controller on cgroup version 1, systemd accepts MemoryMax= for a unit of a user and does not apply it.
    if any("memory" in field.split(",") for line in output.splitlines() for field in line.split(":")[1:2]):
        return None
    return output


def choose_cap_prefix(
    limit_mib: int, cpus: Optional[int], unit: str,
    probe: Callable[[Sequence[str]], Optional[str]],
) -> Optional[Tuple[List[str], str]]:
    """Returns the prefix of the hard cap for the unit and the output of its probe, or None when no cap is usable here."""
    # A scope unit accepts OOMPolicy= from systemd 253; an older systemd rejects the whole prefix.
    for oom_policy in (True, False):
        found = probe(cap_prefix(limit_mib, cpus, unit + "-probe", oom_policy))
        if found is not None:
            return cap_prefix(limit_mib, cpus, unit, oom_policy), found
    return None


def _unified_path(cgroup_text: str) -> Optional[str]:
    for line in cgroup_text.splitlines():
        if line.startswith("0::"):
            return line.strip()[3:]
    return None


def scope_parent_directory(probe_output: str, cgroup_root: str = "/sys/fs/cgroup") -> Optional[str]:
    """Returns the directory that holds the scope of the probe, or None without a cgroup version 2 line."""
    path = _unified_path(probe_output)
    return None if path is None else os.path.dirname(cgroup_root + path)


def own_scope_name(proc_root: str = "/proc") -> Optional[str]:
    """Returns the name of the cgroup of this process, or None when it cannot be read."""
    try:
        with open(os.path.join(proc_root, "self", "cgroup")) as handle:
            path = _unified_path(handle.read())
    except OSError:
        return None
    return None if path is None else os.path.basename(path)


def bounded_scope_count(parent: str, skip: Sequence[str]) -> Optional[int]:
    """Returns the number of scopes that _bounded_scopes names, or None when parent cannot be listed."""
    names = _listed_scopes(parent, skip)
    return None if names is None else len(names)


def _bounded_scopes(parent: str, skip: Sequence[str]) -> List[str]:
    """Returns the names of the scopes of bounded commands in parent, less the probe scopes and the names in skip."""
    return _listed_scopes(parent, skip) or []


def _listed_scopes(parent: str, skip: Sequence[str]) -> Optional[List[str]]:
    try:
        names = os.listdir(parent)
    except OSError:
        return None
    return sorted(
        name for name in names
        if name.startswith(PREFIX + "-") and name.endswith(".scope") and not name.endswith("-probe.scope") and name not in skip
    )


def _scope_memory(parent: str, name: str, runs: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """Returns the budget, the limit, and the used memory of the scope called name, in MiB. A value that cannot be read is None.

    runs is the directory of the run files. A command whose run file gives no budget holds its limit in the queue.
    """
    directory = os.path.join(parent, name)

    def read(file_name: str) -> Optional[int]:
        text = (_read_text(os.path.join(directory, file_name)) or "").strip()
        return int(text) // (1024 * 1024) if text.isdigit() else None

    limit = read("memory.max")
    budget = running_budget_mib(runs, name[:-len(".scope")])
    # The free memory of the machine counts file cache as free, so cache is not used memory here either.
    used = cgroup_held_mib(directory)
    return limit if budget is None else budget, limit, read("memory.current") if used is None else used


def unused_budget_mib(parent: str, skip: Sequence[str], runs: str) -> int:
    """Returns the part of their budgets that the bounded commands whose scopes are in parent do not use yet.

    runs is the directory of the run files. Probe scopes, the scopes named in skip, and scopes with no memory limit add nothing.
    """
    unused = 0
    for name in _bounded_scopes(parent, skip):
        budget, limit, used = _scope_memory(parent, name, runs)
        # A scope ends between the listing and the read.
        if budget is not None and limit is not None and used is not None:
            unused += max(0, budget - used)
    return unused


def _scope_cpus(directory: str, machine: int) -> Optional[int]:
    """Returns the processors that the quota of the scope in directory allows, rounded up, or None when it cannot be read.

    A scope with no quota can use each processor of the machine.
    """
    try:
        quota, period = (_read_text(os.path.join(directory, "cpu.max")) or "").split()
        if quota == "max":
            return machine
        return -(-int(quota) // int(period)) if int(period) > 0 else None
    except ValueError:
        return None


def cpus_in_use(parent: str, skip: Sequence[str], machine: Optional[int] = None) -> Optional[int]:
    """Returns the sum of the processors that the quotas of the bounded commands whose scopes are in parent allow.

    Probe scopes and the scopes named in skip add nothing. Returns None when the quota of a running scope cannot be read.
    """
    if machine is None:
        machine = machine_cpus()
    used = 0
    for name in _bounded_scopes(parent, skip):
        directory = os.path.join(parent, name)
        cpus = _scope_cpus(directory, machine)
        if not os.path.isdir(directory):
            # The scope ended while it was read.
            continue
        if cpus is None:
            return None
        used += cpus
    return used


def _scope_counts(path: str) -> bool:
    try:
        with open(os.path.join(path, "memory.max")) as handle:
            limit = handle.read().strip()
        with open(os.path.join(path, "memory.current")) as handle:
            int(handle.read().strip())
    except (OSError, ValueError):
        return False
    return limit.isdigit()


def wait_for_scope(
    parent: str, unit: str, limit_seconds: float,
    sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
) -> bool:
    """Returns True when the scope of the unit is in parent with its memory limit, as unused_budget_mib counts it,
    or False when it is not there after limit_seconds."""
    path = os.path.join(parent, unit + ".scope")
    deadline = clock() + limit_seconds
    # systemd makes the directory of the scope before it writes the limit.
    while not _scope_counts(path):
        if clock() >= deadline:
            return False
        sleep(0.02)
    return True


def _read_text(path: str) -> Optional[str]:
    try:
        with open(path, "rb") as handle:
            return handle.read().decode("utf-8", "replace")
    except OSError:
        return None


def _process_age_seconds(pid: int, proc_root: str, ticks: int) -> Optional[int]:
    stat_text = _read_text(os.path.join(proc_root, str(pid), "stat"))
    uptime = _read_text(os.path.join(proc_root, "uptime"))
    try:
        # The name of the process can hold spaces and ')', so the fields are counted from its last ')'.
        start = int(stat_text.rsplit(")", 1)[1].split()[19])
        return max(0, int(float(uptime.split()[0]) - start / ticks))
    except (AttributeError, IndexError, ValueError):
        return None


def _one_line(text: str) -> str:
    # The check prints one line for each command: a line break in an argument or a path would split the line,
    # and a control character would act on the terminal.
    return "".join(character if character.isprintable() else "?" for character in " ".join(text.split()))


def _held_command(pid: int, proc_root: str) -> Optional[str]:
    text = _read_text(os.path.join(proc_root, str(pid), "cmdline"))
    if not text:
        return None
    arguments = text.rstrip("\0").split("\0")
    if "--inside-cap" in arguments:
        at = arguments.index("--inside-cap")
        if arguments[at + 3:at + 4] == ["--"]:
            arguments = arguments[at + 4:]
    return _one_line(" ".join(arguments))[:HELD_COMMAND_CHARACTERS]


def held_commands(
    parent: str, skip: Sequence[str], runs: str, proc_root: str = "/proc", ticks: Optional[int] = None, machine: Optional[int] = None,
) -> List[str]:
    """Returns one text for each running bounded command whose scope is in parent, as the fields of a check line.

    runs is the directory of the run files. A field that cannot be read is '-'. Probe scopes and the scopes named in skip give no text.
    """
    if ticks is None:
        ticks = os.sysconf("SC_CLK_TCK")
    if machine is None:
        machine = machine_cpus()

    def mib(value: Optional[int]) -> str:
        return "-" if value is None else "%dM" % value

    held = []
    for name in _bounded_scopes(parent, skip):
        directory = os.path.join(parent, name)
        budget, limit, used = _scope_memory(parent, name, runs)
        cpus = _scope_cpus(directory, machine)
        pids = [int(line) for line in (_read_text(os.path.join(directory, "cgroup.procs")) or "").split() if line.isdigit()]
        if not os.path.isdir(directory):
            # The scope ended while it was read.
            continue
        # The wrapper starts the first process of the scope, and that process starts the command.
        pid = min(pids) if pids else None
        age = _process_age_seconds(pid, proc_root, ticks) if pid is not None else None
        try:
            working = os.readlink(os.path.join(proc_root, str(pid), "cwd")) if pid is not None else None
        except OSError:
            working = None
        if working is not None:
            working = _one_line(working)
        command = _held_command(pid, proc_root) if pid is not None else None
        held.append("unit=%s budget=%s limit=%s used=%s cpus=%s age=%s dir=%s command=%s" % (
            name[:-len(".scope")], mib(budget), mib(limit), mib(used), "-" if cpus is None else cpus, "-" if age is None else "%ds" % age,
            working or "-", command or "-"))
    return held


def cgroup_directory(pid: int, unit: str, proc_root: str = "/proc", cgroup_root: str = "/sys/fs/cgroup") -> Optional[str]:
    try:
        with open(os.path.join(proc_root, str(pid), "cgroup")) as handle:
            text = handle.read()
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("0::") and line.strip().endswith("/%s.scope" % unit):
            return cgroup_root + line.strip()[3:]
    return None


def cgroup_peak_mib(directory: str, names: Sequence[str] = ("memory.peak", "memory.current")) -> Optional[int]:
    for name in names:
        try:
            with open(os.path.join(directory, name)) as handle:
                return math.ceil(int(handle.read().strip()) / (1024 * 1024))
        except (OSError, ValueError):
            continue
    return None


# The kernel cannot take back these pages at once to keep a cgroup under its limit: dirty and writeback file pages
# must reach the disk first. An older kernel has no 'kernel' line, and there its parts stand in for it.
HELD_FIELDS = ("anon", "shmem", "file_dirty", "file_writeback")
KERNEL_PARTS = ("kernel_stack", "pagetables", "sec_pagetables", "slab_unreclaimable", "sock", "percpu", "vmalloc")


def cgroup_held_mib(directory: str) -> Optional[int]:
    """Returns the memory of the cgroup that the kernel cannot take back at once, from its memory.stat.

    Returns None when the file cannot be read or has none of the lines of that memory.
    """
    text = _read_text(os.path.join(directory, "memory.stat"))
    if text is None:
        return None
    fields = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            fields[parts[0]] = int(parts[1])
    if "kernel" in fields:
        # The 'kernel' line also counts the reclaimable slab, the cache of file names and inodes.
        fields["kernel"] = max(0, fields["kernel"] - fields.get("slab_reclaimable", 0))
    names = HELD_FIELDS + (("kernel",) if "kernel" in fields else KERNEL_PARTS)
    found = [fields[name] for name in names if name in fields]
    return math.ceil(sum(found) / (1024 * 1024)) if found else None


def cgroup_stop_reason(directory: str) -> Optional[str]:
    """Returns why the kernel stopped a process of the cgroup: "limit" when the cgroup needed more than its limit,
    "machine" when the machine had no memory left. Returns None when the kernel stopped none, or when it cannot be read."""
    events = {}
    for line in (_read_text(os.path.join(directory, "memory.events")) or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].isdigit():
            events[parts[0]] = int(parts[1])
    if not events.get("oom_kill"):
        return None
    # The kernel counts oom only for a cgroup at its own limit, and oom_kill for each kind of stop.
    return "limit" if events.get("oom") else "machine"


def parse_group_rss_mib(text: str, group: int) -> Optional[int]:
    total = 0
    found = False
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == str(group) and parts[1].isdigit():
            total += int(parts[1])
            found = True
    if not found:
        return None
    return math.ceil(total / 1024)


def group_rss_mib(group: int) -> Optional[int]:
    try:
        done = subprocess.run(["ps", "-A", "-o", "pgid=", "-o", "rss="], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_group_rss_mib(done.stdout, group)


def rusage_peak_mib(maxrss: int, platform: str = sys.platform) -> int:
    if platform == "darwin":
        return math.ceil(maxrss / (1024 * 1024))
    return math.ceil(maxrss / 1024)


def _with_margin(mib: int, approximate: bool) -> int:
    margin = MARGIN_APPROXIMATE if approximate else MARGIN_EXACT
    return max(1, math.ceil(mib * (1 + margin) / BUDGET_STEP_MIB)) * BUDGET_STEP_MIB


def suggested_budget_mib(average_mib: Optional[int], peak_mib: int, approximate: bool) -> int:
    """Returns the budget in MiB for a command with the average, or with the peak without an average.

    An approximate peak gets the larger margin.
    """
    return _with_margin(peak_mib, approximate) if average_mib is None else _with_margin(average_mib, False)


def suggested_limit_mib(budget_mib: int, peak_mib: int, approximate: bool, held_mib: Optional[int] = None) -> int:
    """Returns the limit in MiB for a command with the budget and the peak. An approximate peak gets the larger margin.

    held_mib is the sampled peak of the memory that the kernel cannot take back at once. With it, the part of the limit
    that comes from the peak covers that memory and a quarter of the peak. The limit is at least LIMIT_FACTOR times the budget.
    """
    needed = _with_margin(peak_mib, approximate)
    if held_mib is not None:
        # A command that reads the same files again and again slows down when the cap leaves no room for their cache.
        cache_floor = _with_margin(math.ceil(peak_mib / CACHE_FLOOR_DIVISOR), approximate)
        needed = min(needed, max(_with_margin(held_mib, True), cache_floor))
    return max(needed, LIMIT_FACTOR * budget_mib)


def _read_or_none(read: Callable[[], Optional[int]]) -> Optional[int]:
    try:
        return read()
    except Exception:
        return None


def _larger(current: Optional[int], value: Optional[int]) -> Optional[int]:
    return current if value is None or (current is not None and current >= value) else value


class PeakTracker(threading.Thread):
    """Keeps the largest sample of read_sample in peak, and of read_held in held, until finish.

    held stays None without read_held or when read_held gives no value. average is the average of the samples of
    read_held, or of read_sample without read_held, and None when no sample gave a value.
    """

    def __init__(
        self, read_sample: Callable[[], Optional[int]], interval: float,
        read_held: Optional[Callable[[], Optional[int]]] = None,
    ) -> None:
        super().__init__(daemon=True)
        self.read_sample = read_sample
        self.read_held = read_held
        self.interval = interval
        self.peak: Optional[int] = None
        self.held: Optional[int] = None
        self.total = 0
        self.count = 0
        self.done = threading.Event()

    @property
    def average(self) -> Optional[int]:
        return math.ceil(self.total / self.count) if self.count else None

    def run(self) -> None:
        while True:
            self.sample()
            if self.done.wait(self.interval):
                return

    def sample(self) -> None:
        value = _read_or_none(self.read_sample)
        self.peak = _larger(self.peak, value)
        if self.read_held is not None:
            value = _read_or_none(self.read_held)
            self.held = _larger(self.held, value)
        if value is not None:
            self.total += value
            self.count += 1

    def finish(self) -> Optional[int]:
        self.done.set()
        self.join(timeout=15)
        return self.peak


def exit_code_of(status: int) -> int:
    code = os.waitstatus_to_exitcode(status)
    if code < 0:
        return 128 - code
    return code


def parent_death_signal(platform: str = sys.platform) -> Optional[Callable[[], None]]:
    """Returns a preexec_fn that makes the kernel kill the child when this process stops, or None where no such call exists.

    The kernel ties the signal to the thread that starts the child, and preexec_fn is safe only
    while this process has no other thread: call Popen from the main thread before a tracker starts.
    """
    # macOS has no parent-death signal: there a command lives on after a hard kill of the wrapper.
    if ctypes is None or not platform.startswith("linux"):
        return None
    try:
        prctl = ctypes.CDLL(None, use_errno=True).prctl
    except (OSError, AttributeError):
        return None
    parent = os.getpid()
    kill = int(signal.SIGKILL)

    def set_signal() -> None:
        if prctl(PR_SET_PDEATHSIG, kill, 0, 0, 0) != 0:
            os.write(2, ("%s: WARNING: cannot set the parent-death signal; the command lives on after a hard kill of the wrapper\n" % PREFIX).encode())
        # A parent that stopped before the call sends no signal; the child then has a new parent.
        if os.getppid() != parent:
            os._exit(EXIT_WRAPPER)

    return set_signal


def _group_runs(group: int) -> bool:
    try:
        os.killpg(group, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def run_command(
    command: Sequence[str], environ: Mapping[str, str],
    on_start: Optional[Callable[[int], None]] = None,
) -> Tuple[int, int]:
    """Runs the command in its own process group. Returns the exit code and ru_maxrss."""
    received: List[int] = []
    started: List[int] = []

    def forward(signum: int, frame: object) -> None:
        received.append(signum)
        if started:
            try:
                os.killpg(started[0], signum if len(received) == 1 else signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass

    previous = {signum: signal.signal(signum, forward) for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)}
    try:
        try:
            process = subprocess.Popen(list(command), env=dict(environ), start_new_session=True, preexec_fn=parent_death_signal())
        except OSError as error:
            raise WrapperError("cannot start '%s': %s" % (command[0], error))
        started.append(process.pid)
        try:
            if received:
                try:
                    os.killpg(process.pid, received[0] if len(received) == 1 else signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
            if on_start is not None:
                on_start(process.pid)
            _, status, usage = os.wait4(process.pid, 0)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            try:
                os.waitpid(process.pid, 0)
            except ChildProcessError:
                pass
            raise
        process.returncode = exit_code_of(status)
        if not received and _group_runs(process.pid):
            log("WARNING: the command left a process that still runs; the queue does not count its memory")
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
    if received:
        _note_stop(received[0])
        return 128 + received[0], usage.ru_maxrss
    return process.returncode, usage.ru_maxrss


def stop_first_when_machine_is_full() -> None:
    """Makes the kernel stop this process before other programs when the machine has no memory left.

    The processes that this one starts get the same score. Does nothing where the score cannot be set.
    """
    try:
        with open("/proc/self/oom_score_adj", "w") as handle:
            handle.write("%d" % OOM_SCORE)
    except OSError:
        pass


def inside_cap(
    report_file: str, unit: str, command: Sequence[str],
    proc_root: str = "/proc", cgroup_root: str = "/sys/fs/cgroup",
) -> int:
    """Runs the command as a child in the cgroup of the cap, then writes the report that read_cap_report reads.

    The cgroup exists for as long as this process is in it. Thus its values are readable after the
    command stops, which is not possible from outside the cgroup.
    """
    early: List[int] = []
    started: List[int] = []

    def keep_running(signum: int, frame: object) -> None:
        # The wrapper sends a signal to the process group, so the command gets its own copy once it runs.
        if not started:
            early.append(signum)

    set_death_signal = parent_death_signal()

    def prepare() -> None:
        # Only the command gets the score: at the limit the kernel must not stop this process, which writes the report.
        stop_first_when_machine_is_full()
        if set_death_signal is not None:
            set_death_signal()

    previous = {signum: signal.signal(signum, keep_running) for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)}
    try:
        try:
            process = subprocess.Popen(list(command), preexec_fn=prepare)
        except OSError as error:
            log("cannot start '%s': %s" % (command[0], error))
            return EXIT_WRAPPER
        started.append(process.pid)
        if early:
            try:
                os.kill(process.pid, early[0] if len(early) == 1 else signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        _, status = os.waitpid(process.pid, 0)
        process.returncode = exit_code_of(status)
        # After the kernel kills a process of the scope for memory, systemd can stop the scope with SIGTERM.
        directory = cgroup_directory(os.getpid(), unit, proc_root, cgroup_root)
        if directory is not None:
            peak = cgroup_peak_mib(directory, names=("memory.peak",))
            try:
                with open(report_file, "w") as handle:
                    handle.write("%s %s\n" % ("-" if peak is None else peak, cgroup_stop_reason(directory) or "-"))
            except OSError:
                pass
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
    return process.returncode


def read_cap_report(path: str) -> Tuple[Optional[int], Optional[str]]:
    """Reads and removes the report of inside_cap. Returns the peak in MiB and the reason of cgroup_stop_reason, each or None."""
    text = _read_text(path)
    try:
        os.unlink(path)
    except OSError:
        pass
    fields = (text or "").split()
    if len(fields) != 2:
        return None, None
    return int(fields[0]) if fields[0].isdigit() else None, fields[1] if fields[1] in ("limit", "machine") else None


class Options:
    def __init__(self) -> None:
        self.memory: Optional[str] = None
        self.limit: Optional[str] = None
        # Not an option of the call: the smallest limit to suggest, after a smaller one stopped the same command.
        self.least_limit_mib = 0
        self.cpus: Optional[int] = None
        self.exclusive: List[str] = []
        self.measure = False
        self.rows: List[int] = []
        self.label: Optional[str] = None
        self.command: List[str] = []
        self.check = False
        self.budgets: List[int] = []


def _check_option_given(flags: Sequence[str]) -> bool:
    position = 0
    while position < len(flags):
        if flags[position] == "--check":
            return True
        position += 2 if flags[position] in VALUE_OPTIONS else 1
    return False


def _parse_check(flags: Sequence[str], has_command: bool) -> Options:
    options = Options()
    options.check = True
    if has_command:
        raise WrapperError("--check runs no command; remove the '--' and the command\n" + USAGE)
    remaining = list(flags)
    while remaining:
        flag = remaining.pop(0)
        if flag == "--check":
            continue
        if flag != "--memory":
            raise WrapperError("--check takes only --memory, not '%s'\n%s" % (flag, USAGE))
        if not remaining:
            raise WrapperError("the option '--memory' needs a value\n" + USAGE)
        options.budgets.append(parse_size_mib(remaining.pop(0)))
    return options


def parse_arguments(argv: Sequence[str]) -> Options:
    options = Options()
    arguments = list(argv)
    split = arguments.index("--") if "--" in arguments else len(arguments)
    if _check_option_given(arguments[:split]):
        return _parse_check(arguments[:split], split < len(arguments))
    if "--" not in arguments:
        raise WrapperError("the '--' before the command is missing\n" + USAGE)
    options.command = arguments[split + 1:]
    if not options.command:
        raise WrapperError("the command is missing\n" + USAGE)
    flags = arguments[:split]
    while flags:
        flag = flags.pop(0)
        if flag == "--measure":
            options.measure = True
            continue
        if flag not in VALUE_OPTIONS:
            raise WrapperError("cannot read the option '%s'\n%s" % (flag, USAGE))
        if not flags:
            raise WrapperError("the option '%s' needs a value\n%s" % (flag, USAGE))
        value = flags.pop(0)
        if flag == "--memory":
            options.memory = value
        elif flag == "--limit":
            options.limit = value
        elif flag == "--exclusive":
            if value not in options.exclusive:
                options.exclusive.append(value)
        elif flag == "--label":
            # The row line separates its fields with spaces and marks a missing label with '-'.
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value) is None:
                raise WrapperError("cannot use the label '%s'; use letters, digits, '.', '_' and '-', and start with a letter or a digit" % value)
            options.label = value
        elif flag == "--measure-rows":
            parts = value.split(",")
            # int() of a very long number is slow on some versions of Python and raises ValueError on others.
            rows = [int(part) for part in parts if re.fullmatch(r"[0-9]{1,6}", part)]
            if len(rows) != len(parts) or min(rows) < 1:
                raise WrapperError("cannot read --measure-rows '%s'; use whole numbers from 1 to 999999, such as 16,8,4" % value)
            options.rows = sorted(set(rows), reverse=True)
            options.measure = True
        else:
            if not value.isdigit() or int(value) < 1:
                raise WrapperError("cannot read --cpus '%s'; use a whole number of 1 or more" % value)
            options.cpus = int(value)
    if options.rows and options.cpus is not None:
        raise WrapperError("use --measure-rows or --cpus, not both\n" + USAGE)
    if options.label is not None and not options.measure:
        raise WrapperError("--label needs --measure or --measure-rows\n" + USAGE)
    return options


class _Stopped(Exception):
    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def _raise_stopped(signum: int, frame: object) -> None:
    raise _Stopped(signum)


def bounded(options: Options, environ: Mapping[str, str]) -> int:
    if not options.rows:
        try:
            return bounded_once(options, environ).code
        except NoMemory:
            return EXIT_NO_MEMORY
    # run_command sets its own handlers while a row runs and puts these back after it.
    previous = {signum: signal.signal(signum, _raise_stopped) for signum in (signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT)}
    try:
        return _bounded_rows(options, environ)
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


def _bounded_rows(options: Options, environ: Mapping[str, str]) -> int:
    memory, limit = options.memory, options.limit
    result = 0
    measured = 0
    try:
        for cpus in options.rows:
            least_limit_mib = 0
            while True:
                row = Options()
                row.least_limit_mib = least_limit_mib
                row.memory, row.limit, row.cpus, row.exclusive, row.measure, row.label, row.command = (
                    memory, limit, cpus, options.exclusive, True, options.label, options.command)
                try:
                    outcome = bounded_once(row, environ)
                except NoMemory:
                    log("no memory for the row at --cpus %d; the rows after it are not measured" % cpus)
                    return EXIT_NO_MEMORY
                if outcome.next_sizes is None or _stopped_by:
                    break
                least_limit_mib = outcome.next_sizes[1]
                memory, limit = ("%dM" % size for size in outcome.next_sizes)
                log("the limit stopped the row at --cpus %d; measuring it again with --memory %s --limit %s" % (cpus, memory, limit))
            measured += 1
            if outcome.code in STOP_CODES:
                log("stopped by a signal; the rows after --cpus %d are not measured" % cpus)
                return result or outcome.code
            if outcome.code == 0 and not outcome.stopped:
                memory, limit = "%dM" % outcome.budget_mib, "%dM" % outcome.limit_mib
            else:
                # A run that stopped early used too little memory to give the sizes of a smaller command.
                result = result or outcome.code
    except (KeyboardInterrupt, _Stopped) as stop:
        # A signal while a row runs comes back as its exit code. A signal at any other time in the list raises.
        signum = stop.signum if isinstance(stop, _Stopped) else int(signal.SIGINT)
        _note_stop(signum)
        log("stopped by a signal; %d of %d rows are measured" % (measured, len(options.rows)))
        return result or 128 + signum
    return result


class Outcome(NamedTuple):
    """The result of one run: its exit code and the suggested sizes in MiB.

    next_sizes is the budget and the limit for the next run when the limit stopped this one and the queue has more, else None.
    When stopped is True, the kernel stopped a process of the command for memory, so the sizes can be too small.
    """
    code: int
    budget_mib: int
    limit_mib: int
    next_sizes: Optional[Tuple[int, int]]
    stopped: bool = False


def next_sizes(budget_mib: int, limit_mib: int, queue_mib: int) -> Optional[Tuple[int, int]]:
    """Returns the budget and the limit for the next run of a command that its limit stopped, or None when the queue has no more."""
    if limit_mib >= queue_mib:
        return None
    return min(2 * budget_mib, queue_mib), min(2 * limit_mib, queue_mib)


def bounded_once(options: Options, environ: Mapping[str, str]) -> Outcome:
    """Runs the command one time.

    Raises NoMemory, after the line of the stop, when the budget does not fit and no bounded command runs.
    """
    settings = Settings(environ)
    count = slot_count(settings.total_mib, settings.slot_mib, settings.reserve_mib, settings.slots_per_file)
    most = queue_mib(settings.total_mib, settings.slot_mib, settings.reserve_mib, settings.slots_per_file)
    given_limit = parse_size_mib(options.limit) if options.limit is not None else None
    if options.memory is not None:
        budget = parse_size_mib(options.memory)
        if given_limit is not None and given_limit < budget:
            raise WrapperError("the --limit of %d MiB is less than the --memory of %d MiB" % (given_limit, budget))
    else:
        budget = default_budget_mib(most if given_limit is None else min(most, given_limit))
    command = list(options.command)
    if shutil.which(command[0], path=environ.get("PATH")) is None:
        raise WrapperError("cannot start '%s': the command does not exist" % command[0])

    needed = slots_needed(budget, settings.slot_mib, count)
    if settings.reserve_mib >= settings.total_mib:
        log("WARNING: the reserve of %d MiB leaves no memory of the %d MiB of the machine; the queue does not keep the reserve" % (settings.reserve_mib, settings.total_mib))
    if budget > most:
        log("WARNING: the budget of %d MiB is more than the %d MiB of the queue; the budget is %d MiB" % (budget, most, most))
        budget = most
    limit = min(most, LIMIT_FACTOR * budget if given_limit is None else given_limit)
    wait_budget = budget
    uid = os.getuid()
    directory = lock_directory(environ, uid)
    ensure_lock_directory(directory, uid)
    repository = ""
    if options.exclusive:
        try:
            repository = repository_id(os.getcwd())
        except OSError as error:
            raise WrapperError("cannot read the working directory for --exclusive: %s" % error)
    exclusive_files = [exclusive_file_name(repository, name) for name in options.exclusive]

    unit = "%s-%d-%06x" % (PREFIX, os.getpid(), random.randrange(16 ** 6))
    cpus = options.cpus if options.cpus is not None else default_cpus(machine_cpus())
    choice = None if settings.no_cap else choose_cap_prefix(limit, cpus, unit, probe_cap)
    prefix = choice[0] if choice is not None else None
    capped = prefix is not None
    if options.measure and options.memory is None and not capped:
        # The peak of this command is not known yet, and without the cap only the queue keeps it from the other commands.
        budget, needed = most, count
        limit = most if given_limit is None else min(most, given_limit)
    # Every scope of the user that systemd-run makes with no slice option goes to the slice of the probe.
    scopes = scope_parent_directory(choice[1]) if choice is not None else None
    # A wrapper that runs inside a bounded scope does its work in the budget of that scope.
    skip = [name for name in (unit + ".scope", own_scope_name()) if name is not None]

    def read_available() -> Optional[int]:
        return available_memory_mib() if settings.free_mib is None else settings.free_mib

    def read_outstanding() -> Optional[int]:
        if settings.free_mib is not None or scopes is None:
            return None
        return unused_budget_mib(scopes, skip, directory)

    report_file = os.path.join(directory, "peak-%s" % unit)
    if prefix is not None:
        inside = [sys.executable, os.path.abspath(__file__), "--inside-cap", report_file, unit, "--"]
        command = prefix + inside + command
    else:
        log("no hard cap is available here; the queue and the wait for free memory are the full protection")

    child_environ: Dict[str, str] = dict(environ)
    child_environ[ACTIVE_VARIABLE] = "1"
    # Without the cap nothing stops a command that uses more than its budget.
    told = limit if capped else min(budget, limit)
    child_environ[MEMORY_VARIABLE] = str(told)
    child_environ["BOUNDED_RUN_CPUS"] = str(cpus)

    trackers: List[PeakTracker] = []

    def start_tracker(pid: int) -> None:
        if capped:
            def read_sample() -> Optional[int]:
                found = cgroup_directory(pid, unit)
                return cgroup_peak_mib(found) if found is not None else None

            def read_held() -> Optional[int]:
                found = cgroup_directory(pid, unit)
                return cgroup_held_mib(found) if found is not None else None
            interval = min(settings.sample_seconds, 0.5)
        else:
            def read_sample() -> Optional[int]:
                return group_rss_mib(pid)
            read_held = None
            interval = settings.sample_seconds
        tracker = PeakTracker(read_sample, interval, read_held)
        tracker.start()
        trackers.append(tracker)

    # Without one lock over the check and the start, two wrappers with different slots both pass the check before either scope counts.
    memory_lock_path = os.path.join(directory, "memory.lock")
    memory_lock: List[int] = []

    def lock_memory() -> None:
        descriptor = _lock(memory_lock_path, wait=True)
        if descriptor is not None:
            memory_lock.append(descriptor)

    def unlock_memory() -> None:
        while memory_lock:
            os.close(memory_lock.pop())

    run_path = os.path.join(directory, run_file_name(unit))
    run_lock: List[int] = []

    def on_start(pid: int) -> None:
        # Taken before the memory lock is released, so a waiter that counts under that lock sees this command.
        descriptor = _try_lock(run_path)
        if descriptor is not None:
            run_lock.append(descriptor)
            try:
                os.write(descriptor, b"%d\n" % budget)
            except OSError:
                # An empty run file is valid: the other wrappers then count the limit.
                pass
        start_tracker(pid)
        if scopes is not None and memory_lock:
            if not wait_for_scope(scopes, unit, SCOPE_WAIT_SECONDS):
                log("the scope of the command did not appear after %ds; the next command may not count its budget" % SCOPE_WAIT_SECONDS)
        unlock_memory()

    def read_running() -> Optional[int]:
        running = running_commands(directory)
        # A command of an older wrapper holds no run file, but under the hard cap it runs in a bounded scope.
        if scopes is not None:
            found = bounded_scope_count(scopes, skip)
            if found is None:
                # Without the scopes, a command of an older wrapper cannot be seen, so only a run file proves a count.
                return running or None
            if found:
                return max(running or 0, found)
        return running

    try:
        working = os.getcwd()
    except OSError:
        working = "-"
    waiting: List[int] = []

    def mark_waiting() -> None:
        if not waiting:
            waiting.append(write_wait_file(directory, unit, wait_budget, needed, working, options.command))

    reported: Optional[int] = None
    stop_reason: Optional[str] = None
    reservation = reserve(directory, count, needed, exclusive_files, settings.poll_seconds, slots_per_file=settings.slots_per_file)
    try:
        try:
            wait_for_memory(
                wait_budget, settings.memory_wait_seconds, settings.poll_seconds,
                headroom_mib=headroom_mib(settings.total_mib, wait_budget, most),
                read_available=read_available, read_outstanding=read_outstanding,
                read_running=read_running, lock=lock_memory, unlock=unlock_memory,
                on_wait=mark_waiting,
            )
        except NoMemory as stop:
            log("no-memory budget=%dM free=%dM headroom=%dM fits=%dM" % (
                wait_budget, stop.available - (stop.outstanding or 0), headroom_mib(settings.total_mib, wait_budget, most),
                largest_fit_mib(stop.available, stop.outstanding, settings.total_mib, most)))
            raise
        while waiting:
            remove_wait_file(directory, unit, waiting.pop())
        code, maxrss = run_command(command, child_environ, on_start)
        tracked = trackers[0].finish() if trackers else None
        held = trackers[0].held if trackers else None
        average = trackers[0].average if trackers else None
    finally:
        unlock_memory()
        if run_lock:
            try:
                os.unlink(run_path)
            except OSError:
                pass
        while run_lock:
            os.close(run_lock.pop())
        if capped:
            reported, stop_reason = read_cap_report(report_file)
        while waiting:
            remove_wait_file(directory, unit, waiting.pop())
        reservation.release()

    exact = reported is not None
    peak = max(reported or tracked or 0, rusage_peak_mib(maxrss))
    log("budget %d MiB, limit %d MiB, average %s, peak %d MiB (%s), held %s, exit %d" % (
        budget, limit, "-" if average is None else "%d MiB" % average, peak, "cgroup" if exact else "sampled, approximate",
        "-" if held is None else "%d MiB (sampled)" % held, code))
    larger = next_sizes(budget, limit, most) if stop_reason == "limit" else None
    if stop_reason == "limit":
        log("over-limit budget=%dM limit=%dM next-budget=%s next-limit=%s" % (
            (budget, limit) + (("%dM" % larger[0], "%dM" % larger[1]) if larger is not None else ("-", "-"))))
    elif stop_reason == "machine":
        log("machine-full budget=%dM limit=%dM" % (budget, limit))
    elif capped and code == 137:
        log("the command was killed; if the peak is near the limit, the hard cap stopped it")
    reads_memory = any(MEMORY_VARIABLE in part for part in options.command)
    # Without the cap nothing stops a command at its peak, so only the budget can keep room for it.
    suggested_budget = suggested_budget_mib(average if capped else None, peak, not exact)
    if reads_memory and not capped:
        # Such a command can use all that the variable gives, so a margin makes the budget grow with each run.
        suggested_budget = min(suggested_budget, max(told, math.ceil(peak / BUDGET_STEP_MIB) * BUDGET_STEP_MIB))
    # The sampled peak of the held memory can miss the short peak that needed the larger limit.
    suggested_limit = max(suggested_limit_mib(suggested_budget, peak, not exact, held), options.least_limit_mib)
    if stop_reason == "limit":
        suggested_budget, suggested_limit = larger or (budget, limit)
    elif reads_memory and capped:
        # Such a command can use all that the variable gives, so larger sizes make the next run use more again.
        suggested_limit = min(suggested_limit, limit)
        suggested_budget = min(suggested_budget, suggested_limit)
    log("suggested budget %d MiB, limit %d MiB" % (suggested_budget, suggested_limit))
    if options.measure:
        log("row label=%s cpus=%s budget=%dM limit=%dM average=%s peak=%dM held=%s exact=%s exit=%d" % (
            options.label or "-", options.cpus if options.cpus is not None else "-", suggested_budget, suggested_limit,
            "-" if average is None else "%dM" % average, peak, "-" if held is None else "%dM" % held, "yes" if exact else "no", code))
    return Outcome(code, suggested_budget, suggested_limit, larger, stop_reason is not None)


def check(
    budgets: Sequence[int], environ: Mapping[str, str],
    read_available: Callable[[], Optional[int]] = available_memory_mib,
    read_outstanding: Optional[Callable[[], Optional[int]]] = None,
) -> int:
    """Prints the state of the queue and, for each budget in MiB, whether a run of that budget would start now.

    Takes no reservation and holds no lock when it returns. read_outstanding gives the unused budgets of the
    running commands, or None where they cannot be counted; by default the check finds them as a run does.
    """
    settings = Settings(environ)
    count = slot_count(settings.total_mib, settings.slot_mib, settings.reserve_mib, settings.slots_per_file)
    most = queue_mib(settings.total_mib, settings.slot_mib, settings.reserve_mib, settings.slots_per_file)
    uid = os.getuid()
    directory = lock_directory(environ, uid)
    ensure_lock_directory(directory, uid)
    unit = "%s-%d-%06x" % (PREFIX, os.getpid(), random.randrange(16 ** 6))
    # The probe can take seconds, so the state of the queue is read after it.
    choice = None if settings.no_cap else choose_cap_prefix(settings.slot_mib, None, unit, probe_cap)
    # A waiter tries for slots only while it holds the turn lock, so a count under that lock never makes a free slot look held to it.
    free_slots = _free_slots(directory, count, wait=False, slots_per_file=settings.slots_per_file)
    line = _try_lock(os.path.join(directory, "line.lock"))
    if line is not None:
        os.close(line)
    scopes = scope_parent_directory(choice[1]) if choice is not None else None
    if read_outstanding is None:
        # A wrapper that starts on its own counts every bounded scope, also the one that this check runs in.
        def read_outstanding() -> Optional[int]:
            return None if scopes is None else unused_budget_mib(scopes, (), directory)

    if settings.free_mib is None:
        before = read_outstanding()
        available = read_available()
        after = read_outstanding()
        outstanding = None if before is None or after is None else max(before, after)
    else:
        available, outstanding = settings.free_mib, None

    machine = machine_cpus()
    used = None if scopes is None else cpus_in_use(scopes, ())

    def mib(value: Optional[int]) -> str:
        return "-" if value is None else "%dM" % value

    spare = cpu_headroom(machine)
    log("check slots=%d slot=%dM free-slots=%s free=%s unused=%s cpus=%d cpus-used=%s cpus-headroom=%d cpus-free=%s line=%s fits=%s" % (
        count, settings.slot_mib, "-" if free_slots is None else free_slots, mib(available), mib(outstanding),
        machine, "-" if used is None else used, spare, "-" if used is None else max(0, machine - spare - used),
        "free" if line is not None else "busy",
        "-" if available is None else "%dM" % largest_fit_mib(available, outstanding, settings.total_mib, most)))
    for held in held_commands(scopes, (), directory) if scopes is not None else []:
        log("check held " + held)
    for waiter in memory_waiters(directory):
        log("check waiting " + waiter)
    for budget in budgets:
        needed = slots_needed(budget, settings.slot_mib, count)
        headroom = headroom_mib(settings.total_mib, min(budget, most), most)
        starts = (line is not None and free_slots is not None and free_slots >= needed
                  and memory_fits(min(budget, most), available, outstanding, headroom))
        log("check budget=%dM slots=%d headroom=%dM starts=%s" % (budget, needed, headroom, "yes" if starts else "no"))
    return 0


def main(argv: Optional[Sequence[str]] = None, environ: Optional[Mapping[str, str]] = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    variables = os.environ if environ is None else environ
    del _stopped_by[:]
    try:
        if len(arguments) > 4 and arguments[0] == "--inside-cap" and arguments[3] == "--":
            return inside_cap(arguments[1], arguments[2], arguments[4:])
        options = parse_arguments(arguments)
        if options.check:
            return check(options.budgets, variables)
        if variables.get(ACTIVE_VARIABLE):
            log("nested call; running the command directly")
            try:
                os.execvpe(options.command[0], options.command, dict(variables))
            except OSError as error:
                raise WrapperError("cannot start '%s': %s" % (options.command[0], error))
        try:
            return bounded(options, variables)
        except KeyboardInterrupt:
            _note_stop(signal.SIGINT)
            log("interrupted while waiting")
            return 130
        except _Stopped as stop:
            # The handlers of --measure-rows can fire after its list ends, before they are put back.
            _note_stop(stop.signum)
            log("stopped by a signal")
            return 128 + stop.signum
    except WrapperError as error:
        log(str(error))
        return EXIT_WRAPPER


if __name__ == "__main__":
    exit_as(main())

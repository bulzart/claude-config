"""Run a command inside a memory-capped Windows job so it can never exhaust system memory.

Two protections:
  1. Kernel-enforced cap (Job Object JobMemoryLimit): the command and every child process
     together cannot commit more than --limit-gb. Allocations beyond it fail inside the app
     (it errors out) instead of pushing Windows into a freeze.
  2. Watchdog: if Windows' free RAM or free commit (RAM + page file) drops below the given
     floors, the whole process tree is stopped and a message explains why.

Only the Python standard library (ctypes + kernel32) is used. memguard's own messages go to stderr, so the
command's stdout passes through untouched (a worker's JSON answer stays its last stdout line).

Usage:
  python memguard.py --limit-gb 9 --min-free-ram-gb 1.0 --min-free-commit-gb 2.0 [--log mem.csv] [--cwd DIR] -- <command...>
"""

import argparse
import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
ntdll = ctypes.WinDLL("ntdll")

JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9
JOB_OBJECT_MEMORY_USAGE_INFORMATION_CLASS = 28
JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
CREATE_SUSPENDED = 0x00000004
HIGH_PRIORITY_CLASS = 0x00000080
GB = 1024**3


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        (name, ctypes.c_ulonglong)
        for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
        )
    ]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wt.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wt.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wt.DWORD),
        ("SchedulingClass", wt.DWORD),
    ]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class JOBOBJECT_MEMORY_USAGE_INFORMATION(ctypes.Structure):
    _fields_ = [("JobMemory", ctypes.c_ulonglong), ("PeakJobMemoryUsed", ctypes.c_ulonglong)]


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


kernel32.CreateJobObjectW.restype = wt.HANDLE
kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
kernel32.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
kernel32.QueryInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p]
kernel32.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
kernel32.TerminateJobObject.argtypes = [wt.HANDLE, wt.UINT]
kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
kernel32.GetCurrentProcess.restype = wt.HANDLE
kernel32.SetPriorityClass.argtypes = [wt.HANDLE, wt.DWORD]
ntdll.NtResumeProcess.argtypes = [wt.HANDLE]


def _check(ok, what: str) -> None:
    """Raise OSError with the Windows error code when a kernel32 call fails."""
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error(), what)


def create_capped_job(limit_bytes: int) -> wt.HANDLE:
    """Create a job whose processes share a commit limit and die when the job closes."""
    job = kernel32.CreateJobObjectW(None, None)
    _check(job, "CreateJobObjectW")
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_JOB_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    info.JobMemoryLimit = limit_bytes
    _check(
        kernel32.SetInformationJobObject(
            job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS, ctypes.byref(info), ctypes.sizeof(info)
        ),
        "SetInformationJobObject",
    )
    return job


def job_memory(job: wt.HANDLE) -> tuple:
    """Return (current, peak) committed bytes of all processes in the job."""
    info = JOBOBJECT_MEMORY_USAGE_INFORMATION()
    ok = kernel32.QueryInformationJobObject(
        job, JOB_OBJECT_MEMORY_USAGE_INFORMATION_CLASS, ctypes.byref(info), ctypes.sizeof(info), None
    )
    return (info.JobMemory, info.PeakJobMemoryUsed) if ok else (0, 0)


def system_memory() -> MEMORYSTATUSEX:
    """Return Windows' current physical and commit memory status."""
    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status


def start_in_job(job: wt.HANDLE, command: list, cwd=None) -> subprocess.Popen:
    """Start the command suspended, put it in the job, then let it run (children inherit the job)."""
    proc = subprocess.Popen(command, creationflags=CREATE_SUSPENDED, cwd=cwd)
    handle = wt.HANDLE(int(proc._handle))
    _check(kernel32.AssignProcessToJobObject(job, handle), "AssignProcessToJobObject")
    ntdll.NtResumeProcess(handle)
    return proc


def watch(job, proc, args) -> int:
    """Poll memory until the command exits; stop the whole tree if Windows runs low."""
    log = open(args.log, "w", encoding="utf-8") if args.log else None
    if log:
        log.write("time,job_commit_gb,free_ram_gb,free_commit_gb,memory_load_pct\n")
    strikes, last_print = 0, 0.0
    while True:
        try:
            code = proc.wait(timeout=args.interval)
            break
        except subprocess.TimeoutExpired:
            pass
        except KeyboardInterrupt:  # Ctrl+C also reaches the child; wait for it to exit
            continue
        current, _peak = job_memory(job)
        status = system_memory()
        free_ram, free_commit = status.ullAvailPhys / GB, status.ullAvailPageFile / GB
        if log:
            log.write(f"{time.strftime('%H:%M:%S')},{current / GB:.2f},{free_ram:.2f},{free_commit:.2f},{status.dwMemoryLoad}\n")
            log.flush()
        low = free_ram < args.min_free_ram_gb or free_commit < args.min_free_commit_gb
        strikes = strikes + 1 if low else 0
        if low and time.time() - last_print > 5:
            print(f"[memguard] WARNING free RAM {free_ram:.1f} GB, free commit {free_commit:.1f} GB", file=sys.stderr, flush=True)
            last_print = time.time()
        if strikes >= args.strikes:
            print(
                f"\n[memguard] STOPPED the app to protect Windows: free RAM {free_ram:.1f} GB, "
                f"free commit {free_commit:.1f} GB (app was using {current / GB:.1f} GB).\n"
                "[memguard] Close some programs (browser tabs, chat apps) and start it again.",
                file=sys.stderr,
                flush=True,
            )
            kernel32.TerminateJobObject(job, 1)
            code = 1
            break
    _current, peak = job_memory(job)
    print(f"[memguard] peak memory used by the app: {peak / GB:.2f} GB (cap {args.limit_gb:.1f} GB)", file=sys.stderr, flush=True)
    if log:
        log.write(f"# peak_job_commit_gb={peak / GB:.2f}\n")
        log.close()
    return code


def main() -> int:
    """Parse options, start the command under the memory cap and watchdog, return its exit code."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit-gb", type=float, default=9.0, help="hard commit cap for the whole app")
    parser.add_argument("--min-free-ram-gb", type=float, default=1.0, help="stop if Windows' free RAM falls below")
    parser.add_argument("--min-free-commit-gb", type=float, default=2.0, help="stop if free RAM+pagefile falls below")
    parser.add_argument("--strikes", type=int, default=3, help="consecutive low readings before stopping")
    parser.add_argument("--interval", type=float, default=0.5, help="seconds between readings")
    parser.add_argument("--log", default=None, help="optional CSV of memory readings")
    parser.add_argument("--cwd", default=None, help="working folder for the command")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- followed by the command to run")
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("no command given (use: memguard.py [options] -- <command...>)")
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), HIGH_PRIORITY_CLASS)  # keep the watchdog responsive
    job = create_capped_job(int(args.limit_gb * GB))
    print(
        f"[memguard] cap {args.limit_gb:.1f} GB; stops the app if free RAM < {args.min_free_ram_gb:.1f} GB "
        f"or free commit < {args.min_free_commit_gb:.1f} GB",
        file=sys.stderr,
        flush=True,
    )
    proc = start_in_job(job, command, cwd=args.cwd)
    return watch(job, proc, args)


if __name__ == "__main__":
    sys.exit(main())

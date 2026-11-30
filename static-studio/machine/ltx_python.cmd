@echo off
REM The video maker's Python for /create-video (LTX 2.5 distilled int8, static-studio\scripts\video_worker.py): the ComfyUI
REM portable's Python (the worker starts a private ComfyUI with it), run inside the memory guard: hard cap 22 GB of commit; the job
REM is stopped if Windows' free RAM falls under 1 GB or free commit under 3 GB. A 5 s clip peaked at 17.3 GB of commit (measured
REM 2026-11-29), over the picture maker's 16 GB cap, so the video maker has its own launcher. Nothing else differs from
REM flux3_python.cmd. LTX_MEM_LOG, when set, names a CSV file the guard writes its memory readings to. Arguments pass through.
setlocal
set LOGARG=
if defined LTX_MEM_LOG set LOGARG=--log "%LTX_MEM_LOG%"
"C:\Users\Bulzart\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\python.exe" -I "%~dp0memguard.py" --limit-gb 22 --min-free-ram-gb 1.0 --min-free-commit-gb 3.0 %LOGARG% -- "C:\Users\Bulzart\Documents\AI\ComfyUI_windows_portable\python_embeded\python.exe" -s %*
exit /b %ERRORLEVEL%

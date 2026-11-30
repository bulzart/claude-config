@echo off
REM AWL_MUSIC_PYTHON for /analyze-with-loupe Static: the ACE-Step 1.5 venv's Python, run inside the memory guard
REM (hard cap 16 GB; stops the job if Windows' free RAM < 1 GB or free commit < 3 GB). Arguments and the working
REM folder (AWL_MUSIC_ROOT, set by the pipeline) pass through.
"C:\Users\Bulzart\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\python.exe" -I "%~dp0memguard.py" --limit-gb 16 --min-free-ram-gb 1.0 --min-free-commit-gb 3.0 -- "C:\Users\Bulzart\Documents\AI\ACE-Step-1.5\.venv\Scripts\python.exe" %*
exit /b %ERRORLEVEL%

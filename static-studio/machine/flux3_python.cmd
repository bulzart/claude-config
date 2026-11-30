@echo off
REM AWL_IMAGE_PYTHON for /analyze-with-loupe Static: the ComfyUI portable's Python (FLUX 3 Image Klein int8 runs in a private ComfyUI it
REM starts), run inside the memory guard (hard cap 16 GB; stops the job if Windows' free RAM < 1 GB or free commit < 3 GB). The worker
REM holds 5 GB of GPU memory back, which keeps a 1216x2160 image at about 12 GB of commit (measured 2026-11-06). Arguments pass through.
"C:\Users\Bulzart\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\python.exe" -I "%~dp0memguard.py" --limit-gb 16 --min-free-ram-gb 1.0 --min-free-commit-gb 3.0 -- "C:\Users\Bulzart\Documents\AI\ComfyUI_windows_portable\python_embeded\python.exe" -s %*
exit /b %ERRORLEVEL%

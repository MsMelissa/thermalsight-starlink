@echo off
REM Sync project code from WSL2 to Windows filesystem for visual validation.
REM Run from PowerShell: cd C:\starlink_win && .\scripts\sync_to_windows.bat
REM Syncs code + config + scenes + assets.

echo [Sync] Syncing code from WSL2 to C:\starlink_win ...

robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\thermalsight_ooda C:\starlink_win\thermalsight_ooda /MIR /NFL /NDL /NJH /NJS
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\scripts C:\starlink_win\scripts /MIR /NFL /NDL /NJH /NJS
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\config C:\starlink_win\config /MIR /NFL /NDL /NJH /NJS
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\scenes C:\starlink_win\scenes /MIR /NFL /NDL /NJH /NJS
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\tests C:\starlink_win\tests /MIR /NFL /NDL /NJH /NJS
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\deps C:\starlink_win\deps /MIR /NFL /NDL /NJH /NJS /XD .git __pycache__

echo [Sync] Syncing datacenter assets (first time may take a minute)...
robocopy \\wsl$\Ubuntu-22.04\home\melab\project\starlink\assets\datacenter C:\starlink_win\assets\datacenter /MIR /NFL /NDL /NJH /NJS /XD .git __pycache__

echo [Sync] Creating logs directory...
if not exist C:\starlink_win\logs mkdir C:\starlink_win\logs

echo [Sync] Done. Run visual validation:
echo   cd C:\isaacsim
echo   .\python.bat C:\starlink_win\scripts\starlink_windows.py

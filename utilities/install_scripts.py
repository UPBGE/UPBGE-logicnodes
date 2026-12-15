import bpy


app_version = bpy.app.version_file
v = f'{app_version[0]}.{app_version[1]}'


def windows_build():
    return f"""@echo off

:: Remove old Launcher files
rmdir .\\bin\\{v} /s /q
rmdir .\\bin\\blender.crt /s /q
rmdir .\\bin\\blender.shared /s /q
rmdir .\\bin\\engine.license /s /q
del .\\bin\\*.dll
del .\\bin\\*.exe

:: Generate build folder name: _build_YYYYMMDD_NN
for /f "tokens=*" %%i in ('powershell -NoProfile -Command "Get-Date -Format 'yyyyMMdd'"') do set BUILD_DATE=%%i
set /a BUILD_NUM=0
:find_num
set BUILD_NUM_PAD=0%BUILD_NUM%
set BUILD_NUM_PAD=%BUILD_NUM_PAD:~-2%
if not exist "_build_%BUILD_DATE%_%BUILD_NUM_PAD%" goto found_num
set /a BUILD_NUM+=1
goto find_num
:found_num
set BUILD_DIR=_build_%BUILD_DATE%_%BUILD_NUM_PAD%

.\\engine\\{v}\\python\\bin\\python -m pip install python-osc
.\\engine\\{v}\\python\\bin\\python -m pip install pyserial
.\\engine\\blender .\\bin\\launcher.blend --background --python build.py

:: Collect user excludes from build_exclude.txt (one file/folder name or wildcard per line, # for comments)
set "EXCLUDES="
if exist "build_exclude.txt" for /f "usebackq eol=# tokens=* delims=" %%l in ("build_exclude.txt") do call :add_exclude "%%l"

:: Move content (scripts are packed as a module into site-packages by build.py)
mkdir %BUILD_DIR%
mkdir "%BUILD_DIR%\\bin"
mkdir "%BUILD_DIR%\\data"
robocopy ".\\bin" ".\\%BUILD_DIR%\\bin" /s /e /xf *.blend *.blend1 *.blend11 %EXCLUDES% /xd %EXCLUDES%
robocopy ".\\data" ".\\%BUILD_DIR%\\data" /is /s /xf *.blend1 *.blend11 *~ %EXCLUDES% /xd scripts __pycache__ .vscode %EXCLUDES%

:: Resolve editable (dev-mode) installs into the build's site-packages
.\\engine\\{v}\\python\\bin\\python fix_editable_installs.py %BUILD_DIR%

:: Reload externally linked text datablocks in every .blend of the build
for /r ".\\%BUILD_DIR%\\data" %%f in (*.blend) do (
    .\\engine\\blender "%%f" --background --python reload_texts.py -- "%CD%\\data" "%CD%\\%BUILD_DIR%\\data"
)

:: Add some build information
echo Time of build: >> .\\%BUILD_DIR%\\build_data.log
echo %date% %time% >> .\\%BUILD_DIR%\\build_data.log

set /P "=Build Finished. Press any key to close this window." <nul & pause >nul & echo(
goto :eof

:add_exclude
set EXCLUDES=%EXCLUDES% %1
goto :eof
"""


build_exclude_header = """# Files and folders that build.windows.bat should NOT copy into the build (bin\\ and data\\).
# One name per line. Wildcards (* and ?) are supported. Lines starting with # are ignored.
# Each entry is matched against both file names and folder names, at any depth.
#
# Examples:
# *.psd
# *.xcf
# test_*
# old
"""


edit_game = '.\\engine\\blender .\\data\\levels\\main.blend\n'

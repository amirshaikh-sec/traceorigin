@echo off
setlocal
cd /d "%~dp0"
set "P=%CD%\.venv\Scripts\python.exe"
if exist "%P%" goto check
:setup
echo Creating a local Python environment and installing requirements.
py -3.11 -m venv .venv || goto fail
set "P=%CD%\.venv\Scripts\python.exe"
"%P%" -m pip install -r requirements.txt || goto fail
goto menu
:check
"%P%" -c "import importlib.metadata as m; assert m.version('mcp')=='1.29.0'" 2>nul || goto setup
:menu
echo 1. Demo with local MCP
echo 2. Ollama comparison - llama3.2:3b and qwen2.5:1.5b
echo 3. Automated tests
echo 4. Open the recorded live report
echo 5. Replay original evidence and run offline benchmark
echo 6. Policy suite and interactive approval
echo 7. Open study results
choice /c 1234567 /m "Select mode"
if errorlevel 7 goto guide
if errorlevel 6 goto policy
if errorlevel 5 goto bench
if errorlevel 4 goto sample
if errorlevel 3 goto tests
if errorlevel 2 goto live
"%P%" traceorigin.py --open || goto fail
goto end
:live
"%P%" traceorigin.py --models llama3.2:3b qwen2.5:1.5b --open || goto fail
goto end
:guide
start "" "START-HERE.html"
goto end
:policy
"%P%" controls.py || goto fail
"%P%" controls.py --interactive || goto fail
goto end
:bench
"%P%" reproduce.py || goto fail
"%P%" benchmark.py || goto fail
"%P%" challenge.py || goto fail
"%P%" validation.py || goto fail
"%P%" review.py || goto fail
goto end
:tests
"%P%" -m unittest -v || goto fail
goto end
:sample
start "" "sample\report.html"
goto end
:fail
echo Check errors above. See README.md for setup.
pause
exit /b 1
:end
pause

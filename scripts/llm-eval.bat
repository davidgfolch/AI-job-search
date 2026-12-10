@echo off
setlocal EnableDelayedExpansion

rem ──────────────────────  LLM quality harness launcher  ──────────────────────
rem Usage:
rem   scripts\llm-eval.bat            ask which golden tier and which model to run
rem   scripts\llm-eval.bat core       run one tier directly (same for failure/extra)
rem   scripts\llm-eval.bat status     golden-set size and the configured target
rem   scripts\llm-eval.bat models     model ids available on the Ollama server
rem   scripts\llm-eval.bat run --tier core --model qwen3.5:4b   (forwarded to llm_eval.cli)
rem
rem A run measures the model the workers use (or --model/--backend) against the
rem hand labels, next to the deterministic baseline. The venv is aiEnrich's, the
rem same one scripts\llm_eval\README.md uses.

where uv >nul 2>&1
if errorlevel 1 (
    echo uv not found; install it first ^(see READMEs\README_INSTALL.md^).
    exit /b 1
)

if "%~1"=="" goto :menu
if /i "%~1"=="failure" goto :run_tier
if /i "%~1"=="core" goto :run_tier
if /i "%~1"=="extra" goto :run_tier
if /i "%~1"=="help" goto :usage
if /i "%~1"=="-h" goto :usage
if /i "%~1"=="--help" goto :usage
call :cli %*
exit /b

:run_tier
call :cli run --tier %*
exit /b

:menu
call :choose_tier
if errorlevel 1 exit /b 2
call :choose_model
if errorlevel 1 exit /b 2
if defined model (
    call :cli run --tier !tier! --model "!model!"
) else (
    call :cli run --tier !tier!
)
exit /b

:choose_tier
echo.
echo LLM quality harness - choose the golden tier to run:
echo   1) failure   offers a human rejected ^(only the rejected field is judged^)
echo   2) core      hand-labelled offers ^(review them before trusting a number^)
echo   3) extra     hand-labelled first-pass offers
set "choice="
set "tier="
set /p "choice=Tier [1-3]: "
if not defined choice (
    echo No tier given.
    call :usage
    exit /b 2
)
if "!choice!"=="1" set "tier=failure"
if "!choice!"=="2" set "tier=core"
if "!choice!"=="3" set "tier=extra"
if /i "!choice!"=="failure" set "tier=failure"
if /i "!choice!"=="core" set "tier=core"
if /i "!choice!"=="extra" set "tier=extra"
if not defined tier (
    echo Unknown choice: '!choice!'
    call :usage
    exit /b 2
)
exit /b 0

rem Models come from the harness, so the picker shows exactly what --model can
rem target on the reachable Ollama server. Enter keeps the configured model.
:choose_model
set "model="
rem --out keeps the harness log lines out of the list.
set "model_list=%TEMP%\llm_eval_models_%RANDOM%.txt"
pushd "%~dp0"
uv run --project "..\apps\aiEnrich" python -m llm_eval.cli models --out "%model_list%" >nul 2>&1
popd
set "count=0"
for /f "usebackq delims=" %%m in ("%model_list%") do (
    set /a count+=1
    set "model[!count!]=%%m"
)
del "%model_list%" >nul 2>&1
echo.
if !count! GEQ 1 (
    echo Models on the Ollama server:
    for /l %%i in (1,1,!count!) do echo   %%i^) !model[%%i]!
) else (
    echo No local models listed ^(no Ollama server answering^).
)
echo   Enter^) the model the workers are configured with
set "choice="
set /p "choice=Model [1-!count!, id, or Enter]: "
if not defined choice exit /b 0
echo(!choice!| findstr /r "^[0-9][0-9]*$" >nul
if errorlevel 1 (
    set "model=!choice!"
    exit /b 0
)
if !choice! LSS 1 goto :bad_model
if !choice! GTR !count! goto :bad_model
set "model=!model[%choice%]!"
exit /b 0

:bad_model
echo Unknown model number: '!choice!'
exit /b 2

:usage
echo Usage: %~nx0 [failure^|core^|extra^|status^|models^|run ...]
echo   no argument: ask which tier and model to run
exit /b 0

:cli
rem Run from scripts\ so `python -m llm_eval.cli` imports the package.
pushd "%~dp0" >nul 2>&1 || exit /b 1
uv run --project "..\apps\aiEnrich" python -m llm_eval.cli %*
set "code=!errorlevel!"
popd >nul 2>&1
exit /b !code!

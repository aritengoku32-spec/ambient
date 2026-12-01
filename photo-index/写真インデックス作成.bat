@echo off
chcp 65001 > nul
cd /d "%~dp0"
if "%~1"=="" (
  echo 写真のフォルダを、このファイルの上にドラッグ＆ドロップしてください。
  pause
  exit /b
)
where py > nul 2>&1 && (set PY=py) || (set PY=python)
%PY% -c "import PIL" > nul 2>&1 || (
  echo 初回のみ：必要な部品をインストールします...
  %PY% -m pip install --quiet pillow pillow-heif
)
:loop
if "%~1"=="" goto end
echo 作成中: %~1
%PY% "%~dp0photo_index.py" "%~1"
shift
goto loop
:end
pause

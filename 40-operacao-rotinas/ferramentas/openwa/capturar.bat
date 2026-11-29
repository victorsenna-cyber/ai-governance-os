@echo off
rem Botao "Capturar WhatsApp". O atalho da area de trabalho aponta para este arquivo. A logica toda mora no capturar.py.
rem Dois modos:
rem   servidor: com OPENWA_SERVIDOR=usuario@host no ambiente, a captura roda no servidor (vps\captura.sh chat ...,
rem             instalado pelo publicar.py) e depois o PC puxa o que veio pelo sincronizar.py.
rem   local:    sem OPENWA_SERVIDOR, sobe o Docker e o OpenWA se precisar e roda a captura aqui.
chcp 65001 >nul
title Capturar WhatsApp (OpenWA)

if "%OPENWA_SERVIDOR%"=="" goto local
ssh -o BatchMode=yes %OPENWA_SERVIDOR% /srv/openwa/captura.sh chat %*
py -X utf8 "%~dp0..\sincronizar.py"
if "%~1"=="" pause
exit /b 0

:local
set "OPENWA=%~dp0..\..\..\..\..\repos-externos\OpenWA"
set n=0

docker info >nul 2>&1
if not errorlevel 1 goto pronto
echo Abrindo o Docker Desktop...
start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
:espera
timeout /t 3 /nobreak >nul
docker info >nul 2>&1
if not errorlevel 1 goto pronto
set /a n+=1
if %n% lss 40 goto espera
echo O Docker nao subiu em 2 minutos. Abra o Docker Desktop e tente de novo.
pause
exit /b 1

:pronto
pushd "%OPENWA%"
docker compose -f docker-compose.dev.yml up -d
popd

py "%~dp0capturar.py" %*
echo.
pause

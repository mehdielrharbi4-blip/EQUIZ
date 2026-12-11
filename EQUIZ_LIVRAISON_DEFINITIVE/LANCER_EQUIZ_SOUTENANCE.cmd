@echo off
setlocal
if not exist "%~dp0EQUIZ_SOUTENANCE_FINAL.ps1" (
 echo Fichier EQUIZ_SOUTENANCE_FINAL.ps1 absent. Placez les deux fichiers ensemble.
 pause
 exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0EQUIZ_SOUTENANCE_FINAL.ps1" -TesterIA
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Verification non validee. Consulter le message ci-dessus.
pause
exit /b %RESULT%

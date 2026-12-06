@echo off
rem FE 3090 local profile: kiekvienas paleidimas daro kita new-machine.ps1 zingsni
rem (probe -> profile -> test -> package). Unlock stage: prideti -StageUnlock.
cd /d C:\AI\gpu-unlock\Windows-GPU-UNLOCK
set GIT_CONFIG_COUNT=1
set GIT_CONFIG_KEY_0=safe.directory
set GIT_CONFIG_VALUE_0=*
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\research\profile\new-machine.ps1 -Drive G -WindowsEspGuid 8da35b62-1d71-4b36-884b-0c35e765b3d3 -Assets C:\AI\gpu-unlock\assets -Clang C:\tools\LLVM20\bin\clang.exe -LldLink C:\tools\LLVM20\bin\lld-link.exe -Python C:\Python311\python.exe %*
pause

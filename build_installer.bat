@echo off
setlocal
title Build Dropora_Setup.exe

if not exist "dist\Dropora\Dropora.exe" (
    echo [ERROR] dist\Dropora\Dropora.exe not found! Run build_exe.bat first.
    exit /b 1
)
if not exist "dist\Dropora\LICENSE" (
    echo [ERROR] Application license is missing from the build payload.
    exit /b 1
)
if not exist "dist\Dropora\THIRD_PARTY_NOTICES.md" (
    echo [ERROR] Third-party notices are missing from the build payload.
    exit /b 1
)
if not exist "dist\Dropora\LICENSES\python" (
    echo [ERROR] Python package license notices are missing from the build payload.
    exit /b 1
)

set "ISCC_PATH=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist "%ISCC_PATH%" (
    echo [INFO] Inno Setup 6 found. Compiling Filee_Win7_Setup.iss...
    "%ISCC_PATH%" "installer\Filee_Win7_Setup.iss"
    exit /b %errorlevel%
)

echo [INFO] Inno Setup 6 not found. Packaging --onedir payload and compiling native .NET Setup Wizard...
if not exist "build" mkdir "build"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\Dropora\*' -DestinationPath 'build\Dropora_Payload.zip' -Force"
if errorlevel 1 (
    echo [ERROR] Failed to compress dist\Dropora payload!
    exit /b 1
)

set "CSC_PATH=C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
"%CSC_PATH%" /nologo /target:winexe /platform:x64 /optimize+ ^
    /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll ^
    /out:"dist\Dropora_Setup.exe" ^
    /win32icon:"assets\filee.ico" ^
    /win32manifest:"win7_compat.manifest" ^
    /resource:build\Dropora_Payload.zip,Dropora_Payload.zip ^
    /resource:assets\filee.ico,filee.ico ^
    /resource:assets\filee.png,filee.png ^
    installer\SetupWizard.cs

if errorlevel 1 (
    echo [ERROR] Failed to build Dropora_Setup.exe!
    exit /b 1
)

echo [OK] dist\Dropora_Setup.exe built successfully.

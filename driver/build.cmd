@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
if "%~1"=="" exit /b 2
set "W=%~f1"
set V=10.0.26100.0
set O=.
cl /nologo /c /kernel /O2 /GS /W3 /Zl /D_AMD64_ /DAMD64 /D_WIN64 /D_WIN32_WINNT=0x0A00 /DNTDDI_VERSION=0x0A000008 /DKMDF_VERSION_MAJOR=1 /DKMDF_VERSION_MINOR=27 /I"%W%\Include\%V%\km" /I"%W%\Include\%V%\shared" /I"%W%\Include\wdf\kmdf\1.27" /Fofilter.obj %O%\filter.c || exit /b 1
link /nologo /driver /kernel /subsystem:native /entry:FxDriverEntry /nodefaultlib /release /dynamicbase /nxcompat /out:%O%\C270Limit.sys /libpath:"%W%\Lib\%V%\km\x64" /libpath:"%W%\Lib\wdf\kmdf\x64\1.27" filter.obj WdfDriverEntry.lib WdfLdr.lib ntoskrnl.lib hal.lib BufferOverflowFastFailK.lib



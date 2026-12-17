[CmdletBinding()]
param([Parameter(Mandatory)][string]$Wdk)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path $Wdk).Path
$version = '10.0.26100.0'
$env:PATH = "$root\build\$version\bin\x64;$env:PATH"
Push-Location $PSScriptRoot
try {
    & .\build.cmd $root
    if ($LASTEXITCODE) {throw "Compiler or linker failed: $LASTEXITCODE"}
    foreach ($mode in '/w','/h') {
        & "$root\tools\$version\x64\infverif.exe" $mode C270Limit.inf
        if ($LASTEXITCODE) {throw "InfVerif failed: $mode"}
    }
    & "$root\bin\$version\x86\Inf2Cat.exe" /driver:. /os:10_VB_X64,10_CO_X64,10_NI_X64,10_GE_X64
    if ($LASTEXITCODE) {throw 'Inf2Cat failed'}
    & makecab.exe /f submission.ddf
    if ($LASTEXITCODE) {throw 'MakeCab failed'}
    $check = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
    New-Item $check -ItemType Directory | Out-Null
    & expand.exe C270Limit-unsigned.cab '-F:*' $check
    if ($LASTEXITCODE) {throw 'Cabinet expansion failed'}
    foreach ($ext in 'sys','inf','cat','pdb') {
        $name = "C270Limit.$ext"
        if ((Get-FileHash $name).Hash -ne (Get-FileHash "$check\C270Limit\$name").Hash) {
            throw "CAB content mismatch for $name"
        }
    }
    Get-FileHash C270Limit-unsigned.cab | Format-List
} finally {
    Pop-Location
}

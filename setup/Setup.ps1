param([ValidateSet("Install","Remove","Check")] [string]$Action="Check", [switch]$ElevationRequested)
$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
$pin="B707E1CB8B222883852889CE3832C39345A7A19E"
$hashes=@{
 "package\C270Limit.sys"="2FB58DEFB2E14EDCEC010B95BDAA6751DF07966D94E63D3A2C06D20B07263F0B"
 "package\C270Limit.inf"="58127A49828EA78C29036274662C4444728510065D92153B862F6520F886E873"
 "package\C270Limit.cat"="F0AE3EE9B6E6470C4EF99692723A4168D8EB857CD51D79E6BB9ECE43F8F9CC21"
 "test.cer"="B1E502D9D496CE8996FB5B1E4ACA3CAC2745584856CC1BF8D8538D2087414BA9"
}
function Get-OurPackage {
 foreach($d in Get-WindowsDriver -Online | Where-Object { $_.OriginalFileName -like '*\C270Limit.inf' }){
  $sys=Join-Path (Split-Path $d.OriginalFileName) C270Limit.sys
  if($d.Driver -match '^oem\d+\.inf$' -and (Get-FileHash -LiteralPath $sys).Hash -eq $hashes['package\C270Limit.sys']){$d.Driver}
 }
}
function Remove-Filter {
 foreach($inf in Get-OurPackage){
  & pnputil.exe /delete-driver $inf /uninstall
  if($LASTEXITCODE -notin 0,3010){throw "Removal failed for $inf"}
 }
 foreach($s in 'TrustedPublisher','Root'){
  $p="Cert:\LocalMachine\$s\$pin"
  if(Test-Path $p){Remove-Item -LiteralPath $p}
 }
 Write-Host "Cleanup finished. Restart Windows if prompted."
}
try {
 if($Action -ne 'Check' -and !([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){
  if($ElevationRequested){throw 'Administrator permission was not granted.'}
  $proc=Start-Process powershell.exe -Verb RunAs -ArgumentList ('-NoProfile -File "' + $PSCommandPath + '" -ElevationRequested -Action '+$Action) -Wait -PassThru
  exit $proc.ExitCode
 }
 if($Action -eq 'Remove'){Remove-Filter;exit 0}
 foreach($file in $hashes.Keys){
  if((Get-FileHash -LiteralPath $file).Hash -ne $hashes[$file]){throw "Unexpected file: $file"}
 }
 $cert=New-Object System.Security.Cryptography.X509Certificates.X509Certificate2((Resolve-Path test.cer).Path)
 if($cert.HasPrivateKey -or $cert.Thumbprint -ne $pin -or $cert.NotAfter -lt (Get-Date) -or $cert.NotBefore -gt (Get-Date)){throw 'Invalid or expired test certificate'}
 if($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or [Environment]::OSVersion.Version.Build -lt 19041){throw 'Requires Windows 10 2004+ or Windows 11 x64'}
 $camera=Get-CimInstance Win32_PnPEntity -Filter "PNPClass='Camera'" | Where-Object {$_.HardwareID -contains 'USB\VID_046D&PID_0825&REV_0012&MI_00'}
 if(!$camera){throw 'No matching C270 REV_0012 video interface found.'}
 Write-Host 'Package hashes and camera hardware ID match.'
 if((Get-ItemPropertyValue HKLM:\SYSTEM\CurrentControlSet\Control SystemStartOptions) -notmatch '\bTESTSIGNING\b'){throw 'This experimental driver requires a test-signing lab boot. No changes made.'}
 if($Action -eq 'Check'){Write-Host 'Test mode active. Read-only check complete.';exit 0}
 if((Get-Service C270Limit -ErrorAction SilentlyContinue).Status -eq 'Running' -or (Get-WindowsDriver -Online | Where-Object { $_.OriginalFileName -like '*\C270Limit.inf' })){throw 'Existing C270Limit installation detected. Remove it with its original installer first.'}
 if(Get-OurPackage){throw 'Already staged. Run Remove first.'}
 Write-Host 'Experimental kernel driver. Adds one test certificate to machine Root and TrustedPublisher. May interrupt video or crash Windows. Remove before returning to normal boot.'
 if((Read-Host 'Type INSTALL to proceed') -cne 'INSTALL'){exit 1}
 try {
  foreach($store in 'Root','TrustedPublisher'){Import-Certificate -FilePath test.cer -CertStoreLocation "Cert:\LocalMachine\$store" | Out-Null}
  foreach($ext in 'sys','cat'){
   $sig=Get-AuthenticodeSignature "package\C270Limit.$ext"
   if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $pin){throw "Signature failed: $ext"}
  }
  & pnputil.exe /add-driver package\C270Limit.inf /install
  if($LASTEXITCODE -ne 0){throw "PnPUtil exit $LASTEXITCODE"}
  if((Get-Service C270Limit).Status -ne 'Running'){throw 'Filter did not start'}
  Write-Host 'Filter running. Reopen your app and verify video at 25 fps.'
 } catch {Write-Warning $_.Exception.Message;Remove-Filter;throw}
} catch {Write-Warning $_.Exception.Message; if($Action -ne 'Check'){Read-Host 'Press Enter to close'};exit 1}




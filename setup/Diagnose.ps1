param([ValidateSet(15,20,25,30)][int]$Fps=25,[ValidateRange(1,120)][int]$Seconds=6,[ValidateSet("320x240","640x480","1280x720")][string]$Size="1280x720",[switch]$Audio,[string]$Video,[string]$Microphone,[string]$FFmpeg="ffmpeg.exe")
$ErrorActionPreference='Stop'
$FFmpeg=(Get-Command -Name $FFmpeg -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
function Invoke-Media([string]$Arguments,[int]$Deadline){
 $p=New-Object Diagnostics.Process
 $p.StartInfo.FileName=$FFmpeg
 $p.StartInfo.Arguments="-nostdin -hide_banner -nostats "+$Arguments
 $p.StartInfo.UseShellExecute=$false
 $p.StartInfo.CreateNoWindow=$true
 $p.StartInfo.RedirectStandardOutput=$true
 $p.StartInfo.RedirectStandardError=$true
 $p.StartInfo.StandardErrorEncoding=[Text.Encoding]::UTF8
 $null=$p.Start()
 $output=$p.StandardOutput.ReadToEndAsync()
 $err=$p.StandardError.ReadToEndAsync()
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $timeout=!$p.WaitForExit($Deadline*1000)
 if($timeout){$p.Kill();$p.WaitForExit()}
 $watch.Stop()
 [pscustomobject]@{exit=$p.ExitCode;timedout=$timeout;out=$output.Result;err=$err.Result;elapsed=$watch.Elapsed.TotalSeconds}
 $p.Dispose()
}
$dev=Invoke-Media '-list_devices true -f dshow -i dummy' 10
function Select-Camera($kind,$override){
 $items=@([regex]::Matches($dev.err,'(?m)"([^"]+)" \('+ $kind +'\)')|ForEach-Object {$_.Groups[1].Value})
 if($override){if($items -contains $override){return $override};throw "Requested $kind device is unavailable"}
 $match=@($items|Where-Object {$_ -match 'C270'})
 if($match.Count -eq 1){return $match[0]}
 if(!$override -and $kind -eq 'video' -and $items.Count -eq 1 -and $items[0] -eq 'USB Video Device'){
  $devices=@(Get-CimInstance Win32_PnPEntity -Filter "PNPClass='Camera'")
  if($devices.Count -eq 1 -and $devices[0].HardwareID -contains 'USB\VID_046D&PID_0825&REV_0012&MI_00'){return $items[0]}
 }
 throw "No unique C270 $kind detected ($($items.Count) devices). Supply the exact device name."
}
$name=Select-Camera 'video' $Video
$inputName='video='+$name
$audioOptions=''
if($Audio){
 $inputName+=':audio='+(Select-Camera 'audio' $Microphone)
 $audioOptions='-map 0:a -af volumedetect'
}
$opts=Invoke-Media ('-list_options true -f dshow -i "video='+$name+'"') 10
$source='-f dshow -video_size '+$Size+' -framerate '+$Fps+' -vcodec mjpeg -i "'+$inputName+'"'
if($inputName.Contains('"')){throw 'Unexpected device name'}
$retried=$false
$test=Invoke-Media ($source+' -t '+$Seconds+' -map 0:v '+$audioOptions+' -vf "signalstats,metadata=print:file=-" -fps_mode passthrough -f null NUL') ($Seconds+12)
if($test.exit -ne 0 -and $test.err -match 'already in use|device busy'){
 Write-Warning 'Camera may be busy. Close other camera previews. Retrying once in five seconds.'
 $retried=$true
 Start-Sleep -Seconds 5
 $test=Invoke-Media ($source+' -t '+$Seconds+' -map 0:v '+$audioOptions+' -vf "signalstats,metadata=print:file=-" -fps_mode passthrough -f null NUL') ($Seconds+12)
}
$values=@([regex]::Matches($test.out,'YAVG=([\d.]+)')|ForEach-Object {[double]$_.Groups[1].Value})
$change=@([regex]::Matches($test.out,'YDIF=([\d.]+)')|Where-Object {[double]$_.Groups[1].Value -gt 0.1})
$times=@([regex]::Matches($test.out,'pts_time:([\d.]+)')|ForEach-Object {[double]$_.Groups[1].Value})
$measured=if($times.Count -gt 1 -and $times[-1] -gt $times[0]){[math]::Round(($times.Count-1)/($times[-1]-$times[0]),3)}
$frames=$values.Count
$white=@($values|Where-Object {$_ -gt 240}).Count
$errline=$test.err -split "\r?\n" | Where-Object {$_ -match 'Could not|Error opening|failed|busy|not found|denied'} | Select-Object -First 1
[pscustomobject]@{
 Status=$(if($test.timedout){'Timed out'}elseif($test.exit -and $test.err -match 'already in use|device busy'){'Possibly busy'}elseif(!$frames -or $test.exit){'Capture failed'}elseif($white -ge 0.95*$frames){'Near-white frames'}elseif($frames -gt 10 -and !$change.Count){'Static image'}elseif($measured -and $measured -lt (0.8*$Fps)){'Low frame rate'}else{'Frames received'})
 Retried=$retried
 Size=$Size; FPS=$Fps; Audio=$Audio.IsPresent; Modes30=[regex]::Matches($opts.err,'max s=\d+x\d+ fps=30').Count
 Frames=$frames; Measured=$measured; White=$white; Changes=$change.Count; Samples=([regex]::Matches($test.err,'n_samples:\s*(\d+)')|ForEach-Object {[long]$_.Groups[1].Value}|Measure-Object -Maximum).Maximum
 Elapsed=[math]::Round($test.elapsed,2); Exit=$test.exit; Timeout=$test.timedout; ErrorText=$errline
}







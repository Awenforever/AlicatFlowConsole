$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\step2.log'
$out = New-Object System.Collections.Generic.List[string]
function Send-Cmd($obj) {
  $c = New-Object System.Net.Sockets.TcpClient
  $c.Connect('127.0.0.1', 8765)
  $s = $c.GetStream()
  $w = New-Object System.IO.StreamWriter($s)
  $r = New-Object System.IO.StreamReader($s)
  $w.WriteLine((ConvertTo-Json $obj -Compress)); $w.Flush()
  $line = $r.ReadLine()
  $w.Close(); $r.Close(); $c.Close()
  return $line
}
function MassUnits($device) {
  $t = (Send-Cmd @{ cmd='table'; device=$device }) | ConvertFrom-Json
  $m = [regex]::Match($t.table, 'Mass\s+signed\s+\S+\s+\S+\s+(\S+)')
  return $m.Groups[1].Value
}
$out.Add('=== step 2: A unit SLPM -> SCCM -> SLPM ===')
$out.Add('reg18 before : ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=18 }))
$out.Add('units before : ' + (MassUnits 'SN66740'))
$out.Add('--- write 33792 (SCCM) ---')
$out.Add('write        : ' + (Send-Cmd @{ cmd='reg_write'; device='SN66740'; reg=18; value=33792; expect_current=32768 }))
Start-Sleep -Milliseconds 600
$out.Add('units now    : ' + (MassUnits 'SN66740'))
$out.Add('frame now    : ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=18 }))
$out.Add('--- restore 32768 (SLPM) ---')
$out.Add('write        : ' + (Send-Cmd @{ cmd='reg_write'; device='SN66740'; reg=18; value=32768; expect_current=33792 }))
Start-Sleep -Milliseconds 600
$out.Add('units restored: ' + (MassUnits 'SN66740'))
$out.Add('reg18 final  : ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=18 }))
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
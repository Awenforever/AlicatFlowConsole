$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\gas-test.log'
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
function Frame($device) {
  $st = (Send-Cmd @{ cmd='state' }) | ConvertFrom-Json
  $d = $st.devices | Where-Object { $_.id -eq $device }
  return ($d.unit + ' gas=' + $d.gas)
}
$out.Add('=== gas write test on B (CH4 id 2 -> N2 id 8 -> back) ===')
$out.Add('reg 125 before : ' + (Send-Cmd @{ cmd='reg'; device='SN565229'; reg=125 }))
$out.Add('frame before   : ' + (Frame 'SN565229'))
$out.Add('--- write 8 (N2) ---')
$out.Add('write          : ' + (Send-Cmd @{ cmd='reg_write'; device='SN565229'; reg=125; value=8; expect_current=2 }))
Start-Sleep -Milliseconds 900
$out.Add('reg 125 now    : ' + (Send-Cmd @{ cmd='reg'; device='SN565229'; reg=125 }))
$out.Add('frame now      : ' + (Frame 'SN565229'))
$out.Add('--- restore 2 (CH4) ---')
$out.Add('write          : ' + (Send-Cmd @{ cmd='reg_write'; device='SN565229'; reg=125; value=2; expect_current=8 }))
Start-Sleep -Milliseconds 900
$out.Add('reg 125 final  : ' + (Send-Cmd @{ cmd='reg'; device='SN565229'; reg=125 }))
$out.Add('frame final    : ' + (Frame 'SN565229'))
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
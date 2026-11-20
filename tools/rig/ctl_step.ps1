$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\ctl-step.log'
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
$out.Add('--- state ---')
$st = (Send-Cmd @{ cmd='state' }) | ConvertFrom-Json
$out.Add('connected=' + $st.connected + ' read_only=' + $st.read_only)
foreach ($d in $st.devices) { $out.Add($d.unit + ' ' + $d.id + ' sp=' + $d.setpoint + ' m=' + $d.mass_flow + ' P=' + $d.pressure + ' gas=' + $d.gas + ' fs=' + $d.full_scale) }
$out.Add('--- set F 1.2 sccm hold 10s ---')
$ack = Send-Cmd @{ cmd='set'; device='scan_f'; value=1.2; hold_s=10 }
$out.Add('ack=' + $ack)
for ($i = 1; $i -le 13; $i++) {
  Start-Sleep -Milliseconds 1000
  $s2 = (Send-Cmd @{ cmd='state' }) | ConvertFrom-Json
  $f = $s2.devices | Where-Object { $_.unit -eq 'F' }
  $b = $s2.devices | Where-Object { $_.unit -eq 'B' }
  $out.Add('t+' + $i + 's  F sp=' + $f.setpoint + ' m=' + $f.mass_flow + ' P=' + $f.pressure + '   B m=' + $b.mass_flow + ' P=' + $b.pressure)
}
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
param(
  [string]$Device = 'SN565229',
  [double]$Value = 25.0,
  [int]$Hold = 10
)
$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\ctl-one.log'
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
$out.Add('device=' + $Device + ' value=' + $Value + ' hold=' + $Hold)
$ack = Send-Cmd @{ cmd='set'; device=$Device; value=$Value; hold_s=$Hold }
$out.Add('ack=' + $ack)
for ($i = 1; $i -le ($Hold + 4); $i++) {
  Start-Sleep -Milliseconds 1000
  $st = (Send-Cmd @{ cmd='state' }) | ConvertFrom-Json
  $line = 't+' + $i + 's'
  foreach ($d in ($st.devices | Sort-Object unit)) { $line += ('  ' + $d.unit + ' sp=' + $d.setpoint + ' m=' + $d.mass_flow + ' P=' + $d.pressure) }
  $out.Add($line)
}
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
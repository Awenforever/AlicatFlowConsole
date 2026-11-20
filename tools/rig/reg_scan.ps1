$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\reg-scan.log'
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
$devices = @('SN66740','SN565229','SN61953','scan_f')
$regs = 1..40 + 120..128
foreach ($d in $devices) {
  $out.Add('=== ' + $d + ' ===')
  foreach ($reg in $regs) {
    $reply = Send-Cmd @{ cmd='reg'; device=$d; reg=$reg } | ConvertFrom-Json
    if ($reply.ok) {
      $num = ($reply.line -split '=')[-1].Trim()
      $out.Add(('{0,3} = {1}' -f $reg, $num))
    }
  }
}
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\step1.log'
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
$out.Add('=== step 1: same-value write-back, A register 18 ===')
$out.Add('reg 18 before : ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=18 }))
$out.Add('table before  : ' + ((Send-Cmd @{ cmd='table'; device='SN66740' }) | ConvertFrom-Json).table.Substring(0, 240))
$out.Add('write same    : ' + (Send-Cmd @{ cmd='reg_write'; device='SN66740'; reg=18; value=32768; expect_current=32768 }))
$out.Add('reg 18 after  : ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=18 }))
$t = (Send-Cmd @{ cmd='table'; device='SN66740' }) | ConvertFrom-Json
$m = [regex]::Match($t.table, 'Mass\s+signed\s+\S+\s+\S+\s+(\S+)')
$out.Add('mass units    : ' + $m.Groups[1].Value)
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
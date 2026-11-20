$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\reg-same.log'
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
$out.Add('--- A gas register 46, same-value write-back ---')
$out.Add('read before:  ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=46 }))
$out.Add('same write :  ' + (Send-Cmd @{ cmd='reg_same'; device='SN66740'; reg=46 }))
$out.Add('read after :  ' + (Send-Cmd @{ cmd='reg'; device='SN66740'; reg=46 }))
$out.Add('data frame :  ' + (Send-Cmd @{ cmd='state' }))
[IO.File]::WriteAllLines($log, $out, (New-Object System.Text.UTF8Encoding($false)))
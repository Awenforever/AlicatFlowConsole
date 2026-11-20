$ErrorActionPreference = 'Continue'
$log = 'C:\Users\lc\micro-open.log'
'start ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss.fff') | Out-File $log -Encoding utf8

# device table: port, unit, open value, decimals
$devices = @(
  @{ port='COM12'; unit='B'; open='1.00'; name='CH4 500sccm' },
  @{ port='COM13'; unit='A'; open='0.010'; name='He 2slpm' },
  @{ port='COM13'; unit='E'; open='1.0';  name='Air 250slpm' },
  @{ port='COM11'; unit='F'; open='0.06'; name='C2H4 12sccm' }
)

$ports = @{}
foreach ($d in $devices) {
  if ($ports.ContainsKey($d.port)) { continue }
  $sp = New-Object System.IO.Ports.SerialPort $d.port, 19200, 'None', 8, 'One'
  $sp.ReadTimeout = 400; $sp.WriteTimeout = 400
  try { $sp.Open() } catch { ('OPEN FAIL ' + $d.port + ': ' + $_.Exception.Message) | Out-File $log -Append -Encoding utf8 }
  Start-Sleep -Milliseconds 120
  $ports[$d.port] = $sp
}

function Ask($port, $cmd) {
  $sp = $ports[$port]
  if (-not $sp -or -not $sp.IsOpen) { return '<closed>' }
  $sp.DiscardInBuffer()
  try { $sp.Write($cmd + "`r") } catch { return ('<txerr ' + $_.Exception.Message + '>') }
  Start-Sleep -Milliseconds 90
  $buf = New-Object byte[] 256
  $n = 0
  try { $n = $sp.Read($buf, 0, 256) } catch { $n = 0 }
  if ($n -le 0) { return '<no reply>' }
  return ([System.Text.Encoding]::ASCII.GetString($buf, 0, $n)).Trim()
}

'--- before ---' | Out-File $log -Append -Encoding utf8
foreach ($d in $devices) { ('BEFORE ' + $d.port + ' ' + $d.unit + ' ' + (Ask $d.port $d.unit)) | Out-File $log -Append -Encoding utf8 }

'--- opening (ONE write per device) ---' | Out-File $log -Append -Encoding utf8
foreach ($d in $devices) {
  $cmd = $d.unit + 'S' + $d.open
  $reply = Ask $d.port $cmd
  ('OPEN ' + $d.name + ' TX=' + $cmd + ' RX=' + $reply + ' t=' + (Get-Date).ToString('HH:mm:ss.fff')) | Out-File $log -Append -Encoding utf8
}

# 10 s window, sample every second
$sw = [System.Diagnostics.Stopwatch]::StartNew()
for ($i = 0; $i -lt 10; $i++) {
  Start-Sleep -Milliseconds 1000
  $line = ('t+' + [int]$sw.Elapsed.TotalSeconds + 's')
  foreach ($d in $devices) {
    $r = Ask $d.port $d.unit
    $line += (' | ' + $d.unit + ':' + $r)
  }
  $line | Out-File $log -Append -Encoding utf8
}

'--- closing (ONE write per device, unconditional) ---' | Out-File $log -Append -Encoding utf8
foreach ($d in $devices) {
  $closeCmd = $d.unit + 'S0'
  $reply = Ask $d.port $closeCmd
  ('CLOSE ' + $d.name + ' TX=' + $closeCmd + ' RX=' + $reply + ' t=' + (Get-Date).ToString('HH:mm:ss.fff')) | Out-File $log -Append -Encoding utf8
}

Start-Sleep -Milliseconds 1500
'--- after ---' | Out-File $log -Append -Encoding utf8
foreach ($d in $devices) { ('AFTER ' + $d.port + ' ' + $d.unit + ' ' + (Ask $d.port $d.unit)) | Out-File $log -Append -Encoding utf8 }

foreach ($k in $ports.Keys) { try { $ports[$k].Close() } catch { } }
'done' | Out-File $log -Append -Encoding utf8
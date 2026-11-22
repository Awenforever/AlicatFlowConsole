from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'build.ps1'
t = p.read_text(encoding='utf-8')
old = 'Write-Output "built: $dist"'
new = ('# A downloaded zip (or a pip cache) can carry the Mark-of-the-Web, and' + chr(10) +
       '# Windows then shows "publisher could not be verified" on every launch.' + chr(10) +
       '# Strip it from what we just produced so the operator never sees it.' + chr(10) +
       'Get-ChildItem -LiteralPath $dist -Recurse -File -ErrorAction SilentlyContinue | Unblock-File' + chr(10) +
       'if (Test-Path $zip) { Unblock-File -LiteralPath $zip }' + chr(10) +
       chr(10) + 'Write-Output "built: $dist"')
assert old in t
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('build unblocks its own output')
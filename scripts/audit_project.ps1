$ErrorActionPreference = "Continue"
$root = (Get-Location).Path
$out = Join-Path $root "AUDIT_REPORT.md"
$skip = '\\(\.venv|venv|node_modules|\.git|__pycache__|dist|build|\.next|outputs|output|media)\\'
$files = Get-ChildItem -Path $root -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch $skip }
function Rel($f) { $f.FullName.Substring($root.Length + 1) }
$r = New-Object System.Collections.Generic.List[string]
$r.Add("# AUDIT REPORT - $(Get-Date -Format 'yyyy-MM-dd HH:mm')")
$r.Add("Root: $root")

$r.Add(""); $r.Add("## 1. Top-level items")
Get-ChildItem $root | Where-Object { $_.Name -notin @('.venv','venv','node_modules','.git') } | ForEach-Object { $r.Add("- $($_.Name)") }

$r.Add(""); $r.Add("## 2. File counts by extension")
$files | Group-Object Extension | Sort-Object Count -Descending | Select-Object -First 15 | ForEach-Object { $r.Add("- $($_.Name): $($_.Count)") }

$r.Add(""); $r.Add("## 3. Python modules (max 300)")
$py = $files | Where-Object { $_.Extension -eq '.py' }
$py | Select-Object -First 300 | ForEach-Object { $r.Add("- $(Rel $_)") }

$r.Add(""); $r.Add("## 4. FastAPI routes")
$py | Select-String -Pattern '@\w+\.(get|post|put|delete|patch)\(' | ForEach-Object { $r.Add("- $(Rel $_.Path):$($_.LineNumber) $($_.Line.Trim())") }

$r.Add(""); $r.Add("## 5. Streamlit files")
$py | Select-String -Pattern 'import streamlit|st\.sidebar|st\.set_page_config' -List | ForEach-Object { $r.Add("- $(Rel $_.Path)") }

$r.Add(""); $r.Add("## 6. React (package.json + src)")
$files | Where-Object { $_.Name -eq 'package.json' } | ForEach-Object { $r.Add("- $(Rel $_)") }
$files | Where-Object { $_.Extension -in '.jsx','.tsx','.js','.ts' -and $_.FullName -match '\\src\\' } | Select-Object -First 300 | ForEach-Object { $r.Add("- $(Rel $_)") }

$r.Add(""); $r.Add("## 7. Database")
$files | Where-Object { $_.Extension -in '.db','.sqlite','.sqlite3' } | ForEach-Object { $r.Add("- file: $(Rel $_) ($([math]::Round($_.Length/1KB)) KB)") }
$py | Select-String -Pattern 'CREATE TABLE|__tablename__|class \w+\(.*(Base|SQLModel)' | ForEach-Object { $r.Add("- $(Rel $_.Path):$($_.LineNumber) $($_.Line.Trim())") }

$r.Add(""); $r.Add("## 8. Tests")
$tests = $py | Where-Object { $_.Name -like 'test_*.py' -or $_.Name -like '*_test.py' }
$r.Add("- test files: $($tests.Count)")
$tests | ForEach-Object { $r.Add("- $(Rel $_)") }

$r.Add(""); $r.Add("## 9. SHAYARI / POETRY references (remove list)")
$files | Where-Object { $_.Extension -in '.py','.js','.jsx','.ts','.tsx','.json','.md','.html','.css','.yaml','.yml' } |
  Select-String -Pattern 'shayari|shayri|poetry|ghazal' -ErrorAction SilentlyContinue |
  Group-Object Path | ForEach-Object { $r.Add("- $(Rel ([System.IO.FileInfo]$_.Name)): $($_.Count) matches") }

$r.Add(""); $r.Add("## 10. Key config / deps")
foreach ($n in 'requirements.txt','.env.example','README.md') {
  $f = $files | Where-Object { $_.Name -eq $n } | Select-Object -First 1
  if ($f) { $r.Add("- $n found ($(Rel $f))") } else { $r.Add("- $n MISSING") }
}
$req = $files | Where-Object { $_.Name -eq 'requirements.txt' } | Select-Object -First 1
if ($req) { $r.Add(""); $r.Add('```'); Get-Content $req.FullName | ForEach-Object { $r.Add($_) }; $r.Add('```') }

$r | Set-Content -Path $out -Encoding UTF8
Write-Host "AUDIT_REPORT.md ban gayi: $out" -ForegroundColor Green

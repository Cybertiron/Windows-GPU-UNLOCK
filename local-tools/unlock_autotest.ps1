# Automatinis testas po Windows paleidimo (Task Scheduler, AtLogOn). Kiekvieną kartą parodo
# Windows pranešimą, ar GPU unlock suveikė:
#   - unlock'o šįkart nebuvo  -> trumpas pranešimas su selektorių būsena, ir viskas;
#   - unlock boot'as baigėsi klaida (REPORT.TXT ne FINAL status=0) -> pranešimas apie klaidą;
#   - unlock švarus -> pilnas testas (PnP, nvidia-smi, SS0/SS1, tensor bench) ir pranešimas
#     su rezultatu. Rezultatas: C:\AI\gpu-unlock\autotest-<laikas>.txt.
# Unlock boot'u laikomas paleidimas, kai naujausias U:\ arba G:\RTX3090-UNLOCK\AUTO*\REPORT.TXT
# parašytas <= 30 min prieš Windows startą ir tarp jų nebuvo kito Windows starto.
# Garsų ir klaviatūros lempučių nėra.
# -Force: pilnas matavimas bet kada (palyginimui), be unlock'o patikros.
# -NotifyTest: tik parodyti bandomąjį pranešimą.
param([switch]$Force, [switch]$NotifyTest)

$dir = 'C:\AI\gpu-unlock'

# Pranešimas per sistemos dėklą (balloon) + tylus WinRT toast pranešimų centrui (žr. Notify).
# Balloon ribos: antraštė 63, tekstas 255 simboliai. Procesas laukia, kol pranešimas parodomas.
function Notify([string]$title, [string]$body) {
    try {
        # Balloon dingsta, jei pranešimų UI (ShellExperienceHost) dar neįsikūręs: 2026-11-24 jis
        # pasileido tą pačią sekundę kaip Notify. Laukiam, kol jis veiks bent 30 s (iki ~5 min).
        for ($i = 0; $i -lt 100; $i++) {
            $h = Get-Process ShellExperienceHost -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($h -and ((Get-Date) - $h.StartTime).TotalSeconds -ge 30) { break }
            Start-Sleep 3
        }
        # Balionas iš pranešimų centro dingsta. Todėl dar siunčiam WinRT toast'ą su SuppressPopup:
        # jis neiššoka (kad nebūtų dublio), bet lieka pranešimų centre, kol jį pašalinsi.
        try {
            $null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
            $null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
            $esc = { param($s) [Security.SecurityElement]::Escape($s) }
            $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
            $xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$(& $esc $title)</text><text>$(& $esc $body)</text></binding></visual></toast>")
            $toast = New-Object Windows.UI.Notifications.ToastNotification $xml
            $toast.SuppressPopup = $true
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe').Show($toast)
        } catch {}
        Add-Type -AssemblyName System.Windows.Forms, System.Drawing
        $bad = $title -match 'NESUVEIK'
        $n = New-Object System.Windows.Forms.NotifyIcon
        $n.Icon = if ($bad) { [System.Drawing.SystemIcons]::Warning } else { [System.Drawing.SystemIcons]::Information }
        $n.Text = 'GPU unlock'
        $n.Visible = $true
        if ($title.Length -gt 63) { $title = $title.Substring(0, 63) }
        if ($body.Length -gt 255) { $body = $body.Substring(0, 252) + '...' }
        $kind = if ($bad) { [System.Windows.Forms.ToolTipIcon]::Warning } else { [System.Windows.Forms.ToolTipIcon]::Info }
        $n.ShowBalloonTip(15000, $title, $body, $kind)
        Start-Sleep 16
        $n.Dispose()
    } catch {}
}
if ($NotifyTest) { Notify 'GPU unlock (bandymas)' 'Taip atrodys pranešimas, kai pasileis Windows.'; exit }

# Išorinė komanda su laiko riba: jei korta nebeatsako, testas nepakimba.
function RunT([string]$exe, [string]$argline, [int]$sec) {
    $o = [IO.Path]::GetTempFileName(); $e = [IO.Path]::GetTempFileName()
    $p = Start-Process -FilePath $exe -ArgumentList $argline -NoNewWindow -PassThru `
        -RedirectStandardOutput $o -RedirectStandardError $e
    $null = $p.Handle   # be šito ExitCode lieka tuščias (PowerShell Start-Process ypatybė)
    if (-not $p.WaitForExit($sec * 1000)) {
        try { $p.Kill() } catch {}
        return @{ ok = $false; text = "TIMEOUT po $sec s: $exe $argline" }
    }
    $t = ((Get-Content $o -Raw) + (Get-Content $e -Raw)).Trim()
    Remove-Item $o, $e -ErrorAction SilentlyContinue
    return @{ ok = ($p.ExitCode -eq 0); text = $t }
}
# Dvi kortos (nuo 2026-12-25 abi CPU lizduose, x8/x8): FE (PCI bus 0x0B, ekranas) ir Zotac (0x0C). Wrapper'is viename
# įkrovime atrakina abi: pirma FE, tada Zotac. Kiekviena korta matuojama atskirai:
# selektoriai pagal jos magistralę, tensor bench per CUDA_VISIBLE_DEVICES=<jos UUID>.
$cards = @(@{ name = 'FE'; bus = '0b'; bdf = '0:11:0.0' }, @{ name = 'Zotac'; bus = '0c'; bdf = '0:12:0.0' })
function GpuUuid([string]$bus) {
    try {
        $row = (& "$env:SystemRoot\System32\nvidia-smi.exe" --query-gpu=pci.bus_id,uuid --format=csv,noheader) |
            Where-Object { $_ -match "^0+:$($bus):00\.0,\s*(GPU-[0-9a-f-]+)" } | Select-Object -First 1
        if ($row -match '(GPU-[0-9a-f-]+)') { return $Matches[1] }
    } catch {}
    return $null
}
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
# SS0/SS1 (reikia admin). Grąžina 'atrakinti' / 'užrakinti' / 'nežinoma' ir pilną tekstą.
function ReadSel([string]$bus = '0b') {
    if (-not $admin) { return @{ state = 'nežinoma'; text = '(ne admin - praleista)' } }
    $r = RunT 'C:\Python311\python.exe' "-X utf8 `"$(Join-Path $dir 'read_selectors.py')`" $bus" 60
    $state = if ($r.text -match 'ATRAKINTI \(0x88888888') { 'atrakinti' }
             elseif ($r.text -match 'SS0 .*= 0x(?!ffffffff)') { 'užrakinti' } else { 'nežinoma' }
    return @{ state = $state; text = $r.text }
}

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$stamp = $boot.ToString('yyyyMMdd-HHmmss')
$out = Join-Path $dir "autotest-$stamp.txt"
if ((Test-Path $out) -and -not $Force) { exit }

# Unlock žurnalai: vidinis skaidinys U: (300 MB) arba USB raktas G:. Laikom tik paskutinius
# 50 kiekvienos rūšies, kad U: niekada neprisipildytų (~0.8 MB vienam paleidimui).
# Pagal laiką, ne vardą: EFI ima pirmą laisvą numerį, tad po valymo naujausia ataskaita gali būti AUTO000000.
function Prune($root) {
    foreach ($pat in 'HLS*.TXT', 'STOP*.TXT') {
        Get-ChildItem $root -Filter $pat -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime |
            Select-Object -SkipLast 50 | Remove-Item -Force -ErrorAction SilentlyContinue
    }
    Get-ChildItem $root -Filter 'AUTO*' -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTime |
        Select-Object -SkipLast 50 | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}
$roots = @('U:\RTX3090-UNLOCK', 'G:\RTX3090-UNLOCK')
if (Test-Path $roots[0]) { Prune $roots[0] }

$report = $null
if (-not $Force) {
    # raktas po paleidimo atsiranda lėtai; U: yra iš karto
    for ($i = 0; $i -lt 40 -and -not ($roots | Where-Object { Test-Path $_ }); $i++) { Start-Sleep 3 }
    $report = $roots | Where-Object { Test-Path $_ } | ForEach-Object {
        Get-ChildItem $_ -Directory -Filter 'AUTO*' -ErrorAction SilentlyContinue } |
        Sort-Object LastWriteTime | Select-Object -Last 1
    $fresh = $false
    if ($report) {
        $age = ($boot - $report.LastWriteTime).TotalMinutes
        # po unlock'o jau buvo kitas Windows startas (pvz. restart) -> šis paleidimas ne unlock'o
        $earlier = Get-WinEvent -FilterHashtable @{LogName='System'; Id=12; StartTime=$report.LastWriteTime;
                                                  EndTime=$boot.AddMinutes(-1)} -ErrorAction SilentlyContinue
        $fresh = ($age -ge -2 -and $age -le 30 -and -not $earlier)
    }
    if (-not $fresh) {
        Start-Sleep 20   # tvarkyklė turi spėti užsikrauti
        $st = foreach ($c in $cards) { $r = ReadSel $c.bus; "$($c.name): $($r.state)"; Set-Content -Encoding utf8 (Join-Path $dir "selectors-$($c.name).txt") $r.text }
        $st = $st -join ", "
        $why = "Kortų būsena: $st."
        Notify 'GPU unlock: nėra ataskaitos' "Šio paleidimo unlock'o ataskaitos nerasta. $why"
        exit
    }
    # Dvi kortos: šio įkrovimo ataskaitos (FE ir Zotac) parašytos per kelias minutes viena po kitos.
    $reports = @($roots | Where-Object { Test-Path $_ } | ForEach-Object {
        Get-ChildItem $_ -Directory -Filter 'AUTO*' -ErrorAction SilentlyContinue } |
        Where-Object { $_.LastWriteTime -ge $report.LastWriteTime.AddMinutes(-10) } | Sort-Object LastWriteTime)
    $unlocked = @()
    foreach ($c in $cards) {
        $c.report = $null; $c.final = 'nebuvo ataskaitos'
        foreach ($rp in $reports) {
            $txt = [string](Get-Content (Join-Path $rp.FullName 'REPORT.TXT') -Raw -ErrorAction SilentlyContinue)
            if ($txt -notmatch "target BDF=$([regex]::Escape($c.bdf)) ") { continue }
            $c.report = $rp.FullName
            $c.final = [regex]::Match($txt, 'FINAL [^\r\n]*').Value
            $c.ok = ($txt -match 'FINAL status=0 ' -and $txt -match 'transaction result=0')
        }
        if ($c.ok) { $unlocked += $c.name }
    }
    if (-not $unlocked.Count) {
        $m = ($cards | ForEach-Object { "$($_.name): $($_.final)" }) -join '; '
        Notify 'GPU unlock NESUVEIKĖ' "Unlock'as baigėsi klaida ($m). Kortos veikia įprastu greičiu."
        exit
    }
}
if ($Force) { $out = Join-Path $dir ("autotest-forced-" + (Get-Date).ToString('yyyyMMdd-HHmmss') + ".txt") }

$log = New-Object System.Collections.Generic.List[string]
function Say($s) { $log.Add([string]$s); $log | Set-Content -Encoding utf8 $out }
$errs = New-Object System.Collections.Generic.List[string]
function Fail([string]$why) { if (-not $errs.Contains($why)) { $errs.Add($why) } }

Say "Laikas: $(Get-Date -Format s)   Windows startas: $($boot.ToString('s'))   Force=$Force"
if ($report) {
    foreach ($c in $cards) {
        Say "Unlock $($c.name): $($c.final)  ($($c.report))"
        if (-not $c.ok) { Fail "$($c.name) unlock'as nepavyko" }
    }
}
Start-Sleep 30   # leidžiam tvarkyklei ir automatiniams servisams nusistovėti
try {
    $g = Get-PnpDevice -PresentOnly -Class Display | Where-Object InstanceId -match 'VEN_10DE'
    foreach ($d in $g) {
        $pc = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName DEVPKEY_Device_ProblemCode).Data
        Say "PnP: $($d.FriendlyName)  Status=$($d.Status)  ProblemCode=$pc"
        if ($d.Status -ne 'OK' -or $pc -ne 0) { Fail 'Windows mato kortą su klaida' }
    }
    if (-not $g) { Say "PnP: NVIDIA kortos nėra"; Fail 'Windows nemato kortos' }
} catch { Say "PnP klaida: $_" }
Say "--- nvidia-smi"
$smi = "$env:SystemRoot\System32\nvidia-smi.exe"
foreach ($q in '--query-gpu=name,pci.bus_id,pstate,temperature.gpu,clocks.sm,memory.used,power.draw,clocks_throttle_reasons.active --format=csv',
               '--query-compute-apps=pid,process_name,used_memory --format=csv') {
    $r = RunT $smi $q 60
    Say $r.text
    if (-not $r.ok) { Fail 'nvidia-smi neatsako' }
}
foreach ($c in $cards) {
    Say "=== $($c.name) (bus 0x$($c.bus))"
    Say "--- SS0/SS1 selektoriai (tik su admin teisėmis)"
    $c.sel = ReadSel $c.bus
    ($c.sel.text -split '\r?\n' | Where-Object { $_ -match 'SS0|SS1|FEAT_PLM|VADA|TIMEOUT|admin|KLAIDA' }) | ForEach-Object { Say $_ }
    if ($c.sel.state -eq 'užrakinti') { Fail "$($c.name) selektoriai užrakinti" }
    Say "--- tensor bench (2 kartai)"
    $c.bf16 = @()
    $uuid = GpuUuid $c.bus
    if (-not $uuid) { Say "nerasta CUDA korta bus 0x$($c.bus)"; Fail "$($c.name): nvidia-smi jos nerodo"; continue }
    $env:CUDA_VISIBLE_DEVICES = $uuid
    foreach ($n in 1, 2) {
        $r = RunT 'C:\Python311\python.exe' "`"$(Join-Path $dir 'tensor_bench.py')`"" 300
        Say ($r.text -replace '\s*\r?\n\s*', ' ')
        if (-not $r.ok) { Fail "$($c.name) tensor benchmarkas nepavyko"; break }
        $m = [regex]::Match($r.text, '"BF16 \(FP32 acc\)":\s*([\d.]+)')
        if ($m.Success) { $c.bf16 += [double]$m.Groups[1].Value }
    }
}
Remove-Item Env:CUDA_VISIBLE_DEVICES -ErrorAction SilentlyContinue
Say "--- display adapteriai / monitoriai"
try {
    Get-CimInstance Win32_VideoController | ForEach-Object { Say "$($_.Name)  $($_.CurrentHorizontalResolution)x$($_.CurrentVerticalResolution)  status=$($_.Status)" }
    Get-CimInstance -Namespace root\wmi WmiMonitorBasicDisplayParams -ErrorAction SilentlyContinue | ForEach-Object { Say "monitor active=$($_.Active) $($_.InstanceName)" }
} catch { Say "display klaida: $_" }
$ok = $errs.Count -eq 0
Say "BAIGTA ok=$ok$(if (-not $ok) { '  klaidos: ' + ($errs -join '; ') })"

$parts = foreach ($c in $cards) {
    $s = if ($c.sel.state -eq 'atrakinti') { 'atrakinta' } elseif ($c.sel.state -eq 'užrakinti') { 'užrakinta' } else { 'selektoriai ?' }
    $b = if ($c.bf16.Count) { " BF16 ~$([math]::Round(($c.bf16 | Measure-Object -Maximum).Maximum))" } else { '' }
    "$($c.name) $s$b"
}
$speed = ($parts -join ', ') + " (be unlock'o ~71)."
if ($ok) { Notify 'GPU unlock suveikė' $speed }
else { Notify 'GPU unlock NESUVEIKĖ' ("Problema: " + ($errs -join '; ') + ". $speed Ataskaita: $out") }

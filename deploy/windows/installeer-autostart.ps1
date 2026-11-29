# Werdens Media LLM - automatisch aanzetten als Windows opstart.
#
# Draai dit als administrator (rechtermuisknop -> Als administrator uitvoeren):
#     powershell -ExecutionPolicy Bypass -File .\installeer-autostart.ps1
#
# Er wordt een geplande taak gemaakt die de drie lagen start zodra je inlogt.
# Zo hangt de LLM altijd in je netwerk, zonder dat je op een bat-bestand hoeft
# te dubbelklikken.
#
#   -BijOpstarten   : start al bij het aanzetten van de pc, nog voor het inloggen
#                     (draait als SYSTEM; handig als de pc in een kast staat)
#   -Verwijder      : haalt de taak weer weg
#   -Status         : laat zien of de taak er is en hoe hij ervoor staat
#
# Zonder opdracht: bij het inloggen, als de huidige gebruiker.

param(
    [switch]$BijOpstarten,
    [switch]$Verwijder,
    [switch]$Status
)

$ErrorActionPreference = 'Stop'
$TaakNaam = 'Werdens Media LLM'

function Meld($tekst) { Write-Host $tekst }

function IsBeheerder {
    $ik = [Security.Principal.WindowsIdentity]::GetCurrent()
    $rol = New-Object Security.Principal.WindowsPrincipal($ik)
    return $rol.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (IsBeheerder)) {
    Meld ''
    Meld '  ! Dit script moet als administrator draaien.'
    Meld '    Sluit dit venster, klik met de rechtermuisknop op PowerShell en kies'
    Meld '    "Als administrator uitvoeren", en draai het script daarna opnieuw.'
    Meld ''
    exit 1
}

$StartScript = Join-Path $PSScriptRoot 'start-werdens-media-llm.ps1'
if (-not (Test-Path $StartScript)) {
    Meld "  ! start-werdens-media-llm.ps1 niet gevonden naast dit script ($PSScriptRoot)"
    exit 1
}
$Wortel = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

if ($Status) {
    $taak = Get-ScheduledTask -TaskName $TaakNaam -ErrorAction SilentlyContinue
    if (-not $taak) {
        Meld ''
        Meld '  De taak staat er niet: de LLM start nu niet automatisch.'
        Meld '  Aanzetten: powershell -ExecutionPolicy Bypass -File .\installeer-autostart.ps1'
        Meld ''
        exit 0
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaakNaam
    Meld ''
    Meld "  taak      : $TaakNaam"
    Meld "  toestand  : $($taak.State)"
    Meld "  laatste   : $($info.LastRunTime) ($($info.LastTaskResult))"
    Meld "  volgende  : $($info.NextRunTime)"
    Meld ''
    exit 0
}

if ($Verwijder) {
    if (Get-ScheduledTask -TaskName $TaakNaam -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaakNaam -Confirm:$false
        Meld ''
        Meld '  De taak is weg: de LLM start niet meer automatisch.'
        Meld '  Wat nu draait blijft draaien tot je stop-werdens-media-llm.bat gebruikt.'
        Meld ''
    } else {
        Meld '  Er stond geen taak met deze naam.'
    }
    exit 0
}

# ---- De taak maken ---------------------------------------------------------
$argumenten = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$StartScript`""

if ($BijOpstarten) {
    $actie = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argumenten -WorkingDirectory $Wortel
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $hoofd = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $wat = 'bij het aanzetten van de pc (nog voor het inloggen)'
} else {
    $actie = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argumenten -WorkingDirectory $Wortel
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
    $hoofd = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" `
        -LogonType Interactive -RunLevel Highest
    $wat = "zodra $env:USERNAME inlogt"
}

$instellingen = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2) `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0)

Register-ScheduledTask -TaskName $TaakNaam -Action $actie -Trigger $trigger `
    -Principal $hoofd -Settings $instellingen `
    -Description 'Start de drie lagen van Werdens Media LLM zodat de AI in het netwerk bereikbaar is.' `
    -Force | Out-Null

Meld ''
Meld "  klaar: de LLM start voortaan automatisch $wat."
Meld "  map      : $Wortel"
Meld '  bekijken : powershell -ExecutionPolicy Bypass -File .\installeer-autostart.ps1 -Status'
Meld '  weghalen : powershell -ExecutionPolicy Bypass -File .\installeer-autostart.ps1 -Verwijder'
Meld ''
Meld '  Staat de pc in een kast zonder dat er iemand inlogt, gebruik dan:'
Meld '    .\installeer-autostart.ps1 -BijOpstarten'
Meld ''

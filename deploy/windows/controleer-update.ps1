# Werdens Media LLM - kijken of er een nieuwere versie op GitHub staat.
#
#   powershell -ExecutionPolicy Bypass -File .\controleer-update.ps1
#   powershell -ExecutionPolicy Bypass -File .\controleer-update.ps1 -Stil
#
# Met -Stil wordt er alleen iets gemeld als er echt een update is; het startscript
# gebruikt dat, zodat het opstarten rustig blijft.
#
# De repo is openbaar, dus dit werkt zonder sleutel of inloggegevens. Lukt het ophalen
# niet (geen internet, GitHub even niet bereikbaar), dan meldt het script dat en gaat
# het verder: de LLM werkt gewoon door.

param(
    [switch]$Stil
)

$ErrorActionPreference = 'Stop'
$Wortel = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$EigenBestand = Join-Path $Wortel 'engine\versie.json'
$Adres = 'https://raw.githubusercontent.com/Theberas04/werdens-media-llm/main/engine/versie.json'

function Meld($tekst) { Write-Host $tekst }

function VersieDelen($tekst) {
    if (-not $tekst) { return @(0) }
    $stukken = ([regex]::Matches([string]$tekst, '\d+') | ForEach-Object { [int]$_.Value })
    if ($stukken.Count -eq 0) { return @(0) }
    return $stukken
}

function IsNieuwer($kandidaat, $eigen) {
    $a = VersieDelen $kandidaat
    $b = VersieDelen $eigen
    $lengte = [Math]::Max($a.Count, $b.Count)
    for ($i = 0; $i -lt $lengte; $i++) {
        $links = if ($i -lt $a.Count) { $a[$i] } else { 0 }
        $rechts = if ($i -lt $b.Count) { $b[$i] } else { 0 }
        if ($links -gt $rechts) { return $true }
        if ($links -lt $rechts) { return $false }
    }
    return $false
}

# ---- onze eigen versie -----------------------------------------------------
$eigen = ''
if (Test-Path $EigenBestand) {
    try {
        $eigen = (Get-Content $EigenBestand -Raw | ConvertFrom-Json).versie
    } catch {
        $eigen = ''
    }
}
if (-not $eigen) { $eigen = '0.1.0' }

# ---- wat staat er op GitHub ------------------------------------------------
$nieuw = ''
$wat = ''
$fout = ''
try {
    $antwoord = Invoke-RestMethod -Uri $Adres -TimeoutSec 8 -Headers @{ 'User-Agent' = 'WerdensMediaLLM-updatecontrole' }
    $nieuw = [string]$antwoord.versie
    $wat = [string]$antwoord.wat
} catch {
    $fout = $_.Exception.Message
}

if (-not $nieuw) {
    if (-not $Stil) {
        Meld ''
        Meld '  Updatecontrole: geen antwoord van GitHub.'
        if ($fout) { Meld "    ($fout)" }
        Meld "    Je eigen versie is $eigen."
        Meld ''
    }
    exit 0
}

if (IsNieuwer $nieuw $eigen) {
    Meld ''
    Meld '  ============================================================'
    Meld "   Er is een nieuwe versie van de Werdens Media LLM: $nieuw"
    Meld "   Jij hebt $eigen."
    if ($wat) { Meld "   Wat er nieuw is: $wat" }
    Meld '   Bijwerken: in de map van de LLM'
    Meld '     git pull'
    Meld '   of, als je de inrichtkit van Proxmox gebruikt:'
    Meld '     CTID=<nummer> bash -c "$(curl -fsSL https://raw.githubusercontent.com/Theberas04/werdens-media-llm/main/deploy/proxmox/update-from-github.sh)"'
    Meld '  ============================================================'
    Meld ''
    exit 0
}

if (-not $Stil) {
    Meld ''
    Meld "  Updatecontrole: je hebt de nieuwste versie ($eigen)."
    Meld ''
}
exit 0

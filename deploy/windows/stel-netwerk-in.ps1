# Werdens Media LLM - een eigen, vast adres in je netwerk (Windows).
#
# Draai dit als administrator (rechtermuisknop -> Als administrator uitvoeren):
#     powershell -ExecutionPolicy Bypass -File .\stel-netwerk-in.ps1
#
# Zonder verdere opdracht: laat zien welk adres deze pc nu heeft, en zet de
# firewall open voor de drie poorten van de LLM, zodat je telefoon, laptop of
# tablet erbij kan. Er verandert niets aan je netwerk zelf.
#
# Een vast adres geven kan ook:
#     .\stel-netwerk-in.ps1 -VastIp 192.168.1.50 -Gateway 192.168.1.1 -Dns 192.168.1.1
# Terug naar automatisch (DHCP):
#     .\stel-netwerk-in.ps1 -Dhcp
#
# LET OP: een vast adres dat niet bij je netwerk past, sluit deze pc van het
# netwerk af. Vraag je router om een DHCP-reservering als je dat spannend vindt;
# dat doet hetzelfde en gaat nooit mis. Dit script vraagt daarom eerst om
# bevestiging voordat het iets verandert.

param(
    [string]$InterfaceAlias = '',
    [string]$VastIp = '',
    [string]$Gateway = '',
    [string]$Dns = '',
    [int]$PrefixLength = 24,
    [switch]$Dhcp,
    [switch]$Ja,
    [switch]$GeenFirewall
)

$ErrorActionPreference = 'Stop'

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

$Poorten = @(
    @{ poort = 11434; wat = 'engine (chatten met de AI)' },
    @{ poort = 8090;  wat = 'werkruimte (documenten)' },
    @{ poort = 8091;  wat = 'media (spraak)' }
)

# ---- Welke netwerkkaart? ---------------------------------------------------
if (-not $InterfaceAlias) {
    $standaard = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1
    if ($standaard) {
        $InterfaceAlias = $standaard.InterfaceAlias
    } else {
        $InterfaceAlias = (Get-NetAdapter -Physical -ErrorAction SilentlyContinue |
            Where-Object Status -eq 'Up' | Select-Object -First 1).Name
    }
}
if (-not $InterfaceAlias) {
    Meld '  ! Geen netwerkkaart gevonden. Geef hem zelf mee: -InterfaceAlias "Ethernet"'
    exit 1
}

$adres = Get-NetIPAddress -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1

Meld ''
Meld 'Werdens Media LLM - netwerk'
Meld "  netwerkkaart : $InterfaceAlias"
if ($adres) {
    Meld ("  adres nu     : {0}/{1}" -f $adres.IPAddress, $adres.PrefixLength)
} else {
    Meld '  adres nu     : (nog geen adres op deze kaart)'
}
$huidigeGateway = (Get-NetRoute -InterfaceAlias $InterfaceAlias -DestinationPrefix '0.0.0.0/0' `
        -ErrorAction SilentlyContinue | Select-Object -First 1).NextHop
if ($huidigeGateway) { Meld "  gateway      : $huidigeGateway" }
$dhcp = (Get-NetIPInterface -InterfaceAlias $InterfaceAlias -AddressFamily IPv4).Dhcp
Meld "  adres krijgen: $(if ($dhcp -eq 'Enabled') { 'automatisch (DHCP)' } else { 'vast ingesteld' })"
Meld ''

# ---- Terug naar automatisch ------------------------------------------------
if ($Dhcp) {
    Meld '  terug naar automatisch (DHCP)...'
    foreach ($bestaand in (Get-NetIPAddress -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 `
                -ErrorAction SilentlyContinue | Where-Object { $_.PrefixOrigin -ne 'WellKnown' })) {
        Remove-NetIPAddress -InterfaceAlias $InterfaceAlias -IPAddress $bestaand.IPAddress `
            -Confirm:$false -ErrorAction SilentlyContinue
    }
    Remove-NetRoute -InterfaceAlias $InterfaceAlias -DestinationPrefix '0.0.0.0/0' `
        -Confirm:$false -ErrorAction SilentlyContinue
    Set-NetIPInterface -InterfaceAlias $InterfaceAlias -Dhcp Enabled
    Set-DnsClientServerAddress -InterfaceAlias $InterfaceAlias -ResetServerAddresses
    ipconfig /renew | Out-Null
    Meld '  klaar: deze pc vraagt zijn adres weer aan de router.'
    Meld ''
    exit 0
}

# ---- Een vast adres zetten -------------------------------------------------
if ($VastIp) {
    if ($VastIp -notmatch '^\d{1,3}(\.\d{1,3}){3}$') {
        Meld "  ! '$VastIp' is geen geldig adres (voorbeeld: 192.168.1.50)"
        exit 1
    }
    if (-not $Gateway) { $Gateway = $huidigeGateway }
    if (-not $Gateway) {
        Meld '  ! Geen gateway gevonden. Geef hem mee: -Gateway 192.168.1.1'
        exit 1
    }
    if (-not $Dns) { $Dns = $Gateway }

    Meld '  Dit gaat er gebeuren:'
    Meld "    kaart   : $InterfaceAlias"
    Meld "    adres   : $VastIp/$PrefixLength"
    Meld "    gateway : $Gateway"
    Meld "    dns     : $Dns"
    Meld ''
    Meld '  Zorg dat dit adres vrij is in je netwerk (buiten de DHCP-reeks van je'
    Meld '  router, of gereserveerd in de router). Klopt er iets niet, dan is deze'
    Meld '  pc tot je het herstelt niet meer bereikbaar via het netwerk.'
    if (-not $Ja) {
        $antwoord = Read-Host '  Doorgaan? (ja/nee)'
        if ($antwoord -notmatch '^(ja|j|yes|y)$') {
            Meld '  afgebroken - er is niets veranderd.'
            exit 0
        }
    }
    foreach ($bestaand in (Get-NetIPAddress -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 `
                -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -ne $VastIp })) {
        Remove-NetIPAddress -InterfaceAlias $InterfaceAlias -IPAddress $bestaand.IPAddress `
            -Confirm:$false -ErrorAction SilentlyContinue
    }
    if (-not (Get-NetIPAddress -InterfaceAlias $InterfaceAlias -IPAddress $VastIp -ErrorAction SilentlyContinue)) {
        New-NetIPAddress -InterfaceAlias $InterfaceAlias -IPAddress $VastIp `
            -PrefixLength $PrefixLength -DefaultGateway $Gateway | Out-Null
    }
    Set-DnsClientServerAddress -InterfaceAlias $InterfaceAlias -ServerAddresses $Dns
    Meld "  klaar: deze pc heeft nu $VastIp"
    Meld ''
}

# ---- Firewall open voor de drie poorten ------------------------------------
if (-not $GeenFirewall) {
    Meld '  firewall openzetten voor je eigen netwerk...'
    foreach ($rij in $Poorten) {
        $naam = "Werdens Media LLM - $($rij.poort) ($($rij.wat))"
        Get-NetFirewallRule -DisplayName $naam -ErrorAction SilentlyContinue |
            Remove-NetFirewallRule -ErrorAction SilentlyContinue
        New-NetFirewallRule -DisplayName $naam -Direction Inbound -Action Allow `
            -Protocol TCP -LocalPort $rij.poort -Profile Private `
            -Description 'Werdens Media LLM: bereikbaar voor apparaten in het eigen netwerk' | Out-Null
        Meld "    open: $($rij.poort) - $($rij.wat)"
    }
    Meld ''
}

# ---- Waar je het vanaf andere apparaten vindt ------------------------------
$adres = Get-NetIPAddress -InterfaceAlias $InterfaceAlias -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1
$ip = if ($adres) { $adres.IPAddress } else { '<adres-van-deze-pc>' }

Meld '  Vanaf je telefoon, laptop of tablet:'
Meld "    chatten    : http://${ip}:11434/chat"
Meld "    werkruimte : http://${ip}:8090"
Meld "    media      : http://${ip}:8091"
Meld "    sleutels   : http://${ip}:11434/sleutels"
Meld ''
Meld '  Zet de LLM automatisch aan bij het opstarten met:'
Meld '    powershell -ExecutionPolicy Bypass -File .\installeer-autostart.ps1'
Meld ''

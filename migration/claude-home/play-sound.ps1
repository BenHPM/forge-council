param(
    [Parameter(Mandatory=$true)]
    [string]$SoundFile
)
Add-Type -AssemblyName PresentationCore
$player = New-Object Windows.Media.MediaPlayer
$player.Open([uri]$SoundFile)
Start-Sleep -Milliseconds 500
$player.Play()
Start-Sleep -Seconds 5
$player.Close()

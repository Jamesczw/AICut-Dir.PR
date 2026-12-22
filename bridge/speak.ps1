$Job=$env:DIRECTOR_JOB
$ErrorActionPreference='Stop'
$lines=Get-Content -LiteralPath $Job -Raw -Encoding UTF8 | ConvertFrom-Json

foreach($line in $lines){
 $voice=New-Object -ComObject SAPI.SpVoice
 $token=New-Object -ComObject SAPI.SpObjectToken
 $token.SetId("HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens\MSTTS_V110_zhCN_$($line.speaker)M")
 $voice.Voice=$token
 $voice.Rate=[int]$line.rate
 $stream=New-Object -ComObject SAPI.SpFileStream
 $stream.Open($line.path,3,$false)
 try {
  $voice.AudioOutputStream=$stream
  $plain=[Security.SecurityElement]::Escape($line.text)
  $null=$voice.Speak("<pitch absmiddle='$($line.pitch)'>$plain</pitch>",8)
 } finally {$stream.Close()}
}


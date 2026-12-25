# Jellyfin på ROG 6

## Uppspelningsstart på RAZR

WD-länkarna använder telefonens loopback-adress. Vid direktuppspelning
försöker RAZR därför ansluta till sig själv. Lägg innehållet i
`razr.caddy.example` före reverse_proxy i Jellyfins handle-block i
den privata Caddyfilen. Ersätt DEVICE_ID_REGEX med klientens lokalt
kontrollerade, regex-escapade enhets-ID. Håll ID och aktiv konfiguration
utanför Git. Validera med Caddy och kontrollera efter klientbyte.
Regeln gäller alla matchande PlaybackInfo-anrop från RAZR.

På ROG 6 är listan AllowOnDemandMetadataBasedKeyframeExtractionForExtensions
tom i Jellyfins kodningsinställningar. MKV-analysen försökte öppna
HTTP-länken som en fil.

Vid HLS-remux från WD med H.264 och ljudspår 0:1 begränsar hw/ffmpeg
föranalysen till 3M/5M. För 8-bitars yuv420p kan den hoppa över en separat
ffprobe när Jellyfins färska remuxlogg matchar hela kommandot och källan.
Vid osäkerhet används den vanliga kontrollen för High 10.
Kör `python3 hw/test_routes.py` från hosts/rog6.

## WD i Mediers status

Den privata statuskoden ingår i konfigurationskopian. På äldre kopior
kan wd-monitor.patch appliceras med git apply från rog-services efter
kontroll med git apply --check. Hoppa över om wd_timeout redan finns i
arr/rogstatus.py. Starta bara om statusservern vid ändringar.

Status läser slutet av wdmedia.log var 30:e sekund och sparar antal
SMB-timeouter per sekund i metrics.sqlite i sju dagar utan filnamn.
Omförsök räknas var för sig. Jämför tidpunkten med Jellyfins logg och
de separata anslutningsproven. Äldre fel kan saknas efter omstart.

För RAZR:s H.264-spellistor används fyra sekunders segmentmål. Ersätt
DEVICE_ID i query-villkoret med det faktiska enhets-ID:t utan regex-escaping.
Jellyfin skickar längden vidare till FFmpeg. Faktisk längd beror på
nyckelbilderna. Kontrollera även att det går att söka i videon.

## Strömhantering vid uppspelning

Se [JellyWake](wake/README.md) för start, kontroll och återställning av det partiella väckningslåset.

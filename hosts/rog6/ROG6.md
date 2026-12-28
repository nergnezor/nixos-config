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

## Mediers status

Medier uppskattar återstående batteritid från nivåfallet under högst
ett dygn sedan senaste upptäckta laddning. Minst fyra timmar och tre
procentenheters fall krävs. Tidsvalet för diagrammen påverkar inte prognosen.

Sedan 2026-12-27 visar Mediers status fyra tidsintervall och fyra diagram
för CPU/GPU, RAM, nätverk samt batterinivå och nettoeffekt. WD-diagnostik och kopior finns kvar i
status-API:t. Vid återställning av den äldre webbsidan med WD-panelen
kan status-compact.patch appliceras efter wd-monitor.patch.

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

## Sonarr och Kodi

Sedan 2026-12-28 föreslår Sonarr `{Series TitleYear} {tvdb-{TvdbId}}`
för nya seriemappar. Kodi-metadata är aktiverat enbart för `tvshow.nfo`.
Befintliga mappar behåller sina namn. Jujutsu Kaisen ligger i
`media/tv/Jujutsu Kaisen (2020)` på WD.

### Dubbla Sonarr-importer

Sedan 2026-12-28 kör `inside` även `arr/sonarr_guard.py`. Vid återställning
kopieras sonarr_guard.py till ~/rog-services/arr och följande läggs före
sista `wait` i ~/rog-services/inside om det saknas.

```sh
if ! running arr/sonarr-guard sonarr_guard.py
then
 LD_LIBRARY_PATH="$(cat libs)" python3 arr/sonarr_guard.py </dev/null >>arr/sonarr-guard.log 2>&1 &
fi
```

Varannan minut kontrolleras Sonarrs kö. Efter tio minuter med samma
slutförda men blockerade eller väntande jobb kontrolleras importhistorik,
aktuella avsnitt och hårdlänkar på WD via wd-live.so. Endast verifierade
dubbletter ignoreras i Sonarr. Transmission lämnas orörd. Logg och pid
finns i arr/sonarr-guard.log och arr/sonarr-guard.pid.

### TorrentLeech i Sonarr och Radarr

Sonarrs TorrentLeech-indexer använder sedan 2026-12-28 kategorierna
5030, 5040 och 5070 för vanliga serier så att anime också visas.
Radarr använder 2000, 2010, 2030, 2040, 2045, 2050, 2080 och 5070.
TorrentLeech placerar även animefilmer i 5070. Vid återställning kontrolleras
Categories i respektive apps TorrentLeech-indexer. Prowlarr saknar aktiv
appsynkronisering för dessa tjänster.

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

Vänsterspalten är en tidslinje med senaste händelsen per tjänst, nyast först.
Den visar senaste uppspelning, nyaste Immich-objekt, senaste
historikhändelse i Radarr och Sonarr, senaste tillägg eller slutförd
hämtning bland aktuella Transmission-jobb och senast verifierad WD-kopia.
Den ägarskyddade /recent hämtar på begäran och sparar resultat i minnet
i 60 sekunder. Tjänstekorten fyller vänsterspalten. Jellyfin, Radarr och
Sonarr visar bild när den finns och titel vid tryck. Immich visar bara
medietyp och tid. För en äldre installation med
wd-monitor.patch används status-recent.patch för servern och
status-compact.patch för webbsidan.

Medier visar batterinivån i procent och tider från 48 timmar i dagar och
timmar. Effektkurvan använder positiv batterinettoeffekt och annars en
uppskattning baserad på CPU och trafik. deviceWatts i status.html använder fasta medianer från
batteridrift 2026-12-27 grupperade efter CPU-belastning och nätverkstrafik.
Minst 12 positiva mätvärden krävs per grupp. Laddning och förluster ingår inte.

Vid kabeldrift och innan det finns tillräckligt med ny urladdningshistorik
beräknar Medier batteritiden utifrån aktuell nivå och en fast referens
från 25–27 december 2026 (79 till 24 procent på 173 200 sekunder).
Under batteridrift använder Medier sedan nivåfallet under högst
ett dygn sedan senaste upptäckta laddning. Minst fyra timmar och tre
procentenheters fall krävs. Tidsvalet för diagrammen påverkar inte prognosen.

Sedan 2026-12-27 visar Mediers status fyra tidsintervall och fyra diagram
för CPU/GPU, RAM, nätverk och telefonens effekt. WD-diagnostik och kopior finns kvar i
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
för nya seriemappar. Sonarr skriver `tvshow.nfo` med JSON-avsnittsguide.
För Jujutsu Kaisen S03E01–12 finns även separata NFO-filer från Sonarrs
avsnittsdata. Automatisk NFO-export per avsnitt är avstängd.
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

### Jellyfins analyscache

Sedan 2026-12-29 är `rog-services/hw/ffprobe` ett Python-skript.
`hw/ffprobe.real` är den ursprungliga länken till Jellyfins ffprobe.
För MKV-serier på WD återanvänds JSON-analysen i högst 24 timmar om
argument, filstorlek och HTTP-ändringstid stämmer. `probe-cache` är privat.
Tolv externa engelska SRT-filer för Made in Abyss S01 med fullständiga
inbyggda engelska spår sparades i `rog-services/subtitle-backup-20261229`
med samma relativa sökvägar som i `data/metadata/library`.

### Lokal statussida för ROG Hem

2026-12-29 utökades arr/home_status.py på 127.0.0.1:18464. Samma
HMAC-kontroll gäller för alla anrop. Kod 0–3 ger tidigare rapporter och
4–10 ger status.html, senaste händelser, aktivitet och fyra tidsintervall.
Källorna under hosts/rog6/home innehåller även en förberedd StatusView
för se.nerg.roghem. Android-vyn är ännu inte installerad på ROG 6.

### Fotokopia till SG4T

Sedan 2026-12-29 startar inside även ~/sg4t-sync/daily_photos.py.
SG4T är ansluten till routern. SMB1 används bara för den disken.
Första överföringen och den dagliga kontrollen delar copy.lock.
Kontrollera progress.json, last-complete, copy.log och daily.log.
Ändrade filer sparas separat under Foton/.versions. Se sg4t-sync/README.md
för verifiering och återställning. Originalen på WD är fortsatt primära.

Mediers status visar Foton → SG4T ovanför diagrammen. Fältet photoSync
i /data hämtas ur lokala synkfiler utan att kontakta diskarna. Vid första
kopieringen visas verifierade filer och återstående byte. Sidan uppdateras
var 30:e sekund. Vid återställning används status-recent.patch och
status-compact.patch.

### WD och nattjobb från 2026-12-29

Dygnsgränsen är 02.00 UTC. rog-boot.sh och rog-services/daily kör förfallna
kopior vid nästa Android-jobb. sg4t-sync/daily_photos.py använder samma
gräns, copy.lock och 30 minuters väntan efter fel. Aktuell WD-observation
finns i sg4t-sync/wd-status.json. Första genomgången kan ta flera timmar.
Jobb som missat sin tid får köra ikapp efter start.

rog-services/wdmedia.py kontrollerar lokala import-ID i Sonarr och Radarr
ungefär var 30:e sekund. History.EventType 3 utlöser en uppdatering av
respektive bibliotek. En gång per dygn uppdateras båda samt Immichs
två WD-index. Den gamla sextimmarsloopen i rog-immich/inside är borttagen.
wd-night.json sparar lyckade körningar, återförsök och senaste händelsen
i Transmission vid biblioteksuppdatering. Status läser lokala observationer
i stället för att ansluta till WD. Passiv betyder att inget nytt tillgänglighetsprov
görs. Det går inte att avgöra om diskarna roterar. Transmission, apparna
och andra klienter kan fortfarande använda WD när som helst.

Starta om WD… öppnar en dialog med en länk till WD:s lokala adminpanel
på 192.168.1.16. Själva omstarten görs i panelen. Kontrollera uppspelningar,
importer, säkerhetskopior och fotosynk först. Ingen admininloggning sparas.
Vid återställning från tidigare version används wd-night.patch från hemkatalogen
med patch -p1, uppdaterad sg4t-sync/daily_photos.py och de uppdaterade
status-recent.patch och status-compact.patch på samma bas som tidigare.

### NFS för WD-läsningar

Sedan 2026-12-29 läser Jellyfins film- och serielänkar, Immichs två
WD-bibliotek och fotosynkens källa från 192.168.1.16:/mnt/HD/HD_a2/media
via libnfs 5. ROG:s Ethernet-adress var 192.168.1.11 vid bytet.
WD-exporten annonserade * vid installationen. Begränsa helst läsning
till ROG:s reserverade adress i WD-panelen. Ingen systemmontering krävs.
Kopior till WD, importflöden med skrivningar och SG4T använder fortsatt SMB.

Vid återställning från tidigare version appliceras wd-nfs.patch i hemkatalogen
med patch -p1 efter wd-night.patch. Kopiera wdnfs.py och test_wdnfs.py till
~/rog-services och uppdatera sg4t-sync-skripten. Skapa en beständig Nix-länk
med libnfs 5.0.2 (libnfs.so.14) på aarch64. Kör från ~/rog-services med
samma nixpkgs som vid installationen.

    nix-build '<nixpkgs>' -A libnfs -o libnfs
    test -r libnfs/lib/libnfs.so.14
    WD_TEST_READ=1 python3 -m unittest test_wdnfs

wdmedia.py startar två lokala HTTP-läsare på 19851 och 19852.
rog-immich/inside startar 19843 och 19844 med separata inloggningar.
Alla fyra använder wdnfs.py med stöd för HEAD och enskilda byteintervall.
Ingen skrivfunktion finns i läsaren. Vid NFS-fel kontrolleras WD-exporten
och loggarna wdmedia.log, wd/rclone.log och wd/rclone-jaz.log.
Status visar WD · NFS. API-nyckeln WD · SMB är kvar för äldre klienter.

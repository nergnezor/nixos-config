# Kopiering av Foton från WD till SG4T

Använd en privat arbetskatalog på ROG 6 och kör därifrån. SG4T sitter i
routern. Den använder SMB1 med gäståtkomst. Begränsa åtkomsten till det
betrodda nätet. Första körningen är en extra filkopia. Den dagliga tjänsten sparar även ändrade versioner.
Synken är enkelriktad och registrerar inga nya bibliotek i Immich.

Installera WD-läsaren enligt NFS-avsnittet i ../ROG6.md.
Vid nyinstallation kopieras Python-filerna till ~/sg4t-sync. Skriv
USB-delningens namn på en rad i share.local. Håll alla lokala filer
utanför Git. Kontrollera målskivans identitet och markören .foton-disk-id
innan inventory.py körs första gången. Bevara disk.sha vid återstart.
Kör aldrig två importer samtidigt.

```sh
cd ~/sg4t-sync
umask 077
nix-build -E 'with import <nixpkgs> {}; python3.withPackages (p: [p.pysmb])' -o py
PYTHONPATH=../rog-services ./py/bin/python3 -c 'import json,wdnfs; print(json.dumps(wdnfs.listing("Foton")))' > wd.tmp && mv wd.tmp wd.json
py/bin/python3 inventory.py
```

Kontrollera inventeringen och utred storlekskonflikter. test.py gör ett
frivilligt skrivprov med en egen slumpfil och tar bort sin provfil.
Starta med `py/bin/python3 launch.py`. Följ copy.log och verified.jsonl.
Pausa med `touch pause` och vänta på paused i loggen. Ta bort pause
och starta igen för att fortsätta. Låset i copy.lock hindrar dubbla jobb.

Kopieringen hoppar över befintliga sökvägar, även vid storleksskillnad.
Den söker i årsmappar och Okänt år. Namnfilter för Messenger och skärmbilder
är endast ett komplement till urvalet i källan. Nya filer läses tillbaka
och jämförs med SHA-256 innan de får sitt slutnamn. Avbrutna .part-filer
kan ligga kvar. Ett återförsök kan återanvända en komplett temporär fil
efter verifiering. Kontrollera loggen efter fel, eftersom jobbet stannar
efter sex misslyckade körningar. Befintliga filer verifieras inte av jobbet.

## Daglig kontroll och nya versioner

Lägg innehållet i inside-snippet.sh före sista `wait` i ~/rog-services/inside.
Första körningen och daglig kontroll använder samma copy.lock. Kontrollera
att Python-miljön under py och den lokala konfigurationen finns på plats.
Kör med vanlig Python utan -O. Tjänsten kan startas från ~/sg4t-sync med
`./py/bin/python3 -u daily_photos.py`. Endast en instans får låset i daily.pid.

Efter första kopieringen inventeras WD på nytt. Nya sökvägar kopieras först.
För filer som tidigare återlästs används den ursprungliga wd.json tillsammans
med verified.jsonl. Ändra inte dessa två filer vid återstart. Äldre, obekräftade
filer jämförs med SHA-256. Därefter kontrolleras storlek och ändringstid på WD
och storlek på SG4T. En ändring med oförändrad storlek och tidsstämpel eller
en lika stor skada på SG4T kan därför undgå kontrollen.

Om en sökväg redan innehåller andra data behålls originalet. Den nya filen
sparas under `Foton/.versions/<sha256>/<person>/<år>/<filnamn>`.
Den senaste verifierade sökvägen och kontrollsumman finns i den privata
photos.sqlite, tabell copies, kolumner dst och digest. Vid återställning,
läs den valda versionen till en separat plats och kontrollera dess SHA-256
innan någon originalfil ersätts. Ingen automatisk gallring eller radering sker.

progress.json innehåller fas och räknare. waiting betyder att första jobbet
har låset. checking är pågående kontroll. Endast en komplett körning uppdaterar
last-complete. Efter framgång väntar tjänsten 24 timmar och efter fel 30 minuter.
Pausfilen gäller även denna tjänst. Vid flera misslyckanden, kontrollera daily.log,
nätkontakt, ledigt utrymme och diskmarkören. Den första körningen loggar i copy.log.
Testa logiken i en temporär kopia med en fiktiv share.local och test_daily.py.

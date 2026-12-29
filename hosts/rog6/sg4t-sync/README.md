# Engångskopiering av Foton från WD till SG4T

Använd en privat arbetskatalog på ROG 6 och kör därifrån. SG4T sitter i
routern. Den använder SMB1 med gäståtkomst. Begränsa åtkomsten till det
betrodda nätet. Det här är en extra filkopia utan versionshistorik.
Synken är enkelriktad och registrerar inga nya bibliotek i Immich.

Vid nyinstallation kopieras Python-filerna till ~/sg4t-sync. Skriv
USB-delningens namn på en rad i share.local. Håll alla lokala filer
utanför Git. Kontrollera målskivans identitet och markören .foton-disk-id
innan inventory.py körs första gången. Bevara disk.sha vid återstart.
Kör aldrig två importer samtidigt.

```sh
cd ~/sg4t-sync
umask 077
nix-build -E 'with import <nixpkgs> {}; python3.withPackages (p: [p.pysmb])' -o py
../rog-immich/rclone/bin/rclone lsjson ':smb,host=192.168.1.16,user=guest:media/Foton' --config /dev/null -R --files-only --no-mimetype --checkers 3 > wd.tmp && mv wd.tmp wd.json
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

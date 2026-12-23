# ROG 6

Nix-on-Droid körs på Android. `nix-on-droid.nix` motsvarar telefonens
`~/.config/nixpkgs/nix-on-droid.nix` utan mallkommentarer. `channels.txt`
motsvarar `~/.nix-channels`. Båda kanalerna följer 24.05. Nix-konfigurationen
installerar Vim. Tjänsterna har separata startskript och databaser.

## Spara inställningar

Kör `hosts/rog6/save.sh` från HP:n med Rex-anslutningen `rog6`. Skriptet
skapar en ny privat katalog i `~/.local/share/rog6-backups` eller under
`$XDG_DATA_HOME`. Där finns ett arkiv, en SHA-256-kontrollsumma och en
fillista. Skriptet kontrollerar SQLite-kopiorna på telefonen och arkivet
efter överföringen. Det raderar sina temporära filer på telefonen när
överföringen har verifierats. Vid fel finns en tidsstämplad `.err`-fil
i `~/rog-services` om telefonen hann starta skriptet.

Arkivet innehåller privata inställningar och API-nycklar. Håll det utanför
Git. Skriptet förnyar bara den lokala konfigurationskopian. Immichs
PostgreSQL-kopia skapas separat av `~/rog-services/backup` på telefonen.
`home/rog-services/verified` i arkivet anger senast verifierade databasfil.

## Återställning

1. Kontrollera SHA-256 i kopians katalog och packa upp arkivet i en ny
   privat katalog. `home/` motsvarar hemkatalogen i Nix-on-Droid.
   `channels.nix`, `profile.nix` och `nix.json` visar Nix-miljön vid kopieringen.
2. Installera Nix-on-Droid och återställ kanaler och konfiguration. Installera
   tjänsternas program separat. Kontrollera sökvägar i startskripten mot
   `nix.json`. Arkivet innehåller utvalda anpassade binärer och en lista
   över Nix Store, inte alla programpaket eller Android-appar.
3. Stoppa tjänster och automatisk start innan du återställer filer. Återställ
   Jellyfin och de tre Arr-databaserna i rena datakataloger. Blanda aldrig
   gamla SQLite-filer med nya WAL-filer. Skapa `~/rog-services/arr/locks`
   med rättighet 700 och återställ mappstrukturen för WD och Jellyfin.
4. Använd HP:ns privata `~/.local/share/rog6-backups/wd.conf` med rclone
   för att läsa den krypterade lagringen `backup:` på WD. Förvara nyckelfilen
   separat från arkiven. Återställ Immichs dump i en ny PostgreSQL 16-databas
   med pgvector och VectorChord. Kontrollera användare, album och medieposter.
   Bilder och filmer ligger separat på WD.
5. Logga in i Rex och Tailscale på nytt. Kontrollera namn, portar och HTTPS
   för `rog6-rex` och `rog6-media`. Återställ startappen och dess behörigheter.
   Kontrollera `~/rog-boot.sh`, `~/rog-services/inside`, `~/rog-services/arr/startarr`
   och `~/rog-immich/inside`. Låt bara en installation hantera Transmission.

## Kopior den 23 december 2026

På HP:n finns konfigurationsarkivet och `rog6-build.tar.gz` i
`~/.local/share/rog6-backups/rog6-20261223T133800Z/`. Byggarkivet innehåller
bland annat koden för WD-anslutningen, hårdvaruaccelerationen, startappen
och Medier. Android-apparnas signeringsnycklar finns separat under
`~/.local/share/rog6-backups/signing/` på HP:n. Databasfilen
`immich-20261223T133409Z.dump` finns i katalogen `20261223T133409Z/`.
På WD finns motsvarande databasfil i `backup:` och konfigurations- och
byggarkiven i `backup:config/rog6-20261223T133800Z/`.

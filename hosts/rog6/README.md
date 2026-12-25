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

## Hårdlänkar på WD

Radarr kan länka från `download/film` till `film` och Sonarr från
`download/tv` till `tv`. Båda namnen pekar på samma fil. Om du redigerar
filen ändras även innehållet som Transmission delar.

Arkivet från 14.04 UTC nedan skapades före ändringen. För att bygga om
biblioteket på HP:n packar du upp byggarkivet och kopierar
`home/rog-services/libs` från konfigurationsarkivet till `services/libs`
bredvid katalogen `arr`. Kör följande i byggarkivets `arr` med Zig 0.17.1
på den sökväg som `cc-arm` anger.

```sh
src="$HOME/nixos-config/hosts/rog6"
patch -o linked.c locked.c < "$src/wd-hardlinks.patch"
sh compile -s -fPIC -shared linked.c -o wd-link.so
sh compile -s "$src/linktest.c" -o linktest
```

Kopiera `wd-link.so` och `linktest` till `~/rog-services/arr` på ROG 6.
Kör där i Nix-on-Droid. Testet skapar och tar bort egna filer på WD.

```sh
for role in film tv
do
  WD_LIBRARY="$role" LD_LIBRARY_PATH="$(cat ../libs)" \
    LD_PRELOAD="$PWD/wd-link.so" ./linktest || exit 1
done
```

Efter godkänt test kan du byta ut `wd-live.so` med `mv wd-link.so wd-live.so`.
Starta om respektive tjänst när den är klar med pågående importer.

Sonarr 5.0.0.2997 och Radarr 7.1.2.11103 använder samma `Openur.Mono.Unix.dll`.
Originalet anropar `link` i libc direkt och får ENOENT för WD-sökvägar.
Den anpassade filen i säkerhetskopian anropar `link` i `wd-live.so`.
Återställ den bara till samma programversion i `arr/v5/Sonarr` respektive
`arr/packages/Radarr`.

För att återskapa filen på HP:n kör du följande med Mono och Mono.Cecil
0.11.1 i en tom arbetskatalog där du har lagt originalet.

```sh
echo 'c49c16dff009458d549a2f4ddd8950205e480c86ccc4dfa5c7367d0a185cac9f  Openur.Mono.Unix.dll' | sha256sum -c - &&
cecil=$(echo "$(dirname "$(command -v mono)")"/../lib/mono/gac/Mono.Cecil/0.11.1.0__*/Mono.Cecil.dll) &&
mcs -out:PatchHardlink.exe -r:"$cecil" "$HOME/nixos-config/hosts/rog6/PatchHardlink.cs" &&
mono PatchHardlink.exe Openur.Mono.Unix.dll patched.dll
```

Byt ut DLL-filen när tjänsten är stoppad. En uppdatering kan ersätta
filen. Kontrollera efter uppdatering att en import ger samma inode för
båda filnamnen på WD.

## Status i Medier

Fliken Status använder Tailscale Serve på port 8443 för `rog6-media`.
Startskriptet `arr/startarr` startar `arr/status-run`. Efter en återställning
ska `arr/status.owner` innehålla rätt Tailscale-inloggning. Kör följande från
`~/rog-services/arr` för att återställa länken vid behov.

```sh
./tailscale --socket="$PWD/ts-state/t.sock" serve --bg --yes --https=8443 http://127.0.0.1:17454
```

Servern sparar mätningar lokalt i sju dagar. Historiken ingår inte i arkivet.

## Kopior den 23 december 2026

På HP:n finns konfigurationsarkivet och `rog6-build.tar.gz` i
`~/.local/share/rog6-backups/rog6-20261223T140458Z/`. Byggarkivet innehåller
bland annat koden för WD-anslutningen, hårdvaruaccelerationen, startappen
och Medier. Android-apparnas signeringsnycklar finns separat under
`~/.local/share/rog6-backups/signing/` på HP:n. Databasfilen
`immich-20261223T133409Z.dump` finns i katalogen `20261223T133409Z/`.
På WD finns motsvarande databasfil i `backup:` och konfigurations- och
byggarkiven i `backup:config/rog6-20261223T140458Z/`.

Se [Jellyfin på ROG 6](ROG6.md) för RAZR, WD-länkar och övervakning.

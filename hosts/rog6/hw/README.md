# Jellyfin på ROG 6

Jellyfin anropar `~/rog-services/hw/ffmpeg` i Nix-on-Droid. För kompatibla
HLS-jobb från WD lämnar skriptet över argument och filbeskrivare till
`runner` via `codec.sock`. Android startar `ffmpeg-android` med MediaCodec.
Övriga jobb går till Jellyfins vanliga FFmpeg.

För progressiv H.264 High 10 i SDR upp till 1080p avkodar FFmpeg på
processorn och MediaCodec kodar till 8 bitar. Skriptet känner igen
Androids HLS-jobb utan angiven kodare och Direct Stream med H.264 i MPEG-TS.
Om WD inte svarar på formatkontrollen kan skriptet återanvända den senaste
High 10-kontrollen för samma adress i en timme.

Videokretsen kodar H.264. För HEVC med HDR10 eller HLG kan skriptet välja
Jellyfins BT.2390-filter för 720p och 1080p. Processorn sköter färgkonverteringen.
Android kan välja mjukvaruavkodning även när MediaCodec används.
På ROG 6 gällde det AV1, VP8 och MPEG-4 i testklippen.

## Bygg på HP

Använd Android NDK 29.0.14206865 och sätt `NDK` till katalogen
`toolchains/llvm/prebuilt/linux-x86_64/bin` under NDK-installationen.
Kör från rotkatalogen i nixos-config med ett separat arbetsutrymme.

```bash
hw="$PWD/hosts/rog6/hw"
python3 -B "$hw/test_routes.py"
lame=$(nix build --no-link --print-out-paths --impure --expr \
  '(builtins.getFlake (toString ./.)).inputs.nixpkgs.legacyPackages.x86_64-linux.lame.src')
cd "$(mktemp -d)"
"$hw/build.sh" "$lame" "$HOME/.local/share/rog-immich-test/services/hw/jff.tar.gz"
```

Byggskriptet kontrollerar källarkiven för LAME 4.0 och Jellyfin FFmpeg
8.1.3-2 med SHA-256. För ett snabbare bygge kan det andra argumentet vara
HP:ns förberedda katalog `~/.local/share/rog-immich-test/services/hw/src`.
Den ska redan vara konfigurerad för Android med `android.patch` och sakna
ändringarna för tonemapx och LAME. Skriptet kopierar den katalogen före bygget.

## Kontrollera installationen

Kör `sha256sum -c "$hw/installed.sha256"` i katalogen `rog-build.*` som
skriptet skrev ut. Kontrollfilen gäller den verifierade installationen på
ROG 6. Andra verktygsversioner kan ge andra kontrollsummor.

Vid återställning ska de fyra filerna i kontrollfilen ligga i
`~/rog-services/hw`. Kontrollera Python-sökvägen och `FF` i `ffmpeg` samt
att `hw/ffprobe.real` länkar till ffprobe från samma Jellyfin-paket.
Kopiera även Python-skriptet `hw/ffprobe` och sätt körbehörighet. Det
sparar lyckade JSON-analyser av WD-serier i en privat katalog i högst
ett dygn per träff. Vid återställning utan skriptet ska `hw/ffprobe`
i stället vara den ursprungliga länken till Jellyfins ffprobe. Startskriptet kör
`./runner` från `hw` i Android utanför Nix-on-Droid. Behåll Jellyfins
ordinarie FFmpeg för jobb som behöver mjukvarukodning.

# JellyWake på ROG 6

JellyWake körs under Nix-on-Droids Android-UID. Androids startjobb 106
anropar `rog-boot.sh`, som startar en enda instans med `flock`.
Programmet använder ett eget partiellt väckningslås med namnet
`ROG6:Jellyfin`. Det styr varken skärmen eller appens manuella lås.

En ny Jellyfin-webbsocket eller ett försök att starta uppspelning ger
30 sekunders starttid. Det kan även hända när man bara öppnar appen.
Programmet läser nya händelser från jf.log och frågar den lokala
Sessions-tjänsten efter fem sekunder och därefter var tionde sekund.
En aktiv uppspelning räcker för att förnya låset. En pausad session
kontrolleras vidare utan lås. Vid stopp kontrolleras eventuella andra
sessioner efter en sekund. Vid fel förnyas inte låset. Androids timeout
är 45 sekunder per förnyelse.

## Bygg och installera

Kör från den här katalogen på ROG 6. Använd JDK 17 i $TOOLS/jdk,
Androids API-stubbar i android.jar, org.json i json.jar och R8 i r8.jar.
Testat med Android-stubbar 4.1.1.4, org.json 20231013 och R8 8.3.37.
Behåll app_process och det befintliga Android-skalet för körningen.

```sh
export TOOLS="$HOME/rog-services/wake-build"
sh build.sh
python3 install.py
```

Installationen förutsätter befintlig Jellyfin, arr/jf.key och rog-boot.sh.
Den sparar den första tidigare versionen som rog-boot.before-jelly-wake.
Androids nästa jobb startar hjälpprogrammet. Vid uppgradering behöver
den tidigare JellyWake-processen först avslutas. Kontrollera processens
argument och att ingen spelar. Jellyfin behöver inte startas om.

Kontrollera `~/rog-services/jelly-wake.log` för ready, held och released.
Verifiera gärna låset via dumpsys power på rätt ADB-enhet. Jämför
CLOCK_BOOTTIME minus CLOCK_MONOTONIC före och efter första segmentet
för att mäta vilotid. Om Android ändrar app_process eller ActivityThread
kan hjälpprogrammet behöva anpassas.

Ta bort blocket i boot.fragment från rog-boot.sh för att avaktivera
automatisk start. Avsluta endast den verifierade JellyWake-processen.

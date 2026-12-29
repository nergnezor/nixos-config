# ROG Hem

På ROG 6 ligger home_status.py bredvid status.html och rogstatus.py i
~/rog-services/arr. Aktuell version svarar även den befintliga appen.

StatusView.java är förberedd för appens befintliga Android-projekt.
Lägg klassen i paketet se.nerg.roghem och skapa StatusView med aktiviteten
och den befintliga lokala 32-byte-nyckeln. Behåll appens livscykel,
skärmhantering och signering. Anropa onPause och onResume för vyn och
destroy efter att den tagits bort från föräldravyn. Nyckeln ska stanna
i appen och får aldrig läggas i HTML, Git eller loggar.

WebView fångar lokalt upp sju godkända GET-anrop. Kontrollera efter
installation att tidslinjen, alla tidsintervall och uppspelningskortet
visas och att skärmen fortfarande släcks automatiskt.

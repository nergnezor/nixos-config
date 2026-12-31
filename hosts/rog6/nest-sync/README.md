### Nest på ROG 6

~/nest-sync/nest.py körs via rog-boot.sh och nest-sync/launch när
nest-sync/enabled finns. launch skapas från rog-services/launch genom
att ersätta /rog-services/inside med /nest-sync/inside. inside använder
de första sex miljöraderna i rog-services/inside, byter katalog till
~/nest-sync och kör exec python3 -u nest.py. Lägg boot.fragment efter
funktionen running i rog-boot.sh. Använd samma Python- och ADB-miljö
som på ROG. Skydda katalogen med 0700. worker.lock hindrar parallell körning.

Google Home på svenska med Kameror, Kamera och Ringklocka samt lokal
parkopplad trådlös ADB krävs. Kontrollera efter omstart att Wi-Fi och
trådlös felsökning är aktiva. Jobbet söker ROG:s port med mDNS och använder
endast loopback. Om ADB saknas blir det nytt försök efter två minuter.
Skärmen ska vara släckt med ROG Hem bakom. Jobbet väcker skärmen kort
för att styra appen och återgår till hemskärmen. Det kringgår inget skärmlås.
Nytt försök efter 30 minuter vid framgång och fem minuter vid andra fel.
Kontrollera status.json, worker.log och events.sqlite. Hantera data privat.
Använd status-recent.patch och status-compact.patch för visning i Status.

Klipp sparas av Google Home på ROG. Verifierade kopior ligger i krypterad
backup:Nest/ÅÅÅÅ-MM-DD/Gardsplan eller Ringklocka med lokal starttid.
De första två testklippen ligger i backup:Nest/test-2026-12-31/.
Ingen automatisk gallring. Hämtningen avbryts under 10 GiB ledigt.
Endast identifierade händelser under den tillgängliga tiden kan hämtas.
Appändringar och förlorad åtkomst kan orsaka luckor. Kontrollera kö och
senaste lyckade körning i Status. Avisering efter en timme utan lyckad körning.

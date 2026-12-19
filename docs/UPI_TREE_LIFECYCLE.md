# UPI-trädet

Självförklarande ingång till kretsloppet. Bilden är en karta, i projektets mening ett `SYM`: den är inte en biologisk modell och inte ett fysikaliskt påstående. Den ersätter inte `docs/STATUS_MODEL.md`, `docs/SCOPE.md`, `AGENTS.md` eller `llms.txt`.

`verification_type: software_test` när ett exempel nedan räknas i programvara. Den här sidan tilldelar inte `EST` och skriver inte i kanoniska `data/`.

English, in short: read this page before the status table. The crown holds new ideas. The mirror tests them on two distinct paths. The trunk keeps a relation while its verification conditions hold. The roots are evidence and provenance. The well is unfinished exploration, which is not verified physics. A local fault is repaired in place. Three documented failures stop that repair, not the whole index.

När texterna är oense gäller fortfarande denna ordning för det som redan är bindande:

1. Schema och körande kod binder det programmet faktiskt kontrollerar.
2. `AGENTS.md` binder agentens arbete i repot.
3. `docs/SCOPE.md` vinner om en fil behandlar ett annat projekt som UPI.
4. `docs/STATUS_MODEL.md` binder betydelsen av poststatus.
5. Den här sidan förklarar hur en ny läsare går genom kretsloppet. Den ändrar inte punkterna 1–4.

<p align="center">
  <img src="ui/upi-tree-lifecycle.svg" alt="UPI-trädet med krona, spegelprövning, stam, rötter och brunn" width="340">
</p>

## Kretsloppet

| Del | Vad den betyder | Vad den inte betyder |
|---|---|---|
| Brunn | Ofärdiga idéer får undersökas och skrivas ned | Att idén är verifierad fysik |
| Rötter | Evidens och provenans som ett påstående kan spåras till | Att en liknande text räcker som källa |
| Stam | Bärande V: en relation består så länge dess verifieringsvillkor håller | Att ett lokalt fel nollställer oberoende poster |
| Spegel | Tripp, Trapp och Trull prövar vad som kan bära nästa nivå | Att två genomgångar av samma räkning är två bevis |
| Krona | Nya idéer och hypoteser | Att en hypotes redan är stam |

Fröet får gro. Spegeln prövar. Stammen bär. Kronan växer. Det som brister behöver inte fälla hela trädet.

## Spegeln

Tripp, Trapp och Trull är tre moment i en prövning, inte tre betydelser av poststatus.

1. **Tripp — identifiera.** Skriv uttrycket, enheten för varje symbol, resultatsenheten, antagandena, det förväntade utfallet och provenansen. Namnet är en etikett.
2. **Trapp — motpröva.** Gå bakåt från resultatet på en annan väg än den som räknade fram det. Skriv vad som är gemensamt underlag. En andra körning av samma funktion är en egengranskning.
3. **Trull — bevara.** Behåll det som fortfarande har minst en giltig stödväg och inget direkt motbevis. Ett fel i en post tar inte bort en oberoende post.

Framåt- och bakåtvägen ska kunna vara oense. När de är oense väljs ingen sida automatiskt. Saknas ett underlag som vägen kräver är beslutet vetenskaplig status `STOP`, med `stop_reason` som namnger just det underlaget. Gissa inte och fyll inte luckan med resten av repot.

## Poststatus och arbetsflöde

Poststatus har den betydelse `docs/STATUS_MODEL.md` skriver: `EST`, `DER`, `HYP`, `STOP`, `ERR` och `SYM`.

Arbetsflödesord är separata. `ACCEPT` betyder att en granskning inom sin angivna omfattning kan gå vidare till människa. `REVISE` betyder att samma sak ska rättas och prövas igen. `INCONCLUSIVE` betyder att verktyget avbröts innan ett utfall fanns. `STOP_REBUILD` betyder att den aktuella reparationen ska sluta. Inget av dessa ord är en poststatus. Inget av dem publicerar kanonisk kunskap.

Modeller får föreslå `DER`, `HYP`, `STOP`, `SYM` och `ERR`. De tilldelar inte `EST`. De skriver inte i kanoniska `data/`. Ett programtest är `verification_type: software_test` och är inte ett fysikaliskt experiment. Överensstämmelse mellan två modeller är inte evidens.

## PatchLedger

Ett lokalt fel repareras lokalt. Protokollet förs i klartext om den checkout som används inte har en körande räknare. En räknare som finns ska använda samma nyckel och får inte nollställa oberoende poster.

Felidentiteten är trippeln test-ID, förväntat utfall och SHA-256 av indata. Samma trippel är samma fel. Ett annat test, ett annat förväntat utfall eller en annan indata är ett nytt fel.

Ett försök räknas bara när en verklig kod- eller regeländring har gjorts, det relevanta testet har körts mot ändringen, utfallet fortfarande visar felet eller en regression inom de registrerade testen, och utfallet är loggat. En upprepad körning utan ny ändring räknas inte. Ett verktygsavbrott är `INCONCLUSIVE`: det ökar inte räknaren och nollställer den inte.

1. Första dokumenterade misslyckandet ger `REVISE`.
2. Andra dokumenterade misslyckandet ger `REVISE` och en beroendegranskning på den andra vägen.
3. Tredje dokumenterade misslyckandet ger `STOP_REBUILD` för den felidentiteten.

Då avbryts lokal patchning. Orsakerna, evidensen och historiken står kvar. Senaste bärande V står kvar. Oberoende giltiga poster står kvar. Ytterligare ett försök på samma identitet lägger inte till en fjärde orsak. Tre misslyckanden betyder att reparationsstrategin har nått sitt stopp. De betyder inte att stammen är falsk.

En dokumenterad patch som uppfyller det förväntade utfallet avslutar den felcykeln. Den ändrar inte en annan felidentitet, höjer inte `HYP` till `EST` och skriver inte i `data/`.

## Lyftprovet

Provet använder bara befintliga regler. En sten har massan 10 kg. Den angivna gravitationsaccelerationen är 9,81 m/s². Anta att kapaciteten är den uppåtriktade kraften på stenen, att inga andra vertikala krafter verkar, och att domänen är den makroskopiska, icke-relativistiska domän som redan står i `UPI<physics,1,classical,newtonian_mechanics>`.

Framåt från `F = ma` med `a = g` är den krävda kraften 98,1 N. Bakåt från `W = F·d` över samma positiva höjd ger samma jämförelse, eftersom höjden tar ut sig. De två vägarna är två ekvationer ur den befintliga posten.

- 120 N räcker under antagandena. Det påståendet är `DER`. Det är inte en mätning av en viss sten och därför inte ett nytt `EST`.
- 50 N räcker inte. Påståendet att just den kraften lyfter stenen är `ERR`. Underskottet, 48,1 N, är ett härlett resultat. En annan angiven kraft är ett nytt fall. Ett löfte om en framtida maskin ändrar inte 50 N.
- Okänd kapacitet är `STOP`. Den saknade storheten är lyftkapaciteten. Varken 50 N eller 120 N får fyllas i.
- Påståendet att energi uppstår utan motsvarande tillförsel, med `Q = 0` och `W = 0` i `Delta U = Q - W` från `UPI<THERMODYNAMICS,1,ENERGY_ENTROPY,FIRST_SECOND_LAWS>`, är `ERR`. Mer lyftkraft ändrar inte den ekvationen. Om det bara är sagt att systemet är slutet för massa, och värme eller arbete inte är angivna, saknas gränsen: det läget är `STOP`.

Ett lokalt verktygsfel, till exempel att dimensionskontrollen inte har enheten m/s², dokumenteras där det uppstår. Det tar inte bort den newtonska posten och inte termodynamikposten.

## Så följer en ny läsare sidan

1. Läs den här kartan.
2. Läs `docs/SCOPE.md` innan ett annat projekt behandlas som UPI.
3. Klassa en post med `docs/STATUS_MODEL.md`. Håll arbetsflödesorden ovan skilda från den klassningen.
4. Pröva framåt och bakåt. Namnge den saknade källan i stället för att gissa.
5. Reparera ett fel i taget. Vid tredje dokumenterade misslyckandet: stanna den felcykeln och behåll stammen.
6. Lämna kanonisk publicering till en människa.

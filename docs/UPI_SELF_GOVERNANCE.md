# UPI – självbeskrivande grundordning

Version: 1.2 (förslag)
Status: Föreslagen, inte antagen
Omfattning: [Universal Physics Index](https://github.com/dpstudio-se/Universal-Physics-Index-UPI)

Detta dokument beskriver hur UPI ska användas, byggas, granskas, ändras och återupprättas. Det ersätter inte fungerande kod. Medan statusraden säger föreslagen binder dokumentet ingenting.

`legalConclusion` för svensk rätt lämnas öppen. UPI:s regler är inte svensk grundlag.

## § 1. Ändamål

UPI ska samla, jämföra, härleda och pröva fysikaliska och matematiska relationer med öppen provenans.

UPI ska själv beskriva hur dess innehåll får skapas, användas, verifieras, ändras, ogiltigförklaras och återupprättas.

En fungerande relation ska inte förkastas enbart därför att dess fullständiga betydelse ännu är okänd.

## § 2. Grundprincip V

Objekt får förändras. En relation består så länge dess verifieringsvillkor håller.

En störning i en återkoppling är inte i sig ett motbevis mot den verifierade kedjan.

Bevara det som fortfarande har en giltig stödväg. Ompröva det som förlorat sitt stöd.

Olika namn kan beskriva samma matematiska struktur. Likheten ska prövas. Den ska inte antas från namnet, från en liknande form eller från att två uttryck har samma dimension.

TF 1766 får användas som historisk och metodisk referens. Den är inte ett fysikaliskt bevis. Den gällande regeringsform som denna text hänvisar till är RF 1974:152. RF 1772 är inte öppnad här och är inte en källa för denna ordning.

## § 3. Företräde

När texterna är oense gäller denna ordning:

1. Schema och körande kod binder det som programmet faktiskt kontrollerar.
2. `AGENTS.md` binder agentens arbete i repot.
3. `docs/SCOPE.md` vinner om en fil behandlar ett annat projekt som UPI. Detta repo är `dpstudio-se/Universal-Physics-Index-UPI`.
4. `docs/STATUS_MODEL.md` binder betydelsen av poststatus för kanoniska poster.
5. Detta dokument binder, först efter att en maintainer antagit det, hur dessa regler själva får ändras.
6. Tills dokumentet är antaget gäller punkt 1–4.

En felsökningsanteckning i `AGENTS.md` kan kalla ett loggfynd, en källa eller ett test `EST` för den observationen. Det är inte samma sak som poststatus `EST` i `src/upi/models.py`: etablerat inom angiven vetenskaplig domän och stödd av provenans. En kanonisk post får inte ärva statusen bara för att ordet är detsamma.

## § 4. Språk

Normativa regler i denna ordning ska skrivas på vårdad, enkel och begriplig svenska. Ett tekniskt ord ska förklaras när betydelsen inte är läsbar i meningen.

Varje central regel ska ange vad som gäller, varför regeln finns, hur den kontrolleras och hur den får ändras.

Språklagen (2009:600) 11 § är öppnad på riksdagen.se: «Språket i offentlig verksamhet ska vara vårdat, enkelt och begripligt.» Den meningen är en förebild för klarspråk. Den säger inte att UPI är offentlig verksamhet. Språklagen är inte en av de fyra grundlagar som RF 1 kap. 3 § namnger.

Ingen regel får ges en betydelse som bara finns i en oläst symbol.

## § 5. Roller

Rollerna är uppgifter. De är inte konton och inte behörighet.

- Förslagsroll: formulera hypotesen, ta emot mänsklig återkoppling och peka på observationen.
- Granskningsroll: kontrollera dimensioner, sakpåståenden och brus.
- Syntesroll: följa beroenden och kontrollera om de två bedömningarna möts.

En granskning får kallas oberoende bara när det är redovisat vad som faktiskt är oberoende och vilka underlag som är gemensamma. En andra genomgång av samma agent är en egengranskning. Det står redan i `AGENTS.md`.

## § 6. Status och publicering

Poststatus är `EST`, `DER`, `HYP`, `STOP`, `ERR` och `SYM`, med den betydelse `docs/STATUS_MODEL.md` skriver.

Programvarutest, matematisk härledning och empiriskt fysikexperiment är skilda verifieringstyper. Ett resultat från `src/upi/relation_preservation.py` har `verification_type: software_test`. Det sätter inte `claims_experimental_verification`. Det tilldelar inte `EST`.

Modeller får föreslå `DER`, `HYP`, `STOP`, `SYM` och `ERR`. De får inte tilldela `EST` och de får inte skriva i kanoniska `data/`. `src/upi/merge.py` avvisar `EST` utan maintainer-promotion. `ACCEPT` i en spegelgranskning publicerar inte kanonisk kunskap.

Status får inte höjas enbart genom samstämmighet mellan AI-system.

## § 7. Tripp – identifiera

Tripp är namnet på det första steget. Det betyder: läs relationen, enheten, symmetrin och beroendet bakom varje begrepp.

Skriv uttrycket, enheten för varje symbol, resultatsenheten, symmetrin och provenansen. Namnet är en etikett. Det är inte ett bevis för att uttrycket gäller.

## § 8. Trapp – motpröva

Trapp är namnet på prövningen. Likhet godtas bara när alla dessa villkor är uppfyllda:

- båda relationerna har provenans,
- uttrycken är lika när blanksteg tas bort,
- dimensionskontrollen i `equation_dimensions_match` passerar för båda,
- resultatsenheten är densamma,
- de angivna symmetrierna är desamma.

Uttryck skrivs inte om algebraiskt. `a+b` och `b+a` är därför inte automatiskt samma struktur.

Samma struktur med olika namn ger status `DER` för själva jämförelsen. Den jämförelsen är inte fysikalisk ekvivalens. Ett krav på fysikalisk ekvivalens från denna jämförelse ger `STOP`.

Samma namn med olika dimension eller olika uttryck ger `ERR` för likhetspåståendet. De underliggande posterna raderas inte av det utfallet.

Olika uttryck ger `SYM`: en analogi, inte en identitet.

Saknad provenans, okänd enhet eller olika symmetri ger `STOP` med angivet skäl.

## § 9. Trull – bevara

Trull är namnet på bevarandet. Ett verifierat påstående står kvar när minst en fullständig giltig stödväg finns och inget direkt motbevis kräver omprövning.

Ett fel i en post får inte utan detta prövade skäl ta bort en annan post.

Varje verifierat påstående ska ha stabil identitet, påstående och tillämpningsområde, evidens eller härledning, antaganden och dimensioner, beroenden, verifieringsstatus, version och en historik som inte skrivs över.

## § 10. Ogiltigförklaring och återupprättande

`D` är mängden som ogiltigförklaras. Ett påstående får ligga i `D` bara när det finns i den föregående verifierade mängden och den uppdaterade evidensen visar att ingen giltig stödväg återstår, eller att ett direkt motbevis finns.

`A` är mängden som återupprättas. Ett påstående får ligga i `A` bara när en tidigare historikhändelse har ogiltigförklarat det och ny evidens åter uppfyller villkoren.

`N` är mängden nya verifieringar. Ett påstående som tidigare ogiltigförklarats återkommer genom `A`, inte genom `N`.

`D`, `A` och `N` ska vara parvis disjunkta.

Tidigare fel och deras provenans ska finnas kvar i historiken. Återupprättande är en ny verifieringsstatus. Det är inte en omskrivning av den tidigare händelsen.

## § 11. Invariant

Låt `E_(k-1)` vara den förväntade verifierade mängden efter föregående godkända steg.

`E_k = (E_(k-1) \\ D_k) ∪ A_k ∪ N_k`

`E_k` beräknas av `expected_verified` utan att läsa den registrerade mängden `R_k`. Därefter byggs evidensslutningen från stödvägar och provenans. Kravet är:

`E_k` = evidensslutningen = `R_k`

Falskt borttagna är `E_k \\ R_k`. Falskt kvarhållna är `R_k \\ E_k`. Båda ska vara tomma. Ett steg som inte uppfyller kravet ändrar inte den bärande mängden.

Varje medlem i `E_k` ska ha dokumenterad evidens och minst ett beroende som fortfarande gäller.

## § 12. Tre försök

En misslyckad patch på en namngiven gren räknas. Orsaken skrivs i historiken.

Efter tre misslyckade försök på samma gren är beslutet `STOP`. Orsakerna finns kvar. Den verifierade mängden återgår till den senaste bärande mängd som uppfyllde invarianten. Oberoende poster i den mängden står kvar. Ett förslag som inte kom in i den mängden förblir utanför. Ytterligare försök på samma gren stannar i `STOP` och lägger inte till en fjärde orsak.

En godkänd ändring nollställer den grenens felräknare. Den ändrar inte en annan gren.

## § 13. Ändringsordning

En ändring av kod eller av detta dokument ska gå igenom:

1. Förslag med syfte, omfattning och berörda regler.
2. Provenans med källor, versioner och antaganden.
3. Påverkan på resultat, beroenden och gränssnitt.
4. Prövning av logik, dimensioner, evidens och berörda regressionstester. Ett test som inte gäller ska markeras med skäl.
5. Spegelgranskning: en bedömning från implementationen och en från evidensen. Den andra får inte bara kopiera den första.
6. Beslut `ACCEPT`, `REVISE` eller `STOP`, med motivering.
7. Dokumentation av den godkända ändringen. Publicering till kanoniska `data/` kräver maintainer-godkännande. Ingen ändring får automatiskt upphöja `HYP` till `EST`.
8. Möjlighet att återgå om nya fel upptäcks, utan att tidigare provenans förstörs.

Ändring av denna ändringsordning ska använda samma åtta steg. En AI-agent får inte ensam fastställa en ny grundregel.

## § 14. Referensvärden

7,834 Hz, 8,000 Hz och 8,200 Hz är tre skilda kontroller i `data/examples/hypothesis_8hz.json`. 8,0 Hz är där en hypotes, inte en universell konstant. `README.sv.md` nämner också 377 Hz som ett valbart exempel. `docs/FREQUENCY_TYPES.md` säger att samma tal och samma enhet inte gör två betydelser utbytbara.

7,83 Hz är inte den siffra repot skriver, och den är inte en noggrannare form av 8 Hz.

`CONTROL_CLOCK_HZ` i `src/upi/resilience.py` är en programmets styrklocka. Denna ordning ändrar den inte och gör den inte till en naturlag.

Kvarstående hypoteser efter denna programändring:

- Om en algebraisk omskrivning, till exempel `a+b` och `b+a`, är samma struktur. Programmet antar det inte.
- Om 7,834 Hz, 8,0 Hz och 8,2 Hz har en gemensam fysikalisk bärare. Posterna säger inte det.
- Om en strukturell `DER`-jämförelse motsvarar en fysikalisk identitet. Jämförelsen säger att den inte gör det.

## § 15. Acceptanstester

Testerna ligger i `tests/test_relation_preservation.py`. De körs med:

```bash
.venv/bin/python -m pytest tests/test_relation_preservation.py
```

| Test | Godkänt när |
|---|---|
| Lika struktur, olika namn | Uttryck, dimension, enhet och symmetri stämmer. Status är `DER`. Fysikalisk ekvivalens är falsk. |
| Lika namn, olika dimension | Likhetspåståendet är `ERR`. |
| Flera stödvägar | En fallen stödväg tar inte bort påståendet när en annan giltig stödväg finns, om inget direkt motbevis finns. |
| Lokalt fel | En fallen post lämnar den oberoende posten kvar, med sin provenans. |
| Tre misslyckade patchar | Tredje försöket är `STOP`. Den bärande mängden och historiken står kvar. |
| Ny verifiering | `N` utökar mängden. Tidigare medlemmar står kvar. |
| Återupprättande | `A` återställer status. Den tidigare ogiltigförklaringen finns kvar i historiken. |
| Oberoende `E` och `R` | `E` byggs utan `R`. Avvikelse ger `REVISE` och lämnar den bärande mängden orörd. |
| Provenans | Borttagen och återupprättad post kan läsas i historiken. |
| Programtest är inte fysikbevis | `verification_type` är `software_test`. `EST` kan inte tilldelas av modulen. |

Varje körning redovisar testnamn, utfall och att resultatet är ett programtest.

## § 16. Stoppvillkor

En ändring får accepteras när de tillämpliga obligatoriska testerna passerar, kvarstående osäkerhet är synlig, provenans och beroenden är dokumenterade och inget öppet invariantsbrott rör den ändrade mängden.

`STOP` avgränsas till den berörda grenen. Oberoende poster får stå kvar.

Öppnade meningar som denna ordning inte tillämpar som ett domslut:

- RF 1 kap. 1 §: «All offentlig makt i Sverige utgår från folket.» Folkstyrelsen bygger på fri åsiktsbildning och på allmän och lika rösträtt. «Den offentliga makten utövas under lagarna.»
- RF 8 kap. 14 §: grundlag stiftas genom två likalydande beslut, med den vilandeperioden, det rikstäckande valet och den tid paragrafen skriver.
- RF 8 kap. 18 §: «En lag får inte ändras eller upphävas på annat sätt än genom lag.»
- RF 11 kap. 3 §: «Ingen myndighet, inte heller riksdagen, får bestämma hur en domstol ska döma i det enskilda fallet eller hur en domstol i övrigt ska tillämpa en rättsregel i ett särskilt fall.»

UPI är inte den domstolen. Ett programresultat är inte det avgörandet.

## § 17. Slutprincip

UPI ska utvecklas genom prövbar ändring, inte genom omotiverad nollställning.

Bevara det som håller. Ompröva det som förlorat stöd. Återupprätta det som åter får stöd. Håll det oförklarade öppet utan att kalla det bevisat.

Samma verifierade relation kan bära olika namn när prövningen i § 8 har passerat. Samma namn är inte samma relation förrän den prövningen har passerat.

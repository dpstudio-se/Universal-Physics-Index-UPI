# Granskning och leveransplan för UPI:s UI

Omfattning: bidragsvyn (`/`) och modellaboratoriet (`/lab`). Planen gäller
programvara och gränssnitt; den utgör inte fysikalisk validering.

## Granskningsresultat

### EST — observerat

- Båda sidorna serveras lokalt från UPI:s bidragsserver.
- Vid 320, 375 och 413 px visningsbredd hade bidragsvyn `scrollWidth=561 px`;
  modellaboratoriet hade ingen motsvarande horisontell overflow.
- `GET /api/nodes` returnerade 73 poster. Långa postadresser gav gridens
  1fr-kolumn en minsta innehållsbredd på cirka 545 px.
- Bidragsvyn saknade status för tom sökning och nätverksfel. Sökning startade
  en ny begäran vid varje tangenttryckning.
- Före ändringar passerade Node-sviten med 4 tester. De riktade Python-testerna
  gav 22 passerade och 7 setup-fel när Windows nekade åtkomst till pytest:s
  standardkatalog under `%TEMP%`; dessa fel inträffade före testkropparna.

### DER — slutsats från observationerna

Gridens automatiska minsta spårstorlek tillåter långa adresser att göra
bidragsvyn bredare än mobilens visningsyta. Sök- och inskickningsflödena behöver
tydliga väntande-, tom- och felstatusar samt skydd mot onödiga eller föråldrade
resultat.

## Prioriterad plan

1. **P0 — Responsivitet och tillgänglighet**
   - Hindra långa adresser från att vidga gridspår.
   - Säkerställ att formulärkontroller får plats i panelen och har synlig
     tangentbordsfokus.
   - Acceptans: ingen horisontell sidoverflow vid 320–1024 px på `/` eller
     `/lab`.

2. **P1 — Robusta interaktioner**
   - Lägg till laddnings-, tom- och felstatus för indexlistan.
   - Debounca sökning och avbryt äldre begäranden så gamla svar inte skriver
     över nyare resultat.
   - Gör formulärets HYP-, DER- och STOP-fältkrav villkorliga i klienten och
     visa nätverksfel vid inskickning eller batchimport.
   - Acceptans: sökning och formulär ger begriplig status även utan träffar
     eller vid API-fel; villkorade fält valideras före inskickning.

3. **P2 — Verifiering**
   - Kör riktade Python- och JavaScript-tester.
   - Verifiera sidbredd och centrala interaktioner i webbläsaren.
   - Håll mjukvarutestning åtskild från experimentell verifiering.

## Leveransstatus

- **P0 klart:** bidragsvyn håller sig inom visningsbredden vid 320, 375, 413,
  768 och 1024 px. Formkontroller och långa adresser får plats; explicita
  `:focus-visible`-stilar är tillagda.
- **P1 klart:** indexet visar laddnings-, tom- och felstatus; sökning debouncas
  och avbryter äldre anrop. HYP-, DER- och STOP-fältkrav valideras i formuläret.
  Felhantering för nätverksfel finns i inskickning och batchimport.
- **P2 klart:** 29 riktade Python-tester passerade, liksom 4 Node-tester och
  `node --check` av klientkoden. Webbläsarkontroller verifierade mobilbredd,
  tom sökning, villkorade fältkrav samt fel- och återställningsstatus.
- **Ingen fysikvalidering utförd:** testerna verifierar endast
  `verification_type: software_test`.

## Öppet produktbeslut

Bidragssidan använder engelska (`lang="en"`), medan laboratoriet använder
svenska (`lang="sv"`). Ingen översättning gjordes i denna leverans eftersom
primärt UI-språk inte är fastställt. Nästa minsta beslut är att välja svenska,
engelska eller en uttrycklig tvåspråkig lösning innan copy och språkmetadata
görs konsekventa.

## Avgränsningar

- Ingen ny frontend-ram eller beroende införs.
- API-kontrakt, datamodell, kanoniska poster och vetenskapliga statusar ändras
  inte.
- Större designomtag eller nya funktioner prioriteras först efter att P0 och
  P1 är stabila och granskningsbara.

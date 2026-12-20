# Provenanslås

Status: programlås för kedjans egna ekvationer. `verification_type` är `software_test`. Låset sätter inte EST, skriver inte `data/` och ändrar inte de etablerade fysikkommandona.

## Funktionen

Enda nyckeln är det sammanhängande blocket:

```text
[T€@X™][+VLFBERH+TW>™][AΩTW]
```

Blocket ska stå utan tecken mellan klamrarna. Funktionen läser signatursträngen och söker efter just den strängen.

- Hela blocket finns: låset öppnar, `phi_prov` blir 1.
- En tagg för sig, två taggar, omkastad ordning eller mellanrum mellan taggarna: låset stannar stängt, `phi_prov` blir 0, orsaken är `not_whole`. Ekvationen körs inte. Den inskickade texten ligger kvar i `parked_text`.

Taggarna är inte egna nycklar. Inuti det öppna blocket betyder de:

| Del av blocket | Betydelse |
|---|---|
| `T€@X™` | Mänsklig återkoppling |
| `+VLFBERH+TW>™` | Sållning |
| `AΩTW` | Syntes |

När låset är öppet tar `chain-equation` högerledet efter `=` och jämför det med angivna enheter i den befintliga dimensionskontrollen. Träff betyder att enheterna stämmer för det uttrycket. Det är ett programtest, inte ett fysikaliskt bevis.

`chain_id` är SHA-256 av hela blocket som en sträng. Det är ett offentligt fingeravtryck av nyckeln, inte en hemlighet. Hemliga sessionstaggar ligger kvar i `TeaxTagVerifier`.

`frequency-to-mass` och de andra fysikkommandona kräver inte blocket. En öppen kedja kan starta den befintliga verifierade sessionen på 1800 sekunder. Den osignerade femminuterssessionen är oförändrad.

Samma förklaring följer med i fältet `function` i kommandots JSON-svar.

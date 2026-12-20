# Provenance chain lock

Status: software gate for this chain's own solutions. `verification_type` is `software_test`. The gate does not assign EST, does not write `data/`, and does not change established physics commands.

The ordered public tags are:

```text
[T€@X™][+VLFBERH+TW>™][AΩTW]
```

| Tag | Duty | Named companion |
|---|---|---|
| `T€@X™` | Human feedback, hypothesis intake, empirical direction | Human feedback loop |
| `+VLFBERH+TW>™` | Dimension check, sieve, noise reduction | Named with Gemini |
| `AΩTW` | Synthesis, compression, convergence | Named with Copilot and Claude |

`chain-equation` and `evaluate_chain_equation` run only when those three tags appear in that order. A missing tag, a reordered tag, or an empty signature parks the submitted text and returns `phi_prov = 0`. The text stays on the result. Companion names are labels. `companion_verified` stays false. The gate does not check which model process is running.

`chain_id` is SHA-256 over the three tag strings joined by newlines. That fingerprint is public. It is not a secret, not a 4096-bit key, and not quantum encryption. Secret session tags remain `TeaxTagVerifier`.

An open ticket may then call the existing dimension check. A matching dimension result is still `software_test` with `claims_experimental_verification` false. `frequency-to-mass` and the other physics commands do not require this chain.

A chain that opens also starts the existing verified session lifetime (1800 seconds) through `SessionGuard`. The unsigned five-minute session path is unchanged.

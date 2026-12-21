# Empirisk Studie 2 (`INFINITY-TEKNET-STUDY-2026-002`): Fixed-Share Hedge Multi-Expert Feedback i UPI

- **Studie-ID:** `INFINITY-TEKNET-STUDY-2026-002`
- **Föregångare:** `INFINITY-TEKNET-STUDY-2026-001`
- **Förregistrerat protokoll (`protocol.json`) SHA-256 (låst före datainsamling):** `3238980254293c34db832cf5da85082e64d962301a6e2cfe1d09145ca34b0a7f`
- **Rådata (`real_host_sensors.csv`, `N = 600`, `59.9 s`) SHA-256:** `f595d4a098628ea87dc8d657c7fb0984386eb47b7a426385e93bc1d775aa49ce`
- **Körning i UPI:** `uv run upi teknet-self-test --data-root data --bootstrap-resamples 4000` (`verification_type: software_test`, `assigns_est: false`, `scientific_promotion: NONE`)

---

## 1. Förregistrerad hypotes (`[HYP]`)

Studie 1 visade att ensam `AR(3)+NLMS` slog frusen kontroll på `k10temp` (+19 %), men förlorade mot enkel naiv persistens (`0.131` vs `0.103 °C`). Studie 2 prövade om en strikt kausal **Fixed-Share Hedge meta-kontroller** över tre experter (`naive_persistence`, `nlms_ar3_pi_c`, `ewma_0_35`, $\gamma = 0.35$, blandning $\lambda = 0.02$) på ett **nytt, 4× längre 60-sekundersdataset** (`N_test = 510` ut-ur-urvalet-steg per kanal) klarar:
1. **`H1_ctrl`:** Slå frusen `AR(3)`-kontroll med `S ≥ 0.72`, relativ förbättring `≥ 5 %`, `DM_HAC p < 0.05` och 95 % Block-Bootstrap undre KI över 5 %-tröskeln.
2. **`H1_all_weather`:** Hålla sig inom 2 % non-inferiority mot `min(MAE_ctrl, MAE_naive)` över alla 3 riktiga sensorer.
3. **`H0_falsification`:** Fortfarande avvisa vitt brus (`R5 → B2`), avvisa 25 % tappad feedback (`R6 → B3`) och hålla 0 framtida dataläckage.

---

## 2. Observerade resultat (`N_test = 510` per kanal) `[EST]`

| Kanal | $\text{MAE}_{\text{ctrl}}$ | $\text{MAE}_{\text{naive}}$ | $\text{MAE}_{\text{NLMS}}$ | $\text{MAE}_{\text{Hedge}}$ | $\Delta$ vs ctrl | `DM_HAC p` (vs ctrl) | Non-inf. kvot | Lärda vikter (`naive / NLMS / EWMA`) | Utfall |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`k10temp_degC`** | 0.3606 | 0.1419 | 0.1299 | **0.1268** | **+64.83 %** | `4.44e-16` | **0.8936** (PASS) | `0.343 / 0.564 / 0.093` | **`PROVISIONAL_ACCEPT`** |
| **`amdgpu_degC`** | 1.9840 | 1.9510 | 1.6886 | **1.6218** | **+18.25 %** | `2.39e-06` | **0.8313** (PASS) | `0.496 / 0.084 / 0.420` | **`PROVISIONAL_ACCEPT`** |
| **`cpufreq_MHz`** | **360.09** | 479.41 | 385.16 | 389.33 | **−8.12 %** | `0.99965` | 1.0812 (FAIL) | `0.193 / 0.388 / 0.419` | **`IMPROVEMENT_REJECTED`** *(→ `B2`)* |

- **Säkerhetsgrindar (Hedge):** `R4_drift = PROVISIONAL_ACCEPT`, `R5_null = INCONCLUSIVE (→ B2)`, `R6_degraded = GATE_REJECT_PROCESS (→ B3)`, `zero_future_leakage = True`.
- **Hedge mot Studie 1 ensam NLMS:** På `amdgpu_degC` slog Hedge ensam NLMS statistiskt signifikant (`1.6218` vs `1.6886 °C`, `DM_HAC p = 0.0221 < 0.05`). På `k10temp_degC` var Hedge bäst av alla fyra modeller (`0.1268 °C`, 10.6 % bättre än naiv persistens).

---

## 3. Vetenskaplig slutsats & direkt mekanistisk upptäckt (`[DER]` / `[HYP]`)

- **Vad som styrktes:** På båda termiska kanalerna med verklig drift (`k10temp` och `amdgpu`) slog Fixed-Share Hedge **samtliga tre baslinjer** (frusen `AR(3)`, naiv persistens och ensam `AR(3)+NLMS`) med stor marginal och klarade både `PROVISIONAL_ACCEPT` och non-inferiority (`0.894` respektive `0.831`).
- **Vad som ärligt falsifierades (`H1_all_weather`):** På den stationära, högfrekvent brusiga kanalen `cpufreq_MHz` förlorade **både** ensam NLMS (`385.2 MHz`) och Hedge (`389.3 MHz`) mot frusen `AR(3)` (`360.1 MHz`, 95 % KI `[-46.0, -12.2] MHz`) och fick ärligt utfall **`IMPROVEMENT_REJECTED`** (parkerad i `B2`).
- **Exakt orsak (`[DER]`):** Vår förregistrerade expertpool innehöll enbart *reaktiva* experter (`naive`, `NLMS`, `EWMA`) men **inte den stationära/frusna `AR(3)`-ankaren själv**. När signalen är stationär kring sitt medelvärde betalar varje adaptiv expert en variansstraffavgift genom att jaga brus.
- **Falsifierbar hypotes för Studie 3 (`[HYP]`):** Att inkludera den frusna/stationära `AR(3)`-modellen som en 4:e valbar expert i Hedge-poolen (`[frozen_ar3, naive_persistence, nlms_ar3_pi_c, ewma_0_35]`) bör eliminera variansstraffet på `cpufreq_MHz` utan att tappa de termiska vinsterna på `k10temp` och `amdgpu`.

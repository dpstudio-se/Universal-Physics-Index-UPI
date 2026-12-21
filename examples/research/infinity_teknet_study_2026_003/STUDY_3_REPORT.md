# Empirisk Studie 3 (`INFINITY-TEKNET-STUDY-2026-003`): 4-Experts Förankrad Fixed-Share Hedge (`frozen_ar3_anchor`) i UPI

- **Studie-ID:** `INFINITY-TEKNET-STUDY-2026-003`
- **Föregångare:** `INFINITY-TEKNET-STUDY-2026-002`
- **Förregistrerat protokoll (`protocol.json`) SHA-256 (låst före datainsamling):** `958e77c7bda10b728e4be20ab448c4ab1ac3ed21e19ada340f1dd3095d60b1fd`
- **Rådata (`real_host_sensors.csv`, `N = 600`, `59.901 s`) SHA-256:** `57d9191e9b889bfaea681c0818d88c9c2bcf088a8941e4b65f316ebb7275c183`
- **Körning i UPI:** `uv run upi teknet-self-test --data-root data --bootstrap-resamples 4000` (`verification_type: software_test`, `assigns_est: false`, `scientific_promotion: NONE`)

---

## 1. Förregistrerad hypotes (`[HYP]`)

Studie 2 falsifierade ärligt 3-experts reaktiv Hedge på stationär högbrusig `cpufreq_MHz` (`−8,12 %`, `IMPROVEMENT_REJECTED → B2`) eftersom den frusna/stationära `AR(3)`-modellen saknades i expertpoolen. Studie 3 prövar 4-experts förankrad Fixed-Share Hedge (`[frozen_ar3_anchor, naive_persistence, nlms_ar3_pi_c, ewma_0_35]`) på ett nytt oberoende 60 s realtidsdataset (`N_test = 510` steg per kanal), plus direkt ablation på Studie 2:s `cpufreq_MHz`.

---

## 2. Resultat på nytt 60 s realtidsdataset (`N_test = 510`) `[EST]`

| Kanal | Frusen `AR(3)` | Naiv (`y_{t-1}`) | Ensam `NLMS` | **4-exp. Hedge** | Δ vs ctrl | `DM_HAC p` (vs ctrl) | Non-inf. kvot | Lärda vikter (`frozen / naive / NLMS / EWMA`) | Utfall |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`amdgpu_degC`** | 1.9571 | 1.6647 | 1.6078 | **1.5522** | **+20.69 %** | `2.22e-16` | **0.9324** (PASS) | `0.064 / 0.133 / 0.244 / 0.560` | **`PROVISIONAL_ACCEPT`** |
| **`cpufreq_MHz`** | 418.73 | 352.14 | 307.93 | **308.22** | **+26.39 %** | `4.16e-07` | **0.8753** (PASS) | `0.095 / 0.058 / 0.438 / 0.409` | **`PROVISIONAL_ACCEPT`** |
| **`k10temp_degC`** | 0.0761 | **0.0664** | 0.0713 | 0.0731 | +3.98 % | `0.21519` | 1.1007 (FAIL*) | `0.239 / 0.268 / 0.254 / 0.239` | `INCONCLUSIVE` *(→ `B2`)* |

*\*På `k10temp_degC` låg CPU-temperaturen i termisk jämvikt under detta 60 s fönster: hela skillnaden mellan naiv och 4-exp. Hedge var `0.0067 °C` (`6.7 mK`), vilket är `19×` mindre än `k10temp`-sensorns `0.125 °C` kvantiseringssteg — en verklig mätupplösningsgräns (ADC-kvantiseringsgolv).*

### Direkt ablation på Studie 2:s stationära `cpufreq_MHz` (`[EST]`)
- **Studie 2 (3-exp. utan ankare):** `MAE = 389.33 MHz` mot frusen `360.09 MHz` (`−8.12 %`, `non_inferiority = 1.0812 FAIL`, `IMPROVEMENT_REJECTED`).
- **Studie 3 (4-exp. med `frozen_ar3_anchor`):** **`MAE = 366.70 MHz`** (`−1.83 %`, **`non_inferiority = 1.0183 ≤ 1.02 PASS`**). Hedge tilldelade automatiskt `frozen_ar3_anchor` högst vikt (**`36.4 %`**) och eliminerade variansstraffet.

### Säkerhetsgrindar (4-exp. Hedge) `[EST]`
- `R4_drift_verdict = PROVISIONAL_ACCEPT`
- `R5_null_verdict = INCONCLUSIVE (→ B2)` (falsifiering fungerar)
- `R6_degraded_verdict = GATE_REJECT_PROCESS (→ B3)` (processgrind håller)
- `zero_future_leakage = True`

---

## 3. Samlad slutsats över Studie 1 → 2 → 3 (`[DER]`)

1. **Mekanismen från Studie 2 är verifierad:** Att inkludera en stationär ankare (`frozen_ar3_anchor`) i Hedge-poolen eliminerade det stationära variansstraffet på Studie 2:s `cpufreq_MHz` (`1.0812 → 1.0183 PASS`) och gav samtidigt `PROVISIONAL_ACCEPT` på både `amdgpu` (+20.69 %, slog även ensam NLMS `p = 1.89e-4`) och `cpufreq` (+26.39 %, `p = 4.16e-7`) i Studie 3.
2. **Ingen magi under kvantiseringsgolvet:** När en fysisk sensor vilar i jämvikt under sitt eget kvantiseringssteg (`0.125 °C` för `k10temp`, observerad MAE `0.066–0.076 °C`) ger Hedge inte någon falsk vinst utan parkerar ärligt i `B2` (`INCONCLUSIVE`).
3. **Epistemisk status kvarstår oförändrad:** Samtliga mjukvarukontroller är `verification_type: software_test`; UPI-noden stannar på `HYP` (`assigns_est: false`) tills mänsklig granskning (`26D`) avgör eventuell statusförändring.

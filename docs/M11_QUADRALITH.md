# M11_QUADRALITH — UPI-local candidate adapter

> 🚧 M11_QUADRALITH is a proposed 27D Albert-algebra and 3×4 oscillator candidate. This UPI-local adapter checks algebraic utilities and a seeded Kuramoto system; the projection blocks, wave equation, soliton dynamics, and annihilation energy accounting remain unspecified. No OpenWave criterion has been physically validated. [OpenWave criteria](https://github.com/openwave-labs/openwave/blob/main/MODELS.md)

The summary above follows OpenWave's **65-word cell rule**: at most 65 prose words, excluding the status tag and links. It is an orientation only, not a result or a substitute for the runnable evidence.

## Status and scope

- **Candidate status:** `HYP`; the model's scientific interpretation has not been independently tested.
- **Adapter verification:** `software_test`; a test establishes only the behavior of the stated software inputs.
- **Decision:** `STOP` for OpenWave scoring. This directory is a local adapter; it does not add a model to OpenWave, change its score table, or imply maintainer admission.
- **Provenance needed:** model-author identity and intent, source specification, derivations, inputs/calibration targets/predictions, falsifiers, and independent reproduction.

OpenWave's onboarding process requires model-owned equations, runnable research evidence, and author/maintainer review. Its current package metadata declares Python `>=3.12`; the CI workflow therefore uses Python 3.12. This UPI workflow does not import OpenWave internals.

## Implemented mathematical substrate

### Albert algebra

`models/m11_quadralith/core_tensor.py` stores a Hermitian 3×3 octonion matrix as three real diagonal coordinates and three 8-component octonions (27 real coordinates). It defines octonion conjugation and multiplication under the Fano triples in that module, and the Jordan product

```text
x ∘ y = (xy + yx) / 2
```

This specifies a coordinate convention for the standard real algebra. It does **not** define a physical interpretation for its coordinates.

### Projection matrix

The supplied specification gives

```text
scale = 1 / sqrt(6 * (1 + phi^2))
phi = (1 + sqrt(5)) / 2
theta = (0, 2*pi/3, 4*pi/3)
```

but gives no entries or operation defining the phase rotation of each 3×9 block. `projection_from_blocks()` therefore accepts three already phase-rotated blocks, applies the stated scale, and does not invent their entries. `ProjectionMatrix.verify_isometry()` checks row isometry and rank-nullity for a supplied matrix. The test uses a synthetic coordinate projection to test this checker only; it is not evidence that an M11 `P_3x27` satisfies either condition.

### 3×4 Kuramoto torus

`simulate_kuramoto()` uses 12 identical-frequency oscillators, periodic nearest-neighbour XY coupling on a 3×4 lattice, `J=15.0 s^-1`, `f0=8.0 Hz`, RK4, `dt=0.0005 s`, duration `0.250 s`, and deterministic seed 11. It includes the declared cavity-feedback term `-gamma_damp * sin(theta[i] - (omega0*t + theta_0[i]))`, with `gamma_damp=34.0 s^-1` and configurable stationary phase offsets `theta_0[i]` (zero by default). This is an explicit numerical model assumption, not an independently established physical mechanism.

The reported phase impedance is evaluated from each oscillator's phase error relative to its own co-rotating target. The test averages `|Z|` and `Omega_Z = |Im(Z)|/(|Re(Z)| + 1e-6)` over `t >= 0.150 s`, after the stated transient interval. No separate 30–110 ms injection term is modeled; the cutoff defines the measurement window, not a simulated injection boundary. Since this ratio depends on phase reference, the target-relative convention is part of the test definition; the result is software verification only.

The thresholds `|Z| >= 0.90` and `Omega_Z <= 0.25` are software acceptance checks for that declared numerical run only. They are not a physical observation or an OpenWave criterion result.

### Damping and phase-conjugate projection

`apply_cavity_damping()` follows the supplied numeric relation by scaling amplitude by `1-kappa`. With `kappa=0.35`, the amplitude factor is `0.65` and the squared-amplitude ratio is `0.4225`. This is the explicitly chosen meaning of the supplied `r²` relation; it should not be confused with a convention where `1-kappa` is itself an energy ratio.

`phase_conjugate_projector()` constructs `P+ = (I+J)/2` after checking that `J` is a symmetric involution. For the swap involution on an anti-phase pair `(a,-a)`, `P+` returns zero. Under Euclidean squared norm, this removes 100% of the pair's norm. An energy-conservation claim is therefore `STOP` until the model supplies an energy functional, dynamical accounting, and any energy-reservoir terms. The projector alone does not establish energy closure.

## Five requested test branches

| Branch | Software result in this adapter | Candidate status | Missing definition / boundary |
| --- | --- | --- | --- |
| Isometry and nullspace dimension | Generic checker passes on a synthetic 3×27 coordinate projection | `STOP` | Exact phase-rotated block coefficients and `P_3x27` |
| Klein–Gordon dispersion | Not run | `STOP` | Field equation, domain, boundary conditions, and independent solver |
| Derrick/soliton stability | Not run | `STOP` | Soliton evolution equation, energy functional, and specified perturbation coupling |
| Annihilation energy conservation | Projector-only Euclidean norm loss is measured as 100% | `STOP` | Full energy definition and energy-reservoir accounting |
| Kuramoto phase locking | Numerical threshold test is run | `HYP` | Independent model derivation and OpenWave review; test is not physical validation |

The test suite also checks the stated squared-amplitude damping ratio. It writes `benchmark_results.json` and `benchmark_results.png` to the repository root.

## OpenWave 31-criterion matrix

The criteria below follow the current OpenWave `MODELS.md` order. `🚧` means not yet tested as an OpenWave model criterion. Local software checks do not promote a row; this adapter has **0/31 validated criteria**.

| # | OpenWave criterion | M11 status | Local evidence |
| ---: | --- | :---: | --- |
| 1 | Charge quantization | 🚧 | None |
| 2 | Electron rest energy (mass) | 🚧 | None |
| 3 | de Broglie clock (Zitterbewegung) | 🚧 | None |
| 4 | Particle stability (Derrick escape) | 🚧 | Test blocked: no soliton equation |
| 5 | Magnetic moment μ (g ≈ 2, magnetostatics) | 🚧 | None |
| 6 | Angular momentum J (spin ℏ/2) | 🚧 | None |
| 7 | Spin-½ statistics (720° double cover) | 🚧 | None |
| 8 | Antimatter + annihilation | 🚧 | Projector norm loss only; no energy balance |
| 9 | Neutrinos (neutral states) | 🚧 | None |
| 10 | Neutrino oscillations (PMNS) | 🚧 | None |
| 11 | Lepton mass spectrum (μ, τ) | 🚧 | None |
| 12 | Quarks | 🚧 | None |
| 13 | Baryons: bound state (p, n) | 🚧 | None |
| 14 | Baryons: mass ordering + charge profile | 🚧 | None |
| 15 | Baryons: exact masses | 🚧 | None |
| 16 | Deuteron (binding + quadrupole) | 🚧 | None |
| 17 | Nuclear structure (levels, halos) | 🚧 | None |
| 18 | Mesons (π, K) | 🚧 | None |
| 19 | Dark matter candidate | 🚧 | None |
| 20 | Electric force (Coulomb 1/r, electrostatics) | 🚧 | None |
| 21 | Lorentz covariance (+ Coulomb = EM) | 🚧 | None |
| 22 | Strong force: confinement | 🚧 | None |
| 23 | Running coupling | 🚧 | None |
| 24 | Weak force: muon decay | 🚧 | None |
| 25 | Weak force: beta decay (n → p) | 🚧 | None |
| 26 | Gravity: Newton limit (GEM) | 🚧 | None |
| 27 | Gravity: local metric phenomena | 🚧 | None |
| 28 | Cosmology: Λ / cosmic acceleration | 🚧 | None |
| 29 | EM waves (Maxwell) | 🚧 | Kuramoto synchronization is not an EM-wave test |
| 30 | Quantum wave equation (Klein–Gordon) | 🚧 | Test blocked: no wave equation |
| 31 | Orbital quantization (atomic structure) | 🚧 | None |

## Reproduction

From the UPI repository root:

```powershell
python -m pip install pytest numpy scipy matplotlib
python -m pytest -q xperiments/test_m11_quadralith.py
```

`pytest` failures mean a tested software condition failed. Skipped tests record a specific `STOP` reason. A successful run only verifies the executed numerical routines and does not establish OpenWave admission, empirical validation, or physical equivalence.

## External references

- [OpenWave model onboarding](https://github.com/openwave-labs/openwave/blob/main/ONBOARDING_MODELS.md)
- [OpenWave 31-criterion matrix and 65-word rule](https://github.com/openwave-labs/openwave/blob/main/MODELS.md)
- [OpenWave Python requirement](https://github.com/openwave-labs/openwave/blob/main/pyproject.toml)

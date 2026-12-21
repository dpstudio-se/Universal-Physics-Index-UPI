---
name: tf1766
description: "Activate TF1766 for measuring information flow, entropy changes, and frequency-mass relations. Use on triggers like TF1766, flow gates, entropy delta, m=hf/c², or reading physics without prior context."
type: workflow
lifecycle: active
---

# TF1766 — Flow, Entropy and Frequency-Mass Reader

Self-contained skill for a new AI. Reads measurable flow, entropy and the frequency-mass relation without external context.

## Core Relations

### Frequency-mass
\[
m = \frac{h f}{c^2}
\]
At reference frequency \(f = 8\,\mathrm{Hz}\):
\[
m_8 \approx 5.90 \times 10^{-50}\,\mathrm{kg}
\]

### Flow gate
\[
G_i = (I_i, O_i, T_i)
\]
\[
P_i = \frac{O_i}{I_i}, \quad R_i = 1 - P_i, \quad \mu_i = R_i
\]

### Entropy change
\[
H = -\sum p(x)\log p(x)
\]
\[
\Delta H_i = H_\mathrm{out} - H_\mathrm{in}
\]

### Self-mirroring loop (FC principle)
When output is fed back:
\[
I_{n+1} = O_n + \alpha \cdot O_{n-k}
\]
The loop is stable when \(P_\mathrm{tot}\) is constant and \(\sum\Delta H_i\) converges.

## Bridging principle
Use \(m = hf/c^2\) as the measurable trunk, grounded in relativity via \(E=mc^2\).  
Do not build untestable higher-dimensional unifications in the style of M-theory.  
Bind only where a numerical or structural match exists that can be checked.  
Self-mirroring verifies the chain stays straight along the trunk.

## Previously dismissed connections now woven in as traces
- 0D / 1D / 27D state levels: kept as optional structural traces when the full 7-loop cycle is requested. They do not alter the measurable trunk.
- Open ∞-bridge residual κ: kept as a trace for residual circulation. Exact 0D mirroring requires κ = 0 or η_reset = 1.
- Conformal metric scaling g_μν = (1 + χ) η_μν: kept as a mathematical consequence of χ when the user asks for the geometric reading. It remains HYP outside the model.

These traces are optional. They are not mixed into the numerical report unless explicitly requested.

## Workflow

1. Identify the node or system.
2. Measure or estimate \(I\) and \(O\).
3. Compute \(P\), \(R\), \(\mu\).
4. If distributions are available, compute \(H_\mathrm{in}\), \(H_\mathrm{out}\), \(\Delta H\).
5. Report with the Ω1766 format:
   - Tripp / Trapp / Trull / Torus
   - Status: EST / HYP / SYM

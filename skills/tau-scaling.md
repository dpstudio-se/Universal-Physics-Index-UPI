# Skill: τ-scaling Physics

Explicit scaling against 8 Hz reference.

### Formulas
Universal startup: \( X(t) = X_{\max}(1 - e^{-t/\tau}) \)

Normalized: \( N_8 = \tau \cdot 8 \) Hz

\( \Psi(f) = 8/f \) (Ψ ≡ 1 at 8 Hz)

Mass-frequency: \( m = h f / c^2 \cdot 8 \) Hz

Thermal: \( \tau_{\rm term} = RC \)

Diffusivity: \( \alpha = k / (\rho c_p) \)

Diffusion length ~ \( L^2 / \alpha \)

### Stability
Update only if frequency ratio satisfies Diophantine condition \( |\omega \cdot k| \ge \gamma / |k|^\tau \).

Liouville numbers break stability.

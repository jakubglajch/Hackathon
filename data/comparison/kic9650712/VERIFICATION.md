# Overenie dát Quasar Pulse

Pôvod, identita, obsah a opakovateľnosť meraní prešli auditom. Kontrola 5 uvádza najväčšie chyby z výpočtov priamo na reálnych meraniach bez okna a s Hannovým oknom.

| Súbor | 1 Pôvod | 2 Identita | 3 Obsah | 4 Opakovateľnosť | 5 Fourier |
|---|---|---|---|---|---|
| kplr009650712-2011271113734_llc.fits | ✅ SHA-256 `2c395e89` | ✅ KIC 9650712 · 0.053″ | ✅ Q10 · DR25 · 29.425 min · e-/s · BJD 2455739.846 až 2455833.269 · 4573 → 4085 (10.67% vyradených) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 3.58e-15 · Δ SciPy 0.00e+00 · Parseval 4.41e-16 · inverzia 1.04e-17 |
| kplr009650712-2012004120508_llc.fits | ✅ SHA-256 `d7e197a9` | ✅ KIC 9650712 · 0.053″ | ✅ Q11 · DR25 · 29.423 min · e-/s · BJD 2455834.208 až 2455931.326 · 4754 → 3712 (21.92% vyradených · nad limitom: 240 neplatný čas alebo tok, 802 príznak SAP_QUALITY) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 4.81e-15 · Δ SciPy 0.00e+00 · Parseval 3.15e-16 · inverzia 2.08e-17 |
| kplr009650712-2012088054726_llc.fits | ✅ SHA-256 `3d9a3687` | ✅ KIC 9650712 · 0.053″ | ✅ Q12 · DR25 · 29.424 min · e-/s · BJD 2455932.409 až 2456015.022 · 4044 → 3245 (19.76% vyradených) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 1.31e-14 · Δ SciPy 0.00e+00 · Parseval 1.03e-15 · inverzia 4.86e-17 |
| kplr009650712-2012179063303_llc.fits | ✅ SHA-256 `9a6c9f22` | ✅ KIC 9650712 · 0.053″ | ✅ Q13 · DR25 · 29.425 min · e-/s · BJD 2456015.737 až 2456106.057 · 4421 → 2859 (35.33% vyradených · nad limitom: 120 neplatný čas alebo tok, 1442 príznak SAP_QUALITY) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 3.99e-16 · Δ SciPy 6.42e-18 · Parseval 4.12e-16 · inverzia 3.47e-18 |
| kplr009650712-2012277125453_llc.fits | ✅ SHA-256 `06b4cdbd` | ✅ KIC 9650712 · 0.053″ | ✅ Q14 · DR25 · 29.425 min · e-/s · BJD 2456107.140 až 2456204.322 · 4757 → 4102 (13.77% vyradených) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 1.26e-15 · Δ SciPy 0.00e+00 · Parseval 1.83e-15 · inverzia 9.54e-18 |
| kplr009650712-2013011073258_llc.fits | ✅ SHA-256 `0ee97ab5` | ✅ KIC 9650712 · 0.053″ | ✅ Q15 · DR25 · 29.423 min · e-/s · BJD 2456206.488 až 2456304.137 · 4780 → 3981 (16.72% vyradených) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 5.54e-15 · Δ SciPy 0.00e+00 · Parseval 7.21e-16 · inverzia 3.47e-17 |
| kplr009650712-2013098041711_llc.fits | ✅ SHA-256 `dcecd384` | ✅ KIC 9650712 · 0.053″ | ✅ Q16 · DR25 · 29.424 min · e-/s · BJD 2456305.097 až 2456390.959 · 4203 → 3397 (19.18% vyradených) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 2.88e-15 · Δ SciPy 6.25e-17 · Parseval 4.33e-16 · inverzia 8.67e-18 |
| kplr009650712-2013131215648_llc.fits | ✅ SHA-256 `6d6dd55f` | ✅ KIC 9650712 · 0.053″ | ✅ Q17 · DR25 · 29.425 min · e-/s · BJD 2456392.226 až 2456424.001 · 1556 → 1267 (18.57% vyradených) | ✅ SHA-256, všetky vzorky a výsledky zhodné | ✅ bez okna aj s Hannom · Δ DFT 8.51e-15 · Δ SciPy 0.00e+00 · Parseval 3.96e-16 · inverzia 1.39e-17 |

Počty v kontrole 3 vyjadrujú vstupné riadky a riadky s konečným časom aj tokom a nulovým príznakom SAP_QUALITY. Ide o audit podmienok pred výberom súvislého úseku. Podrobné počty podľa dôvodu sú v `provenance.json`.

Každý lokálny súbor bol porovnaný s veľkosťou a ETag v inventári MAST. Kontrola 4 znovu načítala FITS, zopakovala výpočty a porovnala SHA-256 súboru aj vzoriek.

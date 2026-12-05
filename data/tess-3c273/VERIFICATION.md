# Fourierova analýza optickej variability Zw 229-15 (Kepler) a 3C 273 (TESS)

## Overenie meraní TESS a porovnania s Keplerom

Všetky kontroly sa zopakovali 10× so zhodnými výsledkami.

| Produkt | Pôvod | Identita | Obsah FITS | Opakovateľnosť | Fourier |
|---|---|---|---|---|---|
| S46 SPOC SAP | ✅ MAST, SHA-256 ca63c558 | ✅ TIC 377297839, 0.0025″ | ✅ DR66, 120.012 s, 19542 → 15746 | ✅ vedecký obsah FITS a opakované výpočty | ✅ NumPy · Δ DFT 7.11e-13 · Δ SciPy 4.44e-16 |
| S91 TESScut AP | ✅ MAST, SHA-256 3acc042d | ✅ TIC 377297839, 0.0020″ | ✅ DR125, 199.990 s, 9983 → 5125 | ✅ vedecký obsah FITS a opakované výpočty | ✅ NumPy · Δ DFT 1.95e-12 · Δ SciPy 3.55e-15 |

V sektore 91 sa dva súbory TESScut líšia kartami CHECKSUM a časovými komentármi kariet DATASUM. Hodnoty DATASUM, kalibrované pixely, časy, príznaky a ostatné hlavičky sa zhodujú.
 S46 má zhodný kontrolný súčet aj s oficiálnym zrkadlom MAST. Súčet blokov FITS bol pre všetky rozšírenia prepočítaný priamo z bajtov.

## S46 · SPOC SAP

- Neplatné riadky 1736, príznaky kvality 1340, okraje blokov 720, zvýšené pozadie 0.
- Najdlhší úsek TESS má 3773 vzoriek a efektívnu dĺžku 5.2408 d.
- Rozdiel efektívnych dĺžok v páre s Keplerom je 4.87 s.

- Najdlhšie úseky, pásmo 0.5896 až 24.4685 d⁻¹. Zw 229-15 má A = -2.1422 ± 0.2963, B = -5.7823 z 41 bodov. 3C 273 má A = -0.8137 ± 0.1409, B = -6.3471 z 125 bodov. Odhad šumu TESS je 8.188e-08 d. Nad 3× odhadom je 23/125 bodov TESS použitých vo fite.
- Rovnaká dĺžka, pásmo 0.5896 až 24.4685 d⁻¹. Zw 229-15 má A = -2.1422 ± 0.2963, B = -5.7823 z 41 bodov. 3C 273 má A = -0.7174 ± 0.2721, B = -6.4007 z 41 bodov. Odhad šumu TESS je 9.159e-08 d. Nad 3× odhadom je 7/41 bodov TESS použitých vo fite.

## S91 · TESScut AP

- Neplatné riadky 0, príznaky kvality 3159, okraje blokov 409, zvýšené pozadie 1290.
- Najdlhší úsek TESS má 2872 vzoriek a efektívnu dĺžku 6.6478 d.
- Rozdiel efektívnych dĺžok v páre s Keplerom je 52.87 s.

Kontrola apertúry má koreláciu 0.9842. Kontrola alternatívnej oblasti pozadia má koreláciu 0.9915.

- Najdlhšie úseky, pásmo 0.5896 až 24.4685 d⁻¹. Zw 229-15 má A = -2.1422 ± 0.2963, B = -5.7823 z 41 bodov. 3C 273 má A = -1.6223 ± 0.1193, B = -5.1053 z 159 bodov. Odhad šumu TESS je 7.981e-08 d. Nad 3× odhadom je 65/159 bodov TESS použitých vo fite.
- Rovnaká dĺžka, pásmo 0.5896 až 24.4685 d⁻¹. Zw 229-15 má A = -2.1422 ± 0.2963, B = -5.7823 z 41 bodov. 3C 273 má A = -1.5565 ± 0.2182, B = -5.0325 z 41 bodov. Odhad šumu TESS je 7.952e-08 d. Nad 3× odhadom je 20/41 bodov TESS použitých vo fite.

Priamky majú tvar log₁₀ P = A log₁₀ f + B. Dolná hranica pásma má toleranciu 0,1 %, aby sa pri takmer rovnako dlhých úsekoch zachovali blízke prvé koše FFT. Horná hranica je pevná. Obe metódy najmenších štvorcov sa zhodujú s toleranciou 10⁻¹² pri každom koeficiente. ± je formálna štandardná chyba sklonu z regresie (SciPy linregress).

Orientačný odhad bieleho šumu TESS je Δt krát výberový rozptyl rozdielov susedných meraní relatívneho toku. Pri nezávislých chybách to zodpovedá 2σ²Δt. Do rozdielov môžu vstúpiť aj rýchle zmeny jasnosti a prístrojové efekty.


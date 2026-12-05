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


## Spriemerované periodogramy · Bartlettova metóda

Audit **10×** so zhodným SHA-256 `98125751ddd5e5bb5a5681ec145ae45511ca68b206b4c120b2cb5874529ba2e6`.
Bootstrap **1000** prevzorkovaní úsekov, základný seed `6932990`.
Kepler má 49 meraní na úsek. Prvý koš každého prístroja zodpovedá približne jednému dňu. Konce intervalov v tabuľke označujú čas posledného merania. Efektívna dĺžka FFT je NΔt.
Fit A sa vzťahuje na zložku N·fᴬ modelu N·fᴬ + C. Interval 16–84 % a σ z bootstrapu sú opisné. Susedné úseky môžu byť korelované.

### Bez okna

| Dáta | M | N | Δf [d⁻¹] | A fitu | Medián A (16–84 %) | σ boot | Formálna chyba A | C | Šum z rozdielov | Priamka celé pásmo | Priamka nad 3× šumom |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| kepler | 32 | 49 | 0.998779 | -2.0731 | -2.0757 (-2.1372 až -2.0210) | 0.0596 | 0.1091 | 1.335e-08 | 9.560e-09 | -1.4275 ± 0.0716 (24 košov) | -1.8162 ± 0.0717 (10 košov) |
| s46 | 18 | 721 | 0.998512 | -1.4497 | -1.4671 (-1.7681 až -1.2078) | 0.3493 | 0.2567 | 6.600e-08 | 8.389e-08 | -0.6228 ± 0.0711 (24 košov) | príliš málo (2 košov) |
| s91 | 10 | 433 | 0.997741 | -1.9284 | -1.9215 (-2.0667 až -1.7720) | 0.1558 | 0.1819 | 8.495e-08 | 8.223e-08 | -1.4733 ± 0.0881 (24 košov) | -1.6210 ± 0.1001 (10 košov) |

- S46, rozdiel mediánov ÷ kombinované σ: 1.718 (orientačné porovnanie).
- S91, rozdiel mediánov ÷ kombinované σ: 0.925 (orientačné porovnanie).

- kepler, seed 1190914176, Δ DFT 3.659e-16, Δ SciPy 2.776e-17, Parseval 4.553e-16.
- s46, seed 718710669, Δ DFT 4.653e-14, Δ SciPy 1.144e-16, Parseval 1.962e-16.
- s91, seed 757209330, Δ DFT 4.291e-14, Δ SciPy 4.475e-16, Parseval 8.711e-16.

### Hannovo okno

| Dáta | M | N | Δf [d⁻¹] | A fitu | Medián A (16–84 %) | σ boot | Formálna chyba A | C | Šum z rozdielov | Priamka celé pásmo | Priamka nad 3× šumom |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| kepler | 32 | 49 | 0.998779 | -3.1157 | -3.1136 (-3.3464 až -2.8793) | 0.2353 | 0.1942 | 3.021e-09 | 3.512e-09 | -1.0475 ± 0.1397 (24 košov) | príliš málo (2 košov) |
| s46 | 18 | 721 | 0.998512 | -1.4176 | -1.4549 (-1.9823 až -1.0369) | 0.6157 | 0.3911 | 2.886e-08 | 3.142e-08 | -0.3837 ± 0.0619 (24 košov) | príliš málo (1 košov) |
| s91 | 10 | 433 | 0.997741 | -2.2333 | -2.2535 (-2.4837 až -2.0080) | 0.2462 | 0.2134 | 2.901e-08 | 3.077e-08 | -1.3515 ± 0.1252 (24 košov) | -1.6234 ± 0.1312 (5 košov) |

- S46, rozdiel mediánov ÷ kombinované σ: 2.516 (orientačné porovnanie).
- S91, rozdiel mediánov ÷ kombinované σ: 2.525 (orientačné porovnanie).

- kepler, seed 1363212637, Δ DFT 6.488e-17, Δ SciPy 7.152e-18, Parseval 6.127e-16.
- s46, seed 395961914, Δ DFT 2.228e-14, Δ SciPy 6.206e-17, Parseval 1.780e-16.
- s91, seed 396384254, Δ DFT 1.377e-14, Δ SciPy 2.289e-16, Parseval 5.582e-16.

### Použité súvislé úseky

| Dáta | Štvrťrok alebo sektor | Začiatok BKJD/BTJD | Koniec BKJD/BTJD |
|---|---|---:|---:|
| kepler | Q6 | 567.832948850 | 568.813766533 |
| kepler | Q7 | 653.161824110 | 654.142595780 |
| kepler | Q7 | 667.791652056 | 668.772421893 |
| kepler | Q7 | 675.617378121 | 676.598148100 |
| kepler | Q7 | 679.233967886 | 680.214738204 |
| kepler | Q7 | 681.154643214 | 682.135413882 |
| kepler | Q7 | 687.100567583 | 688.081339234 |
| kepler | Q7 | 696.867430465 | 697.848204895 |
| kepler | Q7 | 708.963675849 | 709.944455351 |
| kepler | Q7 | 711.497357207 | 712.478137982 |
| kepler | Q8 | 784.036027492 | 785.016859119 |
| kepler | Q10 | 916.021168071 | 917.002000863 |
| kepler | Q10 | 928.588042287 | 929.568867176 |
| kepler | Q10 | 984.371434598 | 985.352223326 |
| kepler | Q11 | 1050.941580383 | 1051.922350774 |
| kepler | Q11 | 1067.859894106 | 1068.840668174 |
| kepler | Q11 | 1084.860009953 | 1085.840791289 |
| kepler | Q11 | 1092.522379764 | 1093.503165435 |
| kepler | Q12 | 1144.034998893 | 1145.015821989 |
| kepler | Q13 | 1212.979983702 | 1213.960838116 |
| kepler | Q13 | 1221.868978591 | 1222.849833379 |
| kepler | Q13 | 1239.013492585 | 1239.994345614 |
| kepler | Q14 | 1308.080908313 | 1309.061728612 |
| kepler | Q14 | 1312.167655358 | 1313.148472955 |
| kepler | Q14 | 1340.938031755 | 1341.918830163 |
| kepler | Q14 | 1346.761513007 | 1347.742307708 |
| kepler | Q14 | 1355.241280387 | 1356.222069941 |
| kepler | Q14 | 1364.436160371 | 1365.416944789 |
| kepler | Q15 | 1383.316169075 | 1384.296944936 |
| kepler | Q16 | 1538.301663632 | 1539.282501171 |
| kepler | Q17 | 1576.391152822 | 1577.372005832 |
| kepler | Q17 | 1587.507488282 | 1588.488342860 |
| s46 | S46 | 2553.370773703 | 2554.370866173 |
| s46 | S46 | 2555.052874632 | 2556.052969544 |
| s46 | S46 | 2556.446062690 | 2557.446158939 |
| s46 | S46 | 2558.114279225 | 2559.114376663 |
| s46 | S46 | 2559.115765687 | 2560.115863660 |
| s46 | S46 | 2560.117252686 | 2561.117351045 |
| s46 | S46 | 2561.118740070 | 2562.118838608 |
| s46 | S46 | 2562.805017253 | 2563.805115025 |
| s46 | S46 | 2567.052643085 | 2568.052741914 |
| s46 | S46 | 2568.054130941 | 2569.054231030 |
| s46 | S46 | 2569.055620059 | 2570.055720946 |
| s46 | S46 | 2570.057109975 | 2571.057211407 |
| s46 | S46 | 2571.058600437 | 2572.058702242 |
| s46 | S46 | 2572.303171612 | 2573.303273681 |
| s46 | S46 | 2573.304662712 | 2574.304764837 |
| s46 | S46 | 2574.306153867 | 2575.306255873 |
| s46 | S46 | 2575.467383391 | 2576.467484913 |
| s46 | S46 | 2576.468873942 | 2577.468974417 |
| s91 | S91 | 3775.794238222 | 3776.794215935 |
| s91 | S91 | 3776.796530693 | 3777.796504588 |
| s91 | S91 | 3789.437311822 | 3790.437268994 |
| s91 | S91 | 3790.439583704 | 3791.439536884 |
| s91 | S91 | 3791.441851587 | 3792.441802164 |
| s91 | S91 | 3792.444116862 | 3793.444065664 |
| s91 | S91 | 3793.446380359 | 3794.446327789 |
| s91 | S91 | 3794.448642481 | 3795.448588782 |
| s91 | S91 | 3796.302708837 | 3797.302653534 |
| s91 | S91 | 3797.304968220 | 3798.304912303 |

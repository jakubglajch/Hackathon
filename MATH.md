# Fourierova analýza optickej variability Zw 229-15 (Kepler) a 3C 273 (TESS)

Z meraní najprv vyberieme súvislý úsek a jasnosť vyjadríme relatívne k priemeru. Potom vypočítame Fourierovo spektrum. Pôvod a kvalitu meraní overujeme pred výpočtom.

## 1. Eulerov vzorec

$$
e^{i\varphi}=\cos\varphi+i\sin\varphi,\qquad i^2=-1
$$

**Symboly a jednotky.** $i$ je imaginárna jednotka a $\varphi$ je uhol v radiánoch.

**Intuícia.** Komplexná exponenciála je bod na kružnici. Pri otáčaní sa jeho vodorovná súradnica mení podľa kosínusu a zvislá podľa sínusu. Fourierova transformácia s nimi počíta naraz, aby zistila silu zložky aj jej fázový posun.

**Kód.** `src/agn/fourier.py`, funkcia `naive_dft`.

## 2. Diskrétna Fourierova transformácia a FFT

$$
X_k=\sum_{n=0}^{N-1}x_n e^{-2\pi i kn/N},\qquad f_k=\frac{k}{N\Delta t}
$$

**Symboly a jednotky.** $x_n$ je relatívna jasnosť vzorky, $N$ počet vzoriek, $\Delta t$ mediánový krok v dňoch a $f_k$ frekvencia v d⁻¹. $X_k$ je komplexný koeficient frekvenčného koša $k$.

**Intuícia.** Každý kôš testuje inú frekvenciu. Keď sa merania pohybujú v jej rytme, príspevky sa sčítajú. FFT vypočíta rovnaké koeficienty ako priama DFT rýchlejším algoritmom.

**Kód.** `src/agn/fourier.py`, funkcie `analyze` a `verify_coefficients`. Výsledok NumPy overujeme priamou DFT a SciPy.

## 3. Amplitúda a výkonové spektrum

$$
A_k=\frac{c_k|X_k|}{N},\qquad S_k=\frac{c_k|X_k|^2}{N^2\Delta f}
$$

**Symboly a jednotky.** $A_k$ je amplitúda relatívnej jasnosti, $S_k$ výkonová hustota [1² / d⁻¹] a $N$ počet vzoriek. $c_k$ je 2 pre koše so združeným záporným košom a 1 pre nulový a prípadný Nyquistov kôš.

**Intuícia.** Väčší koeficient znamená silnejšiu zložku na danej frekvencii. Pri porovnávaní Keplera s TESS delíme výkon na kôš jeho šírkou $\Delta f$. Spektrá tak majú rovnakú jednotku aj pri rôznych krokoch vzorkovania.

**Kód.** `src/agn/fourier.py`, funkcia `analyze`.

## 4. Logaritmický graf výkonu

$$
\log_{10} P=A\,\log_{10} f+B
$$

**Symboly a jednotky.** $P$ je výkonová hustota relatívnej jasnosti a $f$ je frekvencia v d⁻¹. $A$ je sklon priamky. $B$ je hodnota log₁₀ P na priamke pri $f$ = 1 d⁻¹, teda pri časovej škále jedného dňa.

**Intuícia.** Vľavo sú pomalšie zmeny jasnosti, vpravo rýchlejšie. Pri zápornom sklone výkonová hustota s rastúcou frekvenciou klesá. Čím zápornejší je $A$, tým je pokles strmší. Pre každý objekt sa priamka počíta metódou najmenších štvorcov z kladných bodov v spoločnom frekvenčnom rozsahu.

**Príklad.** Pri porovnaní približne rovnako dlhých úsekov v S46 vychádza $A$ = −2,14 ± 0,30 pre Zw 229-15 a $A$ = −0,72 ± 0,27 pre 3C 273. Do každého fitu vstupuje 41 bodov. Znak ± označuje formálnu štandardnú chybu sklonu. Pokles je strmší pri Zw 229-15 a výsledok opisuje tieto vybrané úseky.

**Kód.** `src/agn/fourier.py`, funkcia `fit_log_power`.

## 5. Dĺžka úseku, kadencia a frekvencia

$$
T=N\Delta t,\qquad f_{\min}=\Delta f=\frac{1}{T},\qquad f_{\mathrm{Ny}}=\frac{1}{2\Delta t}
$$

**Symboly a jednotky.** $T$ je efektívna dĺžka súvislého úseku v dňoch. $\Delta f$ je šírka koša, $f_{\min}$ prvá kladná frekvencia a $f_{\mathrm{Ny}}$ Nyquistova hranica, všetky v d⁻¹. Horná os ukazuje časovú škálu $1/f$ v dňoch.

**Intuícia.** Dlhší súvislý úsek rozlíši bližšie frekvencie. Hustejšia kadencia TESS sprístupňuje vyššie frekvencie. Pri voľbe „Rovnaká dĺžka T“ majú oba úseky podobné frekvenčné rozlíšenie. Každý si zachová vlastný krok vzorkovania.

**Kód.** `src/agn/tess.py`, funkcia `match_duration`, a `prepare_tess_comparison.py`.

## 6. Ktoré objekty porovnávame

$$
M_B < -23
$$

**Symboly a jednotky.** $M_B$ je absolútna magnitúda v modrom pásme B.

**Intuícia.** Zw 229-15 je Seyfertova galaxia typu 1 a 3C 273 je kvazar. Oba objekty majú aktívne galaktické jadro. Uvedená hranica je historické kritérium svietivosti pre optický výber kvazarov. Výpočet spektra používa nameraný tok zo svetelných kriviek.

**Kód.** `data/targets.csv` uvádza klasifikáciu a jej zdroje. Absolútne $M_B$ pre Zw 229-15 je označené „NEOVERENÉ“. Historické kritérium pochádza zo Schmidt a Green (1983), The Astrophysical Journal, 269, 352, DOI 10.1086/161048.

## 7. Bartlettovo priemerovanie

$$
\overline{P}_k=\frac{1}{M}\sum_{j=1}^{M}P_{j,k},\qquad \mathrm{SE}_k=\frac{s_k}{\sqrt{M}}
$$

**Symboly a jednotky.** M je počet úsekov, sₖ smerodajná odchýlka výkonov a SEₖ štandardná chyba priemeru v jednotkách PSD.

**Intuícia.** Z každej súvislej časti meraní odrežeme rovnako dlhé, neprekrývajúce sa úseky. Pre každý vypočítame výkonové spektrum. Potom spriemerujeme výkon v rovnakom frekvenčnom koši. Jeden úsek môže dať veľmi nepravidelný graf. Pri nezávislých úsekoch štandardná chyba priemeru klesá približne ako 1/√M.

**V našich dátach.** Každý úsek má približne jeden deň. Tým sa určuje rozlíšenie asi 1 d⁻¹ aj po spriemerovaní. V aplikácii počítame spektrá bez váhovania okrajov úseku a používame menovateľ N²Δf.

**Kód.** `prepare_averaged_psd.py`, funkcia `dataset_result`.

## 8. Mocninový zákon a biely šum

$$
P(f)=N f^A+C,\qquad \sigma_{\log_{10} P}\simeq\frac{0.434}{\sqrt{M}}
$$

**Symboly a jednotky.** C je hladina šumu v (rel. tok)² · d. A je bezrozmerný sklon a f je frekvencia v d⁻¹.

**Intuícia.** Zložka N·fᴬ opisuje, ako výkon klesá s frekvenciou. Konštanta C opisuje vodorovnú hladinu bieleho šumu. Keď sa obe zložky prekrývajú, jedna priamka môže dať príliš plochý sklon. Fitujeme logaritmus súčtu oboch zložiek, s parametrami log₁₀ N, A a log₁₀ C. Tu N označuje mierku výkonu modelu.

**Váhy.** Pri nezávislých periodogramoch je relatívna chyba priemeru približne 1/√M. Po prechode na dekadický logaritmus dostaneme 1/ln(10) ≈ 0,434 ako násobok. Váha rezídua je pre daný dataset rovnaká v každom koši. Ide o aproximáciu. Porov. Papadakis a Lawrence, MNRAS 261 (1993), DOI 10.1093/mnras/261.3.612, a Vaughan, A&A 431 (2005), arXiv:astro-ph/0412697.

**Kontrola šumu.** Pri bielom nezávislom šume platí C ≈ Δt · var(rozdielov susedných vzoriek). Odhadujeme ju iba z rozdielov vnútri použitých úsekov. Mierka šumu z rozdielov môže zahŕňať aj rýchlu variabilitu.

**Kód.** `src/agn/averaged_psd.py`, funkcia `fit_noise_model`.

## 9. Bootstrap a neistota sklonu

$$
\sigma_{\mathrm{spol}}=\sqrt{\sigma_{\mathrm{K}}^2+\sigma_{\mathrm{T}}^2}
$$

**Symboly a jednotky.** σK a σT sú smerodajné odchýlky bootstrapových sklonov Keplera a TESS.

**Intuícia.** Náhodne vyberieme M celých už odmeraných úsekov s opakovaním a znovu spriemerujeme spektrá. Zakaždým vypočítame sklon. Túto kontrolu zopakujeme 1 000-krát s pevným seedom 6932990, z ktorého odvodíme seed pre každý dataset a okno.

**Čítanie výsledkov.** Uvádzame medián, 16. až 84. percentil a výberovú smerodajnú odchýlku sklonov. Rozdiel mediánov delíme kombinovanou odchýlkou pri predpoklade nezávislých odhadov Keplera a TESS. Tento pomer je opisný. Blízke úseky môžu byť korelované a prístrojové efekty sa doň nepremietajú.

**Kód.** `src/agn/averaged_psd.py`, funkcia `bootstrap_slopes`.

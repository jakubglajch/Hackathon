# Fourierova analýza optickej variability Zw 229-15 (Kepler) a 3C 273 (TESS)

V projekte `HackathonKvazar` dvojklikom spusti **Zw 229-15 a 3C 273 - Studio.exe**. Funguje offline. Prvá záložka porovnáva fotometriu Seyfertovej galaxie Zw 229-15 z Keplera a kvazaru 3C 273 z TESS.

- Pri výbere **S46** alebo **S91** sa obe spektrá zobrazia v jednom logaritmickom grafe. Horná os ukazuje časovú škálu v dňoch.
- **Rovnaká dĺžka T** berie z pôvodných súvislých intervalov najdlhšiu dostupnú dvojicu s rozdielom (T) najviac polovica kadencie TESS. Vypnutím voľby zobrazíš najdlhšie súvislé úseky oboch objektov.
- **log P / log f** zobrazí kladné body výkonovej hustoty v spoločnom pásme a priamku najmenších štvorcov pre každý objekt. Každý prístroj si zachová vlastnú mriežku frekvencií. Sklon A a priesečník B opisujú vybrané úseky. [Regresia logaritmovaného periodogramu](https://www.aanda.org/articles/aa/pdf/2005/07/aa1453.pdf#page=3)
- **Svetelné krivky** zobrazia pôvodné časy a oranžovo označia vybrané intervaly. Každý prístroj má svoju časovú referenciu BJD_TDB.
- **Fourierova analýza** má amplitúdu a výkon jednotlivých štvrťrokov Keplera. **Matematika** začína Eulerovým vzorcom a vysvetľuje, ako z neho vychádza FFT a ako čítať spektrum.

## Prezentácia

[Fourierova analýza optickej variability (PPTX, 11 snímok)](docs/Fourierova-analyza-optickej-variability.pptx): prečo porovnávame Zw 229-15 a 3C 273, dáta z MAST, súvislé úseky, FFT, spriemerované spektrá (Bartlett) s modelom N·fᴬ + C, bootstrap neistoty sklonov a porovnanie s literatúrou.

## Dáta

MAST identifikuje 3C 273 ako TIC 377297839 a TESScut uvádza sektory 46 a 91. Pre S46 je použitý pôvodný dvojminútový SPOC SAP. Pre S91 je použitá fotometria z kalibrovaného výrezu TESScut s kadenciou 200 s. Súčet pixelov v apertúre má odčítaný lokálny medián pozadia z prstenca. Kontrola používa ďalšiu apertúru aj ďalší prstenec. [Dokumentácia MAST](https://archive.stsci.edu/missions-and-data/tess/data-products.html) · [TESScut](https://mast.stsci.edu/tesscut/)

Z oboch sektorov sa vyraďujú neplatný tok alebo čas, nenulové príznaky kvality a pol dňa na oboch okrajoch pozorovacích blokov, ktoré oddeľuje výrazná medzera. V S91 sa podľa priestorového pozadia vyradia aj zasiahnuté snímky. Všetky zostávajúce medzery rozdeľujú FFT intervaly. Krivky sa normalizujú relatívnym tokom a pred FFT sa odčíta priemer daného úseku. Jeden kôš výkonu sa delí jeho šírkou Δf. Tým vznikne rovnaká jednotka výkonovej hustoty aj pre odlišné frekvenčné mriežky.

`data/targets.csv` má identifikátory, súradnice, červené posuny a dostupné údaje (M_B) so zdrojmi. `data/tess-3c273/VERIFICATION.md` a `comparison.json` uvádzajú dôkazy o meraniach, desať opakovaných auditov a výpočty pre obidva sektory. Zhodná dĺžka zlepšuje zhodu frekvenčného rozlíšenia. Kepler a TESS merali v odlišných pásmach a epochách a údaje slúžia na opis pozorovanej variability dvoch objektov.

Predvolený režim **Spriemerované spektrá** používa všetky úplné, približne jednodňové úseky. Porovnanie vyberá sektor S46 alebo S91 a zobrazuje model s bielym šumom a bootstrapový interval sklonu. Voľba **Jeden úsek** sprístupní pôvodné porovnanie s rovnakou dĺžkou T alebo s najdlhšími úsekmi.

Zostavenie z lokálnych FITS a opakovanie výpočtu spriemerovaných spektier:

```powershell
python prepare_averaged_psd.py --hann --output averaged-audit.json
python publish_averaged_psd.py averaged-audit.json
python -m pytest
& .\desktop\Build-Windows.ps1
```

`prepare_averaged_psd.py` overí vstupný audit MAST a zopakuje výber úsekov, výpočet FFT, kontrolu Parsevala a bootstrap desaťkrát. `publish_averaged_psd.py` obnoví grafy, záznam `averaged` a tabuľku úsekov. Po zmene `MATH.md` sa záložka Matematika generuje príkazmi `python prepare_stage4.py` a `python verify_release.py`.

## Prepočet

```powershell
python verify_stage1.py
python prepare_stage2.py
python verify_stage3.py
python prepare_stage4.py
python verify_release.py
python prepare_tess_comparison.py
python -m pytest
.\desktop\Build-Windows.ps1
```

# Multi-Signal Metabolic State Classification on Edge Hardware

AP Research project (fully computational).

**Research question.** To what extent does combining pH, dissolved oxygen (DO) and
lactate improve classification of mammalian cell metabolic states compared with any
single signal, and does that advantage survive INT8 compression on a Raspberry Pi 4?

## Current stage (due Nov 30, 2026)

- [x] Set up VS Code and GitHub repository
- [x] Install TensorFlow and SciPy
- [x] Confirm parameters and class boundaries (`configs/`)
- [x] Start simulating

## What is does computation wise:

- Cell culture simulator built, producing pH, dissolved oxygen and lactate
- Provisional parameters set for all 4 serum conditions
- 240 cultures simulated for seed 0, with growth phases labelled
- Cultures split into 168 train / 36 validation / 36 test
- Two figures made: baseline curves and example cultures

## Immediate next steps:
- [ ] Digitize Naciri Figs 1b, 3b and 4b in WebPlotDigitizer. Start here, since current parameters are based on eyeballed points.
- [ ] Refit the simulation parameters to those curves and update generator.yaml.

## TODOS (by Winter break)

- [x] Install TensorFlow
- [x] Get the Raspberry Pi 4 (waiting on arrival)
- [ ] Digitize the Naciri Figs 1b, 3b and 4b with WebPlotDigitizer
- [ ] Refit the parameters to those curves (the current ones are eyeballed)
- [x] Double-check every value in generator.yaml
- [ ] Confirm the 0.3/0.7 label mapping against Table 3
- [ ] Generate seeds 1–4 (simulate, then split)
- [ ] Windowing, normalisation, then training the models for the comparison
- [ ] Update methods section, will be using 240 instead of 300 cultures.




## Layout

```
configs/
  base.yaml          simulation settings + class boundaries
  generator.yaml     ODE parameters per serum condition
  scenarios/         (later)
data/raw/naciri2008/ digitized reference curves
scripts/check_env.py checks the TensorFlow / SciPy install
src/apres/           (later)
tests/               (later)
```

## Setup

TensorFlow 2.21 supports Python 3.10–3.13 (not 3.14), so use a 3.13 virtual environment:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/check_env.py
```

## Still to confirm

- Class boundary mapping for the 0.3 / 0.7 thresholds (methods draft Table 3).
- ODE parameters per serum condition (fit to digitized Naciri 2008 Figs 3b, 4b).
- The parameters are eyeballed, not digitized.
- β and Y_LS vary 5%, not 20% as in your plan.
- that only seed 0 has been generated so far.


## References

- Naciri M, Kuystermans D, Al-Rubeai M (2008). Monitoring pH and dissolved oxygen in
  mammalian cell culture using optical sensors. *Cytotechnology* 57:245–250.
  doi:10.1007/s10616-008-9160-1
- Morrissey, J., Cankorur‐Cetinkaya, A., Grassi, L., Harwood‐Stamper, A. J.,
  Welsh, J., Poskute, R., Kozakowska‐McDonnell, K., & Kontoravdi, C.
  (2026). Nicotinamide reverses the warburg effect in CHO cell culture.
  Biotechnology and Bioengineering, 123(7), 1902-1915. https://doi.org/
  10.1002/bit.70224 

<div align="center">

<h1>Curva</h1>

<p>
  <strong>Peru's electricity demand, forecast every 30 minutes, with the score in plain sight.</strong><br>
  For each operating area of the national grid (North, Centre, South): demand now, the next 24 hours with a range,
  and what was forecast yesterday against what actually happened.
</p>

<p>
  <a href="https://curva.rosewt.dev"><b>Live app</b></a> ·
  <a href="paper/short-paper.pdf"><b>Short paper (PDF)</b></a> ·
  <a href="README.es.md"><b>Leer en español</b></a>
</p>

<p><sub>The first load can take about 30 s: the API scales to zero when nobody is using it.</sub></p>

</div>

<p align="center"><img src="docs/img/curva-hero.jpg" width="100%" alt="Curva on desktop and on a phone, replaying Tuesday 10 March 2026 at 10:30 in the Centre area: actual demand 4,910 MW next to the 4,916 MW forecast a day earlier, with a range of 4,732 to 5,083, and the day's chart with actuals up to 10:30 and the forecast for the following 24 hours."></p>

<p align="center"><sub>"Did we get Tuesday 10 March 2026, 10:30, right?" Actual: 4,910 MW. Forecast a day earlier: 4,916 MW. The app is in Spanish.</sub></p>

Curva is a research project and the system built from it. It forecasts the demand of the three operating areas of
Peru's interconnected grid (SEIN) 1 hour and 24 hours ahead, from the data the grid operator (COES) publishes, and
shows its own error next to every number.

| If you are here for | Go to |
|---|---|
| The research: the question, the test and what did not hold | [The research](#the-research) |
| The engineering: what runs, how it is built and tested | [The system](#the-system) |
| The context: why Peru, why 2026, whose data | [Why Peru, why 2026](#why-peru-why-2026) |

## The research

**Question.** Does a very-short-term load forecast hold when demand reaches levels the model never saw in training?
One methodology, tested three times, each time in a harder setting:

| | Tetouan (Morocco) | Ceuta (Spain) | SEIN (Peru) |
|---|---|---|---|
| **Role** | Design the method | External validation | Main case |
| **Data** | 2017, every 10 min, 3 zones | 2019–2026, every 10 min | 2016–2026, every 30 min, 3 areas |
| **The hard part** | A single year of history | Summers the model never saw | The 2026 El Niño: demand levels never seen |

**How the test is set up**

- **Target:** the ratio between future demand and the mean of the last 24 hours, not the level.
- **Information rule:** a variable enters only with what was known at forecast time, with its real publication lag.
- **Yardstick:** the best of three naive references (same as now, as yesterday, or as last week at that time).
- **Split:** train on 2016–2024, choose the model on 2025 (a normal year), test on 2026 (out of distribution).
- **Hypotheses first:** seven hypotheses about 2026 were written before any model was evaluated on it.

**Results**

| Finding | Figure | Source |
|---|---|---|
| 2026 test, 1 h ahead, against the best of three naive references | 52 % / 58 % / 29 % lower error (North / Centre / South) | [notebook 03](notebooks/03_sein_prueba_2026.ipynb); [paper](paper/short-paper.pdf), "La prueba de 2026" |
| Same test, 24 h ahead | 34 % / 42 % / 12 % lower error | same |
| Does the 90 % range deliver? | Covered 91.1 / 89.6 / 91.8 % of the 2026 test at 24 h (Centre / North / South) | [`docs/app-hcd.md`](docs/app-hcd.md), iteration 4 |
| Does it keep delivering after the test? | No: from 23 Oct to 12 Nov 2026 the 80 % range covered 73.2 % (Centre) and 74.3 % (North). The app says so | [`docs/app-hcd.md`](docs/app-hcd.md), iteration 8 |

The model in that test is a Random Forest, chosen with 2025 only and left untouched.

**What did not hold**

- **Extra information barely helped.** Retraining every week changes the 1 h error by less than 1 %. Weather and
  El Niño indices change the 24 h error by at most 1.7 %, and simulated weather makes it *worse* under temperatures
  never seen ([paper](paper/short-paper.pdf), section "La prueba de 2026").
- **Three of the seven hypotheses failed,** and the paper reports which ones.
- **Stronger baselines beat the model in the first two cases.** A later reanalysis added references that carry
  yesterday's or last week's change forward. They win in two of three Tetouan zones, and in Ceuta the weekly one
  wins all five summers (2.06 % against 2.33 % MAPE). Both results are in the paper
  ([protocol](docs/protocolo-reanalisis-tb1.md)).

**Limits.** One year and one event in the test. The app serves a later combination (a fine-tuned Chronos-2 plus a
hybrid XGBoost: 71.9 MW mean error, Centre, 24 h, 2026, against 78.1 MW for the Random Forest), which was chosen
after the 2026 test, so that figure does not come from an untouched test
([notebook 04](notebooks/04_sein_modelos_fundacionales.ipynb)). The comparison with COES's own day-ahead programme
is future work. All seven limitations are listed in the [paper](paper/short-paper.pdf), section "Limitaciones y amenazas a la validez".

The paper is a course short paper in IEEE format, in Spanish, not peer-reviewed. Source and build instructions are
in [`paper/quarto/`](paper/quarto/) (the PDF is rebuilt by CI); the full technical report with the origin of every figure is
[`paper/paper.md`](paper/paper.md).

## The system

```text
COES daily report, ERA5, El Niño indices
        │
        ▼
bronze → silver → gold layers, each file with its provenance (path, sha256, date)
        │
        ▼
src/tetouan_power_forecast   ingestion, features under the information rule, models, evaluation
        │
        ▼
FastAPI backend ──► hand-written web frontend (no framework)
        │
        ▼
container image built by GitHub Actions ──► Azure Container Apps (API) + Netlify (web)
```

| Decision | Why |
|---|---|
| Every live forecast is logged before its actual exists | Since 13 Nov 2026 each row carries a label (`ex_ante_estricto`, `en_vivo` or `reconstruido`), so anything computed after the fact is never counted as live ([`experimentos/en_vivo/`](experimentos/en_vivo/README.md)) |
| The API scales to zero | On Azure Container Apps it cost about USD 0.08 in its first month, load tests included, and at low traffic it stays within the free monthly grant; the price is a cold start of about 30 s, and the web says "waking the server" meanwhile ([`despliegue/`](despliegue/README.md)) |
| Data stays out of the image | The container downloads its data package at start-up, so new data does not need a redeploy |
| Shared code lives in `src/`, with tests | The notebooks and the app run the same functions for features and evaluation |
| The interface was measured, not only reviewed | A synthetic harness (predicted attention, keystroke-level timings, axe) with thresholds set before each change: "Now" went from 78 to 44 KB, with 0 axe violations. No sessions with people yet ([`docs/auditoria/`](docs/auditoria/metodo.md)) |

About 400 tests cover the package, the experiments, the API contract and the deployment scripts. CI runs ruff and
pytest on every pull request ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

<a id="run-it-locally"></a>

**Run it locally** with [uv](https://docs.astral.sh/uv/) and Python 3.12:

```bash
git clone https://github.com/R0SEWT/curva && cd curva
uv sync --extra dev --extra app
uv run pytest -q
app/levantar.sh        # API and web at http://localhost:8080
```

Without the SEIN data layers the app answers with synthetic test data. Training the real model, the Colab notebooks
and Docker are covered in the [Spanish README](README.es.md#levantarla).

## Why Peru, why 2026

COES operates Peru's grid and needs the demand of each operating area ahead of time: 1 hour for real-time operation
and 24 hours for the next day's programme. The links between areas have limits, so a national total is not enough.

The 2026 coastal El Niño is extraordinary. Its index (ICEN) reached 3.98 in August, the highest since 1997-98, and
between March and October demand in the North grew up to 17 % over 2025
([paper](paper/short-paper.pdf), introduction; [`docs/peru/nino.md`](docs/peru/nino.md)). It is the situation in which
a forecast trained on the past can fail, and it was happening while the project was being built.

Everything runs on public data: demand by area from COES, ERA5 reanalysis through Open-Meteo, El Niño indices from
IGP and NOAA, and supply-quality records from Osinergmin. Sources and their terms of use are listed in the
[Spanish README](README.es.md#datos).

## Repository map

| Path | What is there |
|---|---|
| [`notebooks/`](notebooks/) | One notebook per CRISP-DM stage, for Tetouan and for the SEIN |
| [`src/tetouan_power_forecast/`](src/tetouan_power_forecast/) | The package shared by the notebooks and the app |
| [`app/`](app/) | FastAPI backend, web frontend and the measurement harness |
| [`experimentos/`](experimentos/) | The scripts behind the figures, including the daily live run |
| [`despliegue/`](despliegue/) | Packaging and publishing, with a smoke test |
| [`paper/`](paper/) | The short paper (Quarto) and the full technical report |
| [`docs/`](docs/) | Method, audits, data notes and product decisions |

The documentation, the notebooks and the app are in Spanish. The repository and the Python package keep the name of
the first case study, `tetouan-power-forecast`.

## License

Code under the [MIT License](LICENSE); documentation and figures under CC BY 4.0
([`LICENSE-docs.md`](LICENSE-docs.md)). The paper's rights stay with its authors, and third-party data keeps the
terms of its source. To cite Curva, use [`CITATION.cff`](CITATION.cff).

## Author

Built by [Rody Vilchez](https://rosewt.dev) ([@R0SEWT](https://github.com/R0SEWT)). Curva started as a course project
at UPC (Lima, term 2026-2). A one-page case study is at
[rosewt.dev/projects/curva](https://rosewt.dev/projects/curva/).

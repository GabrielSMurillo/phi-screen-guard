# PHI Screen Guard

AI agents that use a computer send screenshots to a model in the cloud. In a clinic, those screenshots show patients.
This project finds patient identifiers in a screenshot and masks them on the device, before the picture is sent.

**[Try the demo](https://gabrielsmurillo.github.io/phi-screen-guard/)**. It runs in your browser and downloads about 35 MB the first time.

> **All data is synthetic.** Every patient, clinic and screen is invented. This is a research demo, not a compliance
> tool: it misses some identifiers and hides some ordinary text. Do not use it with real records.

![A clinic schedule. Left of the divider the text is readable, right of it the patient data is masked](docs/demo.png)

```mermaid
flowchart LR
    A[Synthetic clinic screens<br/>HTML + Chromium] -->|exact boxes| B[Fine-tune D-FINE nano]
    A -->|text lines| R[Train a line reader]
    B --> C[ONNX, 15 + 7 MB]
    R --> C
    C --> D[Pick the threshold<br/>conformal risk control]
    D --> E[Browser demo]
    D --> F[API]
    D --> G[Playwright adapter<br/>for agents]
```

The detector proposes places. The line reader then reads each proposed line and says which part of it to mask, so a drug
name can stay readable and a mask can end where the identifier ends.

## Results

A screen leaks if any one identifier stays readable, so the share of screens with a leak matters more than mAP.

The new layouts here are a shift handover, a message thread, an access log and a transport list. They were written before
the current line reader was trained and measured once, at the end.

| First 100 screens of each test, same screens for both | Guard | OCR + Presidio |
|---|---|---|
| **New layouts** | | |
| Identifiers hidden | **99.8%** | 75.7% |
| Screens with a leak | **2%** | 59% |
| Other text hidden by mistake | **10.9%** | 18.6% |
| Buttons hidden by mistake | 2.5% | **0%** |
| **Layouts seen in training** | | |
| Identifiers hidden | **99.95%** | 81.1% |
| Screens with a leak | **1%** | 96% |
| Other text hidden by mistake | **4.2%** | 16.0% |
| Buttons hidden by mistake | **2.4%** | 4.2% |
| **Time per screen, Apple M5 CPU** | **0.2 to 0.3 s** | 1.0 to 1.6 s |

### Versions

Version 2 was the detector alone. Version 3 added the line reader. Version 4 trained the reader on 3,500 more screens with
names inside sentences, and it reads further to each side of a proposal.

| All screens of each test | Leak: v2 | v3 | v4 | Other text hidden: v2 | v3 | v4 |
|---|---|---|---|---|---|---|
| **New layouts, measured once** | 5.0% | 35.8% | **3.0%** | 80.5% | 12.5% | **12.0%** |
| Used before: caller, vaccines, consent, search | 7.0% | 4.5% | **3.8%** | 69.5% | **25.1%** | 27.6% |
| Used before: ward board, timeline, referral | 3.3% | 13.1% | **1.9%** | 70.9% | **20.1%** | 24.2% |
| Development layouts | 12.8% | 6.0% | **5.5%** | 71.5% | **9.1%** | 10.9% |
| Layouts seen in training | 2.2% | 0.8% | **0.5%** | 21.2% | **2.8%** | 4.8% |

**What this shows**

- **An agent can read most of the screen**, also on layouts the model never saw, and fewer screens leak than in version 2.
- **Version 3 failed on patient names inside sentences**, such as "Spoke with ...". It took them for ordinary text, and
  35.8% of the new screens leaked. More sentences in the training data fixed most of it.
- **Only the first row is a clean test.** The failures of version 3 on the ward board, timeline and referral screens were the
  reason for the new training data, and the settings were chosen on the development layouts.
- **Many masks still touch ordinary text.** A text counts as hidden when more than half of it is masked. On the first 100
  new screens, 41% of the ordinary texts have at least a tenth of their width masked, often the start of a clinician name (version 2: 81%).
- **Buttons got worse on some screens.** On the ward board, timeline and referral screens, 27.6% of the buttons are partly
  masked, against 10.2% in version 2.
- **The comparison favors the guard.** Its training screens share themes, fonts, name lists and number formats with every
  test. Presidio ran with default settings plus patterns for these record numbers.
- **The leak limit is a promise only for familiar screens.** The threshold was set so that at most 0.65% of identifiers leak
  on average. Every test here stayed inside it (0.3% on the new layouts), but other screens may not.
- **It is slower than version 2**, which needed 0.06 s per screen. In the browser it takes about 1 to 2 seconds.

mAP on the new layouts is lower than in version 2 (0.46 against 0.64). It scores whole boxes, and the reader gives parts of
lines that can be split or joined, so it does not say much about what stays readable.

Version 1 trained on eight fixed layouts and learned where identifiers usually sit instead of what they look like. Version 2
added 6,000 screens built from random blocks, where any place can hold a patient name, a drug or a price.

The clinic names in the generator and the demo were changed after these measurements, to plainly invented ones. The model
and the settings are the same, and the numbers were not measured again.

All numbers: [version 4](docs/results.json), [version 3](docs/results-v3.json), [version 2](docs/results-v2.json), [version 1](docs/results-v1.json).

## What counts as an identifier

Names, dates, contacts, addresses and record numbers of the patient and relatives, after the HIPAA Safe Harbor list.
Clinician names, clinic phones, drugs and conditions such as "Bell palsy" are there on purpose and should stay readable.
Not covered: faces, signatures, barcodes, ages over 89, and languages other than English.

## Use it

```bash
uv sync
uv run phi-guard screen.png masked.png
uv run uvicorn phi_screen_guard.api:app     # POST /redact with a file
```

```python
from phi_screen_guard.agent import safe_screenshot
from phi_screen_guard.guard import Guard

shot = safe_screenshot(page, Guard())  # `page` is a Playwright page
```

Masks are solid, because a blur can be undone. Coordinates stay the same, so the agent can click on what it sees. If the
check fails, the API and the adapter return an error and no image.

The guard makes no network calls. ONNX Runtime sends usage events to Microsoft by default, so this package turns that off.
If your program imports `onnxruntime` before this package, set `ORT_DISABLE_TELEMETRY=1` yourself.

The demo in `web/` runs the model in the browser. Its security policy blocks requests to other sites.

```bash
cd web && npm ci && npm run build && npm test
```

## Train it again

About 2 minutes for the data and 105 for the four training runs on an Apple M5 with 16 GB.

```bash
uv sync --all-groups && uv run playwright install chromium
uv run python -m phi_screen_guard.synth.render
uv run python training/train.py --epochs 3
uv run python training/train.py --splits train train_mixed --start runs/nano --out runs/nano2 --epochs 1.5
uv run python training/train_reader.py --screens 6000 2500 0
uv run python training/train_reader.py --start runs/reader --out runs/reader2 --steps 5500 --lr 1.5e-3
uv run python training/export.py
uv run python training/evaluate.py --baseline 100
```

## Choices

- **D-FINE nano, not YOLO26.** D-FINE is Apache-2.0. YOLO26 is AGPL-3.0, which is a problem for closed products.
- **A line reader, not a larger detector.** D-FINE small would be 41 MB and take twice the time of nano. It was not trained,
  so its accuracy is unknown. The reader adds 7 MB and trains in about an hour.
- **No OCR.** The reader does not write down the text, it only marks the part to hide. Here that is about 5 times faster.
- **Synthetic screens.** The browser gives the exact box of each identifier, and no real record is needed.
- **Related work.** [WebPII](https://arxiv.org/abs/2603.17357) measures the same problem on shopping sites.

MIT license. The base model is [D-FINE](https://huggingface.co/ustc-community/dfine-nano-coco), Apache-2.0.

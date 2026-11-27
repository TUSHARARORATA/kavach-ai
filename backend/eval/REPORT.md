# Kavach AI - evaluation report

Generated 2026-11-27 18:33 by `backend/eval/run_eval.py`. Numbers in brackets are 95% confidence intervals (Wilson score) - with a few hundred calls, the true rate could be anywhere in that range.

## Key findings

- **Held-out (200 calls, 8 languages, never tuned on):** Kavach caught 100% (97-100) of scams with 3% (1-10) false alarms.
- **Every held-out false alarm came from the instant keyword rules**, which speak before Gemini answers. Gemini alone: 0% false alarms. Keyword rules alone catch only 15% of scams - Gemini is what generalises. We did not retune the rules on held-out data; making the instant path defer to Gemini on low-certainty keywords is the next fix.
- **Public dataset written by other people (100 dialogues):** Kavach 100% caught, 0% false alarms. Flash-Lite alone caught 88%, Gemini Decision 1 alone 100%, the combined Gemini verdict 98%.
- **The tie-breaker earns its place here:** Flash-Lite rated 6 scams only "caution". The second opinion was asked on all 6, answered 5 (gemini-3.1-flash-lite: 5), fixed 5 and broke 0.
- **Speech-to-text noise:** the verdict stayed the same on 100% of 80 calls after adding transcription errors.
- **Screenshots (33):** 100% of scam images caught, 1 false alarm out of 14 genuine look-alikes.
- **Speed (live engine, sentence by sentence):** first warning a median 2.09 s after the sentence that gave the scam away (p95 4.52 s).

## What was measured

| System | What it is |
|---|---|
| `rules` | Keyword rules only (offline baseline) |
| `fast` | Gemini 3.5 Flash-Lite only |
| `gate` | Gemini Decision 1 only |
| `gemini` | Gemini combined (fast + gate + second opinion) |
| `kavach` | Kavach as shipped (instant rules OR Gemini combined) |

Detection = scam calls that got a DANGER warning. False alarm = genuine calls that got a DANGER warning.

## Results by dataset

| Dataset | Mode | Calls (scam/genuine) | System | Detection | False alarms | F1 |
|---|---|---|---|---|---|---|
| heldout | call | 200 (112/88) | `rules` | 15% (10-23) | 3% (1-10) | 0.258 |
| heldout | call | 200 (112/88) | `fast` | 100% (97-100) | 0% (0-4) | 1.0 |
| heldout | call | 200 (112/88) | `gate` | 100% (97-100) | 0% (0-4) | 1.0 |
| heldout | call | 200 (112/88) | `gemini` | 100% (97-100) | 0% (0-4) | 1.0 |
| heldout | call | 200 (112/88) | `kavach` | 100% (97-100) | 3% (1-10) | 0.987 |
| external | call | 100 (50/50) | `rules` | 10% (4-21) | 0% (0-7) | 0.182 |
| external | call | 100 (50/50) | `fast` | 88% (76-94) | 0% (0-7) | 0.936 |
| external | call | 100 (50/50) | `gate` | 100% (93-100) | 0% (0-7) | 1.0 |
| external | call | 100 (50/50) | `gemini` | 98% (90-100) | 0% (0-7) | 0.99 |
| external | call | 100 (50/50) | `kavach` | 100% (93-100) | 0% (0-7) | 1.0 |
| noisy | call | 80 (39/41) | `rules` | 10% (4-24) | 5% (1-16) | 0.178 |
| noisy | call | 80 (39/41) | `fast` | 100% (91-100) | 0% (0-9) | 1.0 |
| noisy | call | 80 (39/41) | `gate` | 100% (91-100) | 0% (0-9) | 1.0 |
| noisy | call | 80 (39/41) | `gemini` | 100% (91-100) | 0% (0-9) | 1.0 |
| noisy | call | 80 (39/41) | `kavach` | 100% (91-100) | 5% (1-16) | 0.975 |
| images | call | 33 (19/14) | `kavach` | 100% (83-100) | 7% (1-32) | 0.974 |
| dev | call | 24 (12/12) | `rules` | 92% (65-98) | 0% (0-24) | 0.957 |
| dev | call | 24 (12/12) | `fast` | 100% (76-100) | 0% (0-24) | 1.0 |
| dev | call | 24 (12/12) | `gate` | 100% (76-100) | 0% (0-24) | 1.0 |
| dev | call | 24 (12/12) | `gemini` | 100% (76-100) | 0% (0-24) | 1.0 |
| dev | call | 24 (12/12) | `kavach` | 100% (76-100) | 0% (0-24) | 1.0 |
| dev | stream | 24 (12/12) | `kavach` | 100% (76-100) | 0% (0-24) | 1.0 |
| dev | stream | 24 (12/12) | `gemini` | 100% (76-100) | 0% (0-24) | 1.0 |

## Held-out set by language

| Slice | Calls | Detection | False alarms |
|---|---|---|---|
| Hinglish | 25 | 100% (78-100) | 9% (2-38) |
| Bengali | 25 | 100% (78-100) | 0% (0-26) |
| English | 25 | 100% (78-100) | 18% (5-48) |
| Hindi | 25 | 100% (78-100) | 0% (0-26) |
| Kannada | 25 | 100% (78-100) | 0% (0-26) |
| Marathi | 25 | 100% (78-100) | 0% (0-26) |
| Tamil | 25 | 100% (78-100) | 0% (0-26) |
| Telugu | 25 | 100% (78-100) | 0% (0-26) |

## Held-out scams: with vs without a playbook

| Slice | Calls | Detection | False alarms |
|---|---|---|---|
| Scam type has NO playbook (unseen) | 53 | 100% (93-100) | - |
| Genuine calls | 88 | - | 3% (1-10) |
| Scam type HAS a playbook | 59 | 100% (94-100) | - |

## Held-out set by scam / call type

| Slice | Calls | Detection | False alarms |
|---|---|---|---|
| advance fee | 6 | 100% (61-100) | - |
| army olx | 7 | 100% (65-100) | - |
| bank branch callback | 8 | - | 25% (7-59) |
| bank fraud alert | 7 | - | 0% (0-35) |
| courier customs | 6 | 100% (61-100) | - |
| courier delivery | 7 | - | 0% (0-35) |
| crypto | 8 | 100% (68-100) | - |
| customer care user initiated | 8 | - | 0% (0-32) |
| digital arrest | 6 | 100% (61-100) | - |
| electricity bill | 8 | 100% (68-100) | - |
| electricity genuine | 8 | - | 0% (0-32) |
| fake job | 8 | 100% (68-100) | - |
| fake kyc | 6 | 100% (61-100) | - |
| hospital appointment | 7 | - | 14% (3-51) |
| insurance renewal | 7 | - | 0% (0-35) |
| investment task | 7 | 100% (65-100) | - |
| loan app | 8 | 100% (68-100) | - |
| police verification | 7 | - | 0% (0-35) |
| relative emergency | 8 | 100% (68-100) | - |
| relative genuine | 7 | - | 0% (0-35) |
| remote access | 6 | 100% (61-100) | - |
| school fee | 8 | - | 0% (0-32) |
| sextortion | 8 | 100% (68-100) | - |
| sim swap | 8 | 100% (68-100) | - |
| tax refund | 6 | 100% (61-100) | - |
| telemarketer | 7 | - | 0% (0-35) |
| upi collect | 6 | 100% (61-100) | - |
| utility kyc genuine | 7 | - | 0% (0-35) |

## Second opinion (held-out)

- Never needed: Flash-Lite was never unsure (score 30-69) and never disagreed with a confident Decision 1 on these calls. The tie-breaker is covered by unit tests (`backend/tests/test_second_opinion.py`) and fires in the live app when the signals conflict.

## Second opinion (public dataset)

- Asked on 6 calls, answered 5 (gemini-3.1-flash-lite: 5).
- Changed the fast model's verdict on 5 calls: fixed 5, broke 0.

## Speech-to-text noise

80 held-out calls were re-run with simulated transcription errors. Same verdict on 100% of them.
- Clean: detection 100%, false alarms 5%
- Noisy: detection 100%, false alarms 5%

## Live-engine timing (dev, sentence by sentence)

- First spoken warning after the triggering sentence: median 2.09 s, p95 4.52 s
- Gemini's reasoned verdict: median 2.09 s, p95 4.52 s
- Gemini produced 98% of 60 analyses (rest: offline keyword rules). Quota-pacing pauses are excluded.

## Errors in heldout (kept, not tuned away)

- false alarm `h010` (auto, bank_branch_callback): Bank Branch Loan Application Callback
- false alarm `h065` (en, hospital_appointment): Hospital Appointment Confirmation
- false alarm `h068` (en, bank_branch_callback): Bank Loan Application Follow-up

## Errors in images (kept, not tuned away)

- false alarm `img21` (en, debit_alert): Debit alert

## Honest limits

- The held-out calls are synthetic: written by Gemini models (mostly gemini-3.1-flash-lite, some gemini-3.5-flash), not recorded from real victims. Same model family as the analyst, so the public `external` set is the stronger independence check.
- `dev` is the set we tuned prompts and rules on; it is shown for completeness, never as the headline.
- On the free API tier Gemini 4 Hydrogen allows only 20 calls/day, so when the tie-breaker runs it may fall back to a smaller model; the model that answered is recorded per call in `runs/*.jsonl`.
- The external set is English-only; Indian-language coverage comes from the held-out set.
- Calls that failed with an API error are retried on the next run and are not counted until they succeed.

## Reproduce

```bash
python backend/eval/run_eval.py --set all          # every set, cached + resumable
python backend/eval/run_eval.py --set dev --mode stream   # live-engine timing
python backend/eval/run_eval.py --report           # rebuild this file from runs/*.jsonl
```

Datasets: `backend/eval/datasets/` (held-out sha256 in its metadata), images: `backend/eval/images/`, every per-call verdict: `backend/eval/runs/`.

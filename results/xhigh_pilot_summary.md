| Model | Harness | Episodes | Success | 95% CI | Wall s | Time to success s | TTFA s | Steps | Calls | Input tok | Output tok | Cost $ | $ per success | Arm moving |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6-astra | codex | 10 | 80% | 49–94% | 71.3 | 51.3 | 9.8 | 451 | 12.0 | 214753 | 4071 | 0.614 | 0.767 | 32% |
| gpt-6-astra | live | 10 | 50% | 24–76% | 128.5 | 71.7 | 8.5 | 624 | 9.4 | 15663 | 8034 | 0.558 | 1.117 | 24% |
| gpt-6-astra | sync | 10 | 70% | 40–89% | 102.0 | 59.6 | 8.2 | 552 | 6.8 | 10542 | 5778 | 0.393 | 0.562 | 27% |
| opus-5.5 | claude-code | 10 | 90% | 60–98% | 217.8 | 170.6 | 28.3 | 480 | 21.3 | 686081 | 379 | 0.621 | 0.690 | 11% |
| opus-5.5 | live | 10 | 60% | 31–83% | 362.6 | 124.3 | 33.3 | 522 | 7.3 | 17285 | 33420 | 0.738 | 1.229 | 7% |
| opus-5.5 | sync | 10 | 70% | 40–89% | 251.1 | 120.4 | 44.9 | 441 | 5.4 | 11442 | 22061 | 0.487 | 0.696 | 9% |

| Model | Pair | Both solved | Median time ratio | Mean time A s | Mean time B s |
|---|---|---|---|---|---|
| gpt-6-astra | codex / live | 4 | 0.74× | 46.9 | 68.2 |
| gpt-6-astra | codex / sync | 6 | 0.85× | 49.1 | 57.1 |
| gpt-6-astra | live / sync | 5 | 1.15× | 71.7 | 56.0 |
| opus-5.5 | claude-code / live | 6 | 1.12× | 124.3 | 124.3 |
| opus-5.5 | claude-code / sync | 7 | 1.34× | 117.0 | 120.4 |
| opus-5.5 | live / sync | 6 | 1.26× | 124.3 | 130.5 |

| Task | gpt-6-astra codex | gpt-6-astra live | gpt-6-astra sync | opus-5.5 claude-code | opus-5.5 live | opus-5.5 sync |
|---|---|---|---|---|---|---|
| 0: put both the alphabet soup and the tomato sauce in the basket | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 1: put both the cream cheese box and the butter in the basket | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | 1/1 |
| 2: turn on the stove and put the moka pot on it | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 3: put the black bowl in the bottom drawer of the cabinet and close it | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| 4: put the white mug on the left plate and put the yellow and white mug on the right plate | 1/1 | 0/1 | 1/1 | 1/1 | 0/1 | 1/1 |
| 5: pick up the book and place it in the back compartment of the caddy | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 6: put the white mug on the plate and put the chocolate pudding to the right of the plate | 0/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 7: put both the alphabet soup and the cream cheese box in the basket | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 | 1/1 |
| 8: put both moka pots on the stove | 1/1 | 0/1 | 1/1 | 1/1 | 0/1 | 0/1 |
| 9: put the yellow and white mug in the microwave and close it | 1/1 | 0/1 | 0/1 | 1/1 | 0/1 | 0/1 |

Exit reasons: {
 "opus-5.5/live": {
  "model_finished": 1,
  "environment_ended": 7,
  "time_limit": 2
 },
 "opus-5.5/claude-code": {
  "environment_ended": 10
 },
 "gpt-6-astra/codex": {
  "environment_ended": 9,
  "model_finished": 1
 },
 "gpt-6-astra/live": {
  "model_finished": 1,
  "environment_ended": 9
 },
 "gpt-6-astra/sync": {
  "environment_ended": 10
 },
 "opus-5.5/sync": {
  "environment_ended": 8,
  "time_limit": 1,
  "model_finished": 1
 }
}

| Model | Harness | Episodes | Success | 95% CI | Wall s | Time to success s | TTFA s | Steps | Calls | Input tok | Output tok | Cost $ | $ per success | Arm moving |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gpt-6.1-sol | miniswe v1 | 50 | 66% | 52–78% | 50.0 | 39.3 | 2.9 | 592 | 7.8 | 31727 | 1257 | 0.027 | 0.040 | 59% |
| gpt-6.1-sol | live v1 | 50 | 42% | 29–56% | 62.3 | 33.5 | 2.5 | 745 | 14.9 | 17993 | 1944 | 0.055 | 0.131 | 60% |
| gpt-6.1-sol | live v2 | 50 | 48% | 35–61% | 59.7 | 33.1 | 2.4 | 722 | 13.4 | 22708 | 1966 | 0.063 | 0.132 | 61% |
| gpt-6.1-sol | live v3 | 50 | 60% | 46–72% | 53.3 | 32.9 | 2.5 | 644 | 9.4 | 15146 | 1567 | 0.044 | 0.073 | 60% |
| gpt-6.1-sol | sync v1 | 50 | 42% | 29–56% | 63.2 | 36.7 | 2.3 | 764 | 9.0 | 10368 | 1700 | 0.037 | 0.089 | 60% |
| gpt-6.1-sol | sync v2 | 50 | 68% | 54–79% | 49.4 | 35.0 | 2.3 | 599 | 6.8 | 10313 | 1308 | 0.032 | 0.047 | 61% |
| opus-5.5 | miniswe v1 | 50 | 68% | 54–79% | 82.8 | 56.1 | 6.9 | 527 | 8.2 | 49925 | 3994 | 0.280 | 0.411 | 32% |
| opus-5.5 | live v1 | 50 | 30% | 19–44% | 84.6 | 34.2 | 5.5 | 726 | 13.2 | 21371 | 6245 | 0.210 | 0.701 | 43% |
| opus-5.5 | live v2 | 50 | 60% | 46–72% | 59.3 | 32.4 | 5.6 | 564 | 10.0 | 23995 | 4283 | 0.182 | 0.303 | 48% |
| opus-5.5 | live v3 | 50 | 62% | 48–74% | 68.5 | 40.9 | 5.8 | 553 | 8.3 | 19232 | 3806 | 0.153 | 0.247 | 40% |
| opus-5.5 | sync v1 | 50 | 56% | 42–69% | 76.3 | 42.3 | 5.7 | 600 | 7.5 | 11233 | 3822 | 0.121 | 0.217 | 39% |
| opus-5.5 | sync v2 | 50 | 66% | 52–78% | 66.9 | 47.2 | 5.7 | 544 | 6.4 | 13634 | 3261 | 0.120 | 0.181 | 41% |

| Model | Pair | Both solved | Median time ratio | Mean time A s | Mean time B s |
|---|---|---|---|---|---|
| gpt-6.1-sol | miniswe v1 / live v1 | 19 | 1.02× | 30.9 | 33.8 |
| gpt-6.1-sol | miniswe v1 / live v2 | 21 | 1.02× | 32.7 | 33.1 |
| gpt-6.1-sol | miniswe v1 / live v3 | 26 | 1.09× | 32.6 | 32.1 |
| gpt-6.1-sol | miniswe v1 / sync v1 | 19 | 0.82× | 30.1 | 37.9 |
| gpt-6.1-sol | miniswe v1 / sync v2 | 30 | 1.06× | 36.6 | 34.9 |
| gpt-6.1-sol | live v1 / live v2 | 20 | 1.11× | 32.3 | 30.4 |
| gpt-6.1-sol | live v1 / live v3 | 21 | 1.03× | 33.5 | 30.6 |
| gpt-6.1-sol | live v1 / sync v1 | 19 | 0.97× | 32.9 | 35.1 |
| gpt-6.1-sol | live v1 / sync v2 | 21 | 1.02× | 33.5 | 30.2 |
| gpt-6.1-sol | live v2 / live v3 | 22 | 0.96× | 32.8 | 32.7 |
| gpt-6.1-sol | live v2 / sync v1 | 19 | 0.87× | 31.0 | 35.1 |
| gpt-6.1-sol | live v2 / sync v2 | 24 | 0.99× | 33.1 | 32.3 |
| gpt-6.1-sol | live v3 / sync v1 | 20 | 0.92× | 30.4 | 35.8 |
| gpt-6.1-sol | live v3 / sync v2 | 28 | 0.97× | 31.4 | 32.0 |
| gpt-6.1-sol | sync v1 / sync v2 | 21 | 1.13× | 36.7 | 30.1 |
| opus-5.5 | miniswe v1 / live v1 | 14 | 1.65× | 49.7 | 35.0 |
| opus-5.5 | miniswe v1 / live v2 | 27 | 1.90× | 51.9 | 30.2 |
| opus-5.5 | miniswe v1 / live v3 | 27 | 1.55× | 55.9 | 37.1 |
| opus-5.5 | miniswe v1 / sync v1 | 26 | 1.34× | 53.1 | 42.4 |
| opus-5.5 | miniswe v1 / sync v2 | 30 | 1.33× | 54.7 | 45.5 |
| opus-5.5 | live v1 / live v2 | 14 | 1.34× | 33.4 | 23.9 |
| opus-5.5 | live v1 / live v3 | 14 | 1.11× | 33.9 | 26.7 |
| opus-5.5 | live v1 / sync v1 | 15 | 0.88× | 34.2 | 35.0 |
| opus-5.5 | live v1 / sync v2 | 15 | 0.98× | 34.2 | 37.7 |
| opus-5.5 | live v2 / live v3 | 23 | 0.84× | 27.4 | 30.3 |
| opus-5.5 | live v2 / sync v1 | 25 | 0.76× | 28.0 | 39.8 |
| opus-5.5 | live v2 / sync v2 | 28 | 0.65× | 29.7 | 44.1 |
| opus-5.5 | live v3 / sync v1 | 23 | 0.90× | 33.9 | 36.8 |
| opus-5.5 | live v3 / sync v2 | 28 | 0.89× | 36.8 | 43.4 |
| opus-5.5 | sync v1 / sync v2 | 27 | 0.90× | 39.9 | 44.6 |

| Task | gpt-6.1-sol miniswe v1 | gpt-6.1-sol live v1 | gpt-6.1-sol live v2 | gpt-6.1-sol live v3 | gpt-6.1-sol sync v1 | gpt-6.1-sol sync v2 | opus-5.5 miniswe v1 | opus-5.5 live v1 | opus-5.5 live v2 | opus-5.5 live v3 | opus-5.5 sync v1 | opus-5.5 sync v2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0: put both the alphabet soup and the tomato sauce in the basket | 3/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| 1: put both the cream cheese box and the butter in the basket | 5/5 | 5/5 | 5/5 | 5/5 | 4/5 | 5/5 | 5/5 | 1/5 | 4/5 | 3/5 | 5/5 | 5/5 |
| 2: turn on the stove and put the moka pot on it | 5/5 | 3/5 | 4/5 | 4/5 | 2/5 | 5/5 | 3/5 | 0/5 | 2/5 | 3/5 | 2/5 | 3/5 |
| 3: put the black bowl in the bottom drawer of the cabinet and close it | 1/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 1/5 | 1/5 | 0/5 | 0/5 |
| 4: put the white mug on the left plate and put the yellow and white mug on the right plate | 5/5 | 0/5 | 0/5 | 1/5 | 1/5 | 3/5 | 5/5 | 2/5 | 5/5 | 4/5 | 3/5 | 5/5 |
| 5: pick up the book and place it in the back compartment of the caddy | 5/5 | 1/5 | 2/5 | 4/5 | 2/5 | 5/5 | 5/5 | 2/5 | 4/5 | 4/5 | 3/5 | 5/5 |
| 6: put the white mug on the plate and put the chocolate pudding to the right of the plate | 4/5 | 2/5 | 3/5 | 5/5 | 2/5 | 5/5 | 4/5 | 1/5 | 4/5 | 5/5 | 5/5 | 5/5 |
| 7: put both the alphabet soup and the cream cheese box in the basket | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 4/5 | 4/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| 8: put both moka pots on the stove | 0/5 | 0/5 | 0/5 | 1/5 | 0/5 | 1/5 | 3/5 | 0/5 | 0/5 | 1/5 | 0/5 | 0/5 |
| 9: put the yellow and white mug in the microwave and close it | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 |

Exit reasons: {
 "gpt-6.1-sol/miniswe v1": {
  "environment_ended": 44,
  "Submitted": 6
 },
 "gpt-6.1-sol/live v1": {
  "model_finished": 3,
  "environment_ended": 47
 },
 "gpt-6.1-sol/sync v1": {
  "environment_ended": 49,
  "model_finished": 1
 },
 "opus-5.5/miniswe v1": {
  "environment_ended": 46,
  "Submitted": 3,
  "RepeatedFormatError": 1
 },
 "opus-5.5/live v1": {
  "environment_ended": 42,
  "model_finished": 7,
  "time_limit": 1
 },
 "opus-5.5/sync v1": {
  "environment_ended": 43,
  "model_finished": 7
 },
 "opus-5.5/live v2": {
  "environment_ended": 46,
  "model_finished": 4
 },
 "gpt-6.1-sol/live v2": {
  "environment_ended": 48,
  "model_finished": 2
 },
 "gpt-6.1-sol/sync v2": {
  "environment_ended": 48,
  "model_finished": 2
 },
 "opus-5.5/sync v2": {
  "environment_ended": 43,
  "model_finished": 7
 },
 "opus-5.5/live v3": {
  "environment_ended": 45,
  "model_finished": 5
 },
 "gpt-6.1-sol/live v3": {
  "environment_ended": 48,
  "model_finished": 2
 }
}

# Memory written by the models themselves

`stream-astra.md` and `stream-opus.md` are the ones to look at: written during the T-40 test itself with `bench/stream.sh`. The file started empty; after each wave of four episodes the model reviewed them, told whether the benchmark counted each a success, and rewrote the file. What is here is the state after the last wave.

The other files are from an earlier protocol that is no longer used, in which memory was learned on separate practice episodes and then frozen for the test:

Each of those holds what one model wrote down after its own development episodes (LIBERO-Goal and LIBERO-Spatial, 20 episodes a round) with `python -m bench.reflect`. The reviewer saw the task, the robot's description, its own replies with their results, the camera images of six turns, and whether the benchmark counted the episode a success. Nothing else.

- `astra-r1.md`, `astra-r2.md`: GPT-6 Astra, rounds 1 and 2. `opus-r1.md`: Opus 5.5, round 1.
- `*.notes.md`: the lessons per episode, before they were merged into rules.

They were written while the scoring hint still said "within 3 cm" for every kind of destination, which is wrong for containers and regions; the hint has since been corrected.

`lessons/` in the repository root is older: those rules were written when the robot's description still carried tips that had been worked out from simulator state, so they are kept only for the record.

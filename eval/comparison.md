# Retriever Comparison

3 retrievers x 10 questions x 5 hits each. Auto-scored hit@5.

## Summary

| Retriever | Hit rate | p50 latency | Max latency |
|---|---|---|---|
| **basic** | 9/10 (90%) | 36.5 ms | 2723.9 ms |
| **graph** | 9/10 (90%) | 32.5 ms | 2317.8 ms |
| **template** | 7/10 (70%) | 1.4 ms | 2.2 ms |

## Per-question hit map

| qid | category | question | basic | graph | template |
|---|---|---|---|---|---|
| q1 | lookup | What is The Matrix about? | ✅ | ✅ | ❌ |
| q2 | lookup | Who directed Inception? | ✅ | ✅ | ✅ |
| q3 | 1-hop | Who are the main actors in The Matrix? | ✅ | ✅ | ✅ |
| q4 | 2-hop | What other movies feature actors who appeared in The Matrix? | ❌ | ❌ | ✅ |
| q5 | semantic | Which movies explore artificial intelligence and consciousne | ✅ | ✅ | ❌ |
| q6 | semantic | Recommend a movie about dreams or memory. | ✅ | ✅ | ❌ |
| q7 | aggregation | How many sci-fi movies are in the dataset? | ✅ | ✅ | ✅ |
| q8 | multi-hop-semantic | Which director made the most movies about non-linear time or | ✅ | ✅ | ✅ |
| q9 | comparison | Compare Inception and Interstellar. | ✅ | ✅ | ✅ |
| q10 | filter+aggregation | What is the average rating of Christopher Nolan's films in t | ✅ | ✅ | ✅ |

## Per-question top-1 hit by retriever

### q1 — What is The Matrix about?
_expected: `['matrix']`_  

- **basic**: `The Matrix Reloaded` (score 0.5976, 2723.9 ms, hit=True)
- **graph**: `Carrie-Anne Moss` (score 1.3959, 2317.8 ms, hit=True)
- **template**: _(no result)_

### q2 — Who directed Inception?
_expected: `['nolan', 'inception']`_  

- **basic**: `Christopher Nolan` (score 0.4872, 35.7 ms, hit=True)
- **graph**: `Christopher Nolan` (score 0.9614, 32.6 ms, hit=True)
- **template**: `Christopher Nolan` (score 1.0, 1.9 ms, hit=True)

### q3 — Who are the main actors in The Matrix?
_expected: `['keanu', 'carrie_anne', 'laurence']`_  

- **basic**: `Carrie-Anne Moss` (score 0.5637, 37.8 ms, hit=True)
- **graph**: `The Matrix Reloaded` (score 1.6573, 32.3 ms, hit=True)
- **template**: `Laurence Fishburne` (score 1.0, 1.5 ms, hit=True)

### q4 — What other movies feature actors who appeared in The Matrix?
_expected: `['john_wick']`_  

- **basic**: `Carrie-Anne Moss` (score 0.614, 37.4 ms, hit=False)
- **graph**: `Carrie-Anne Moss` (score 1.5685, 34.0 ms, hit=False)
- **template**: `The Matrix Reloaded` (score 1.0, 2.2 ms, hit=True)

### q5 — Which movies explore artificial intelligence and consciousness?
_expected: `['matrix', 'her', 'ex_machina']`_  

- **basic**: `Ex Machina` (score 0.4053, 34.4 ms, hit=True)
- **graph**: `Ex Machina` (score 0.6872, 31.6 ms, hit=True)
- **template**: _(no result)_

### q6 — Recommend a movie about dreams or memory.
_expected: `['inception', 'memento']`_  

- **basic**: `Memento` (score 0.3928, 26.0 ms, hit=True)
- **graph**: `Christopher Nolan` (score 0.8427, 19.8 ms, hit=True)
- **template**: _(no result)_

### q7 — How many sci-fi movies are in the dataset?
_expected: `[]`_  

- **basic**: `The Wachowskis` (score 0.3568, 46.0 ms, hit=True)
- **graph**: `The Wachowskis` (score 0.8681, 36.1 ms, hit=True)
- **template**: `count_sci-fi` (score 1.0, 1.2 ms, hit=True)

### q8 — Which director made the most movies about non-linear time or memory?
_expected: `['nolan']`_  

- **basic**: `Christopher Nolan` (score 0.5488, 38.7 ms, hit=True)
- **graph**: `Christopher Nolan` (score 1.3672, 32.6 ms, hit=True)
- **template**: `Christopher Nolan` (score 1.0, 1.7 ms, hit=True)

### q9 — Compare Inception and Interstellar.
_expected: `['inception', 'interstellar']`_  

- **basic**: `Interstellar` (score 0.5445, 26.8 ms, hit=True)
- **graph**: `Christopher Nolan` (score 1.0586, 20.0 ms, hit=True)
- **template**: `Inception` (score 1.0, 1.4 ms, hit=True)

### q10 — What is the average rating of Christopher Nolan's films in the dataset?
_expected: `['nolan']`_  

- **basic**: `Christopher Nolan` (score 0.5588, 34.4 ms, hit=True)
- **graph**: `Christopher Nolan` (score 0.9952, 32.2 ms, hit=True)
- **template**: `Christopher Nolan` (score 1.0, 1.6 ms, hit=True)

## Which retriever wins which question

| qid | category | winner | notes |
|---|---|---|---|
| q1 | lookup | basic, graph |  |
| q2 | lookup | all | all three retrieved a relevant doc |
| q3 | 1-hop | all | all three retrieved a relevant doc |
| q4 | 2-hop | template |  |
| q5 | semantic | basic, graph |  |
| q6 | semantic | basic, graph |  |
| q7 | aggregation | all | all three retrieved a relevant doc |
| q8 | multi-hop-semantic | all | all three retrieved a relevant doc |
| q9 | comparison | all | all three retrieved a relevant doc |
| q10 | filter+aggregation | all | all three retrieved a relevant doc |
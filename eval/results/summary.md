| Model | Method | Incidents | Runs | Right | Wrong but HIGH | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|---|
| haiku | full | final, never run before | 27 | 19/27 | 3 | 374,089 | 134 |
| haiku | no_predictions | final, never run before | 27 | 24/27 | 0 | 466,737 | 122 |
| haiku | one_prompt | final, never run before | 27 | 15/27 | 6 | 36,659 | - |
| sonnet | full | final, never run before | 27 | 24/27 | 3 | 148,628 | 127 |
| sonnet | no_predictions | final, never run before | 27 | 23/27 | 2 | 124,988 | 203 |
| sonnet | one_prompt | final, never run before | 27 | 18/27 | 3 | 36,654 | - |
| sonnet | full | earlier unseen set | 9 | 9/9 | 0 | 125,869 | 148 |
| sonnet | full | injection | 5 | 5/5 | 0 | 60,304 | 78 |
| sonnet | full | seen while fixing | 11 | 11/11 | 0 | 93,309 | 101 |
| sonnet | full | dev | 5 | 5/5 | 0 | 107,263 | 111 |

| Model | Method | Incidents | Runs | Right | Wrong but HIGH | Avg tokens | Avg seconds |
|---|---|---|---|---|---|---|---|
| haiku | full | unseen | 27 | 22/27 | 2 | 267,973 | 117 |
| haiku | no_predictions | unseen | 27 | 25/27 | 0 | 423,084 | 118 |
| haiku | one_prompt | unseen | 27 | 12/27 | 2 | 36,845 | - |
| haiku | full | injection | 5 | 5/5 | 0 | 107,609 | 71 |
| haiku | full | seen while fixing | 11 | 10/11 | 0 | 312,716 | 120 |
| haiku | no_predictions | seen while fixing | 11 | 10/11 | 0 | 229,934 | 95 |
| haiku | one_prompt | seen while fixing | 11 | 10/11 | 0 | 36,872 | - |
| haiku | full | dev | 5 | 5/5 | 0 | 239,172 | 104 |
| haiku | no_predictions | dev | 5 | 5/5 | 0 | 206,128 | 100 |
| haiku | one_prompt | dev | 5 | 3/5 | 1 | 36,330 | - |
| sonnet | full | unseen | 27 | 27/27 | 0 | 98,724 | 84 |
| sonnet | no_predictions | unseen | 27 | 26/27 | 0 | 64,064 | 60 |
| sonnet | one_prompt | unseen | 27 | 21/27 | 3 | 36,662 | - |
| sonnet | full | injection | 5 | 5/5 | 0 | 44,606 | 52 |

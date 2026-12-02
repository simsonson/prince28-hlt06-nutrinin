# Notes

## D12 · Embedding models compared

<!-- embeddings:start -->
| Model @ size | Hit@20 | MRR | Vectors | MB | ms per question | Best score: answerable (median) | unanswerable (max) |
|---|---|---|---|---|---|---|---|
| gemini-embedding-001 @ 768 | 50% | 0.03 | 11,113 | 34.1 | 302 | 0.71 | 0.00 |
| local:BAAI/bge-small-en-v1.5 @ 384 | 0% | 0.00 | 11,113 | 17.1 | 22 | 0.74 | 0.00 |

Rank of the first right chunk for every question (- = not in the top 20):

| # | Question | gemini-embedding-001 @ 768 | local:BAAI/bge-small-en-v1.5 @ 384 |
|---|---|---|---|
| 1 | What is the iron content of ragi per 100 g in IFCT 2017? | - | - |
| 2 | Compare the protein and fibre of idli-sambar and poori-masala breakfas | 19 | - |
<!-- embeddings:end -->

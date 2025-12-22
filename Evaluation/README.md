
Now evaluation works with human in the loop for research summary and laTex file and pdf generation. There are also try except blocks, and hard coded checks in the script. However a full evaluation framework is in development that will evaluate LLM response cycles, sub agents and workflow pipeline. 

Evaluation Criteria:

- Response Accuracy

- Correct item identification

- Policy details accuracy

- Score 0-5 for each response

- Citation match with retrieved docs

- Cosine similarity with abstracts

- Semantic Matching
-Structure response format matches

Performance Metrics

- Response time (ms)

- Memory usage (MB)

- Token count


Final testing suit for production.


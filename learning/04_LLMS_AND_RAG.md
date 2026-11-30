# Separate retrieval, context delivery and answer selection

Local Ollama serves Mistral through a loopback JSON API. Q4_K_M describes quantized model weights. It reduces memory use while changing numerical precision. The context window includes instructions, question, excerpts and generated tokens. Actual prompt_eval_count is logged. The filing runner limits serialized evidence bytes conservatively; the benchmark runner clips snippets and logs exactly what was presented.

Read qa.generate and generation.prompt_for. Compare ranked and shown fields. Context can omit a needed column even if retrieval ranked the right row. The model proposes short aliases and an operation. Python validates the result. Inspect the first two proposals in results/apple-demo.json: an invalid alias and then reversed years. Correct source selection includes operand order.

Practice: assemble a two-row JSON prompt by hand. Ask for the earlier operand first and predict a common mistake. Use one invalid response in a test and observe the bounded repair. Try dropping the header from one excerpt. Explain what information the answerer loses. A general qualitative draft with matching quotes still needs an entailment judgment.

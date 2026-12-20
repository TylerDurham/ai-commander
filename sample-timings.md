## Speed Summary

**Overall takeaway:**  
`mlx.snork.co / Qwen3.8-27B-UD-Q4_K_M` generally shows higher token-generation speed, especially on short/medium prompts. `ollama.snork.co / qwen3.8:latest` has more variance and a few slower calls, but total time alone can be misleading because output length differs across prompts.

---

### 1. Provider / Model Summary

| Provider / Model | Runs | Avg Total Time | Median Time | Avg Listed TPS | Output-Weighted TPS | Completion Tokens |
|---|---:|---:|---:|---:|---:|---:|
| `mlx.snork.co` / `Qwen3.8-27B-UD-Q4_K_M` | 20 | 5.68s | 1.42s | 92.9 t/s | 74.0 t/s | 8,406 |
| `ollama.snork.co` / `qwen3.8:latest` | 10 | 7.04s | 3.12s | 54.6 t/s | 53.8 t/s | 3,787 |

**Notes:**

- **Avg listed TPS** = simple average of the `Tokens per Second` column.
- **Output-Weighted TPS** = total completion tokens ÷ total time. This is usually the better “speed” number because it accounts for longer generations.
- MLX has a higher output-weighted throughput: **74.0 t/s vs 53.8 t/s**, about **37% faster per generated token**.
- The MLX average total time is skewed upward by one very long request:
  - “What’s the meaning of life?”: **74.00s**, **5,133 completion tokens**.

---

### 2. Prompt-Level Speed Comparison

Speed below is **completion tokens per second**, using total completion tokens divided by total time for each prompt group.

| Prompt | MLX Avg Time | MLX Speed | Ollama Avg Time | Ollama Speed | Observations |
|---|---:|---:|---:|---:|---|
| Sort numbers in Python | 1.52s | 120.6 t/s | 2.52s | 68.8 t/s | MLX clearly faster |
| Tokyo weather | 0.62s | 86.5 t/s | 5.76s | 10.3 t/s | Ollama has a large 9.28s outlier |
| Next James Bond | 1.50s | 69.8 t/s | 1.34s | 59.9 t/s | Similar total time; Ollama generated fewer tokens |
| “Then what? What’s the final value of x?” | 2.36s | 75.8 t/s | 4.28s | 42.5 t/s | MLX clearly faster |
| Lisbon itinerary | 11.64s | 54.9 t/s | 2.98s | 40.3 t/s | Ollama total time is shorter, but it produced far fewer tokens |
| Recursive function explanation | 5.78s | 83.4 t/s | 6.11s | 91.3 t/s | Similar total time; Ollama slightly faster per token |
| Meaning of life / philosophers | 74.00s | 69.4 t/s | 37.76s | 60.9 t/s | Ollama total time is shorter, but output was much shorter |

---

### 3. Key Findings

1. **MLX is faster per token overall.**  
   - Output-weighted speed: **74.0 t/s vs 53.8 t/s**.
   - Median request time: **1.42s vs 3.12s**.

2. **MLX is especially faster on short repeated tasks.**
   - Sort task: **120.6 t/s vs 68.8 t/s**.
   - “Then what?” task: **75.8 t/s vs 42.5 t/s**.
   - Weather task: **86.5 t/s vs 10.3 t/s**, though the Ollama weather result is heavily affected by one very slow run.

3. **Ollama is not uniformly slower.**
   - On the recursive explanation prompt, Ollama was slightly faster per token: **91.3 t/s vs 83.4 t/s**.
   - On the James Bond prompt, total times were similar.

4. **Total time can be misleading when output length differs.**
   - For “Lisbon itinerary,” Ollama took **2.98s** while MLX took **11.64s**, but MLX generated **639 tokens** vs **120 tokens**.
   - For “meaning of life,” Ollama took **37.76s** while MLX took **74.00s**, but MLX generated **5,133 tokens** vs **2,301 tokens**.

---

### 4. One-Line Conclusion

**MLX is the faster option overall, especially for short-to-medium prompts, with ~74 output tokens/sec vs ~54 for Ollama; however, total request time should be interpreted with care because Ollama sometimes produced much shorter answers.**

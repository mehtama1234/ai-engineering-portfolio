# dpo-rlhf-sim

Pure-Python preference-optimization loss, gradient-dynamics, and KL-penalty simulator comparing:
- DPO beta schedules (`constant`, `linear_warmup`, `cosine_decay`, `kl_adaptive`) against conservative DPO (`cdpo`), IPO (`ipo`), and unregularized SFT (`sft_baseline`) baselines.
- Side-by-side **DPO vs IPO vs SimPO vs ORPO** analytical loss and gradient dynamics across synthetic reward landscapes (`clean`, `noisy_preferences`, `length_bias_hacking`, `adversarial_overopt`), tracking Goodhart reward hacking (proxy reward climbing while true reward drops) and KL divergence collapse.

Zero external runtime dependencies (Python 3.10+ standard library only).

## Install

```bash
pip install -e packages/dpo-rlhf-sim
```

## CLI Usage

Run the built-in multi-schedule comparison demo:

```bash
dpo-rlhf-sim --demo --steps 25 --pairs 24 --seed 42
```

Run a single schedule trajectory with full step-by-step history:

```bash
dpo-rlhf-sim --schedule kl_adaptive --objective dpo --target-kl 0.15 --steps 20
```

Compare DPO, IPO, SimPO, and ORPO side-by-side on a synthetic reward landscape:

```bash
dpo-rlhf-sim --compare-algorithms --landscape adversarial_overopt --steps 25 --pairs 24 --seed 42
```

Run the deterministic multi-landscape stress benchmark (`<= 200ms`) and print JSON receipts:

```bash
dpo-rlhf-sim --bench
```

## Example Benchmark Receipt

```json
{
  "benchmark": "dpo_vs_ipo_vs_simpo_vs_orpo",
  "seed": 42,
  "num_pairs_per_landscape": 48,
  "num_steps": 25,
  "landscapes_evaluated": 4,
  "algorithms_evaluated": ["dpo", "ipo", "simpo", "orpo"],
  "total_runs": 16,
  "total_pair_steps": 19200,
  "elapsed_ms": 120.334,
  "pair_steps_per_sec": 159555.7,
  "total_hacking_events": 2,
  "total_collapse_events": 0
}
```

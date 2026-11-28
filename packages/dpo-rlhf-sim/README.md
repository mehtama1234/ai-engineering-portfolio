# dpo-rlhf-sim

Pure-Python preference-optimization loss and KL-penalty simulator comparing DPO beta schedules (`constant`, `linear_warmup`, `cosine_decay`, `kl_adaptive`) against conservative DPO (`cdpo`), IPO (`ipo`), and unregularized SFT (`sft_baseline`) baselines.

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

## Example Output

```json
{
  "dataset_size": 24,
  "noisy_pair_count": 4,
  "best_by_kl_penalized_reward": "ipo-baseline",
  "best_by_win_rate": "ipo-baseline",
  "lowest_kl": "ipo-baseline",
  "rankings": [
    {
      "name": "ipo-baseline",
      "objective": "ipo",
      "schedule_kind": "constant",
      "final_beta": 0.2,
      "final_loss": 0.0,
      "final_win_rate": 1.0,
      "final_kl_k3": 0.888359,
      "final_kl_penalized_reward": 0.520048,
      "peak_kl_penalized_reward": 0.619753,
      "kl_target_error": 0.738359
    }
  ]
}
```

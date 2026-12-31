# Keynote 7: The 2026–2028 Frontier Horizon
*Custom Silicon & Optical Wires, Sub-300ms Duplex Voice, Closed-Loop Drug Discovery, and World Models & Neural MRI Scans — where the next three years of AI value are actually being built.*

> **Series Position:** Keynote 07 of 07 (Frontier Horizon) · 2026 Empirical AI Engineering Series  
> **Companion Visual Deck:** [07_frontier_horizon_2026_2028_deck.html](07_frontier_horizon_2026_2028_deck.html)  
> **Flagship Master Keynote:** [The 2026 State of Production AI (16 Slides)](00_state_of_production_ai_2026_keynote.html)  
> **Series Index:** [Keynotes Hub](index.html) · **Portfolio Hub:** [Signal Desk Command Center](../index.html)

---

## 1. Plain-English Thesis: What Comes After Standard Chatbots

Keynotes 1 through 6 covered the **six systems enterprises are buying and deploying today** (Agents, Security, Inference/FinOps, Grounded RAG & Clinical Audit, Post-Training & Evals, and Physical AI & Forward-Deployed Delivery).

**Keynote 7 looks 24 to 36 months ahead** at the four hard physics, biology, and systems bottlenecks that will decide the next wave of enduring AI companies:

1. **Custom Silicon, Chiplets & Optical Interconnects:** Moving a number from off-chip memory to a math core now costs ~100× more energy than multiplying it, and copper cables hit hard physics walls at 1–2 meters.
2. **Real-Time Full-Duplex Voice & Multimodal Turn Control:** Humans take conversational turns in `200–350 ms`. Miss that budget, and even the smartest language model feels broken on a live phone call.
3. **Biotech, Co-Folding & Closed-Loop Wet-Lab AI:** Predicting a 3D protein fold is only 5% of making a medicine; the other 95% is surviving human liver clearance, heart safety (`hERG`), and synthesis yield.
4. **Test-Time Compute, 3D World Models & Mechanistic Interpretability:** As scraped web text runs out, frontier progress shifts to verifiable inference-time search, persistent 3D physics, and "MRI scans" for neural networks (`Sparse Autoencoders`).

---

## 2. Frontier Wave 1 — Custom Silicon, Chiplets & Optical Interconnects

### The Concrete Bottleneck
Picture a kitchen with 10,000 world-class chefs (the math cores on an AI chip), but all the ingredients sit in a warehouse across town linked by a one-lane road (the off-chip HBM memory bus). During text generation, those chefs spend up to 95% of their shift waiting on deliveries. Meanwhile, a single AI rack now draws **100+ kilowatts**, forcing data centers into liquid cooling and bumping copper interconnects into strict 1–2 meter heat walls.

### Why 90% of AI Chip Startups Fail
- **The Compiler Graveyard:** Customers write PyTorch/CUDA/Triton. If your compiler takes 4 months to support a new model architecture, the model is obsolete before it runs.
- **The TSMC CoWoS & HBM Chokepoint:** Tape-out costs **\$50M–\$150M+ per generation**, and every accelerator fights for the same scarce packaging and HBM lines.
- **The 2-Year Cadence Trap:** Silicon takes 18–24 months to ship while model architectures shift every 6 months.

### Who Wins & Anchor Papers
- **NVIDIA** (full-stack silicon + NVLink + 18-year CUDA software moat), **Groq** (deterministic on-chip SRAM + GroqCloud API), **Cerebras** (wafer-scale `WSE-3` appliances), **Tenstorrent** (RISC-V chiplets + open Ethernet mesh + IP licensing), and **Ayar Labs / Lightmatter** (co-packaged optical interconnects).
- **Anchor Papers:** *Roofline Model* (Williams, Waterman & Patterson, CACM 2009); *TPU v4 Optically Reconfigurable Supercomputer* (Jouppi et al., ISCA 2023); *In-Datacenter TPU Analysis* (Jouppi et al., ISCA 2017).

---

## 3. Frontier Wave 2 — Real-Time Voice & Full-Duplex Turn Control

### The Concrete Bottleneck
A traveler calls an airline voice agent: *"My flight was canceled, I need the 6 PM—actually make that 7:30 PM."* On a stitched HTTP pipeline (`Whisper → LLM → TTS → MP3`), three failures hit in 15 seconds: a **2.4-second dead silence**, the bot **talking over the caller** (broken barge-in), and airport noise triggering premature cutoff after *"6 PM"*.

### Why It Is a Real-Time Systems Problem
$$\text{Total Turn Latency} = \text{Network In} + \text{Endpointing} + \text{Streaming ASR} + \text{LLM TTFT} + \text{Streaming TTS TTFB} + \text{Network Out}$$
- If each stage takes 150–350 ms, total latency hits **1,050 ms** — triple human pacing (`200–350 ms`).
- **Semantic endpointing** (knowing whether a thought is complete, not just counting silent milliseconds) and **clean barge-in** (flushing WebAudio buffers and truncating assistant history to only the words actually heard) separate usable voice agents from frustrating toys.

### Who Wins & Anchor Papers
- **ElevenLabs** (expressive synthesis + Flash streaming + dubbing), **Deepgram & Cartesia** (noisy-telephony `Nova` ASR + sub-100ms state-space `Sonic` TTS), and **LiveKit** (global WebRTC edge transport powering voice agents).
- **Anchor Papers:** *Whisper* (Radford et al., ICML 2023); *Moshi Full-Duplex Speech-Text Model* (Défossez et al., Kyutai 2024); *VALL-E / Neural Codec LMs* (Wang et al., 2023).

---

## 4. Frontier Wave 3 — Biotech, Drug Discovery & Closed-Loop Wet Labs

### The Concrete Bottleneck
A generative chemistry model designs a small molecule with 99th-percentile docking affinity. Then chemists synthesize it in a real wet lab: it takes **11 synthesis steps at 3% yield**, gets chewed up by human liver microsomes in **6 minutes**, and blocks the heart's **hERG potassium channel** (arrhythmia risk). One failed Phase II human trial burns **5 years and \$100M+**.

### Why Biology Breaks Standard AI Assumptions
- **Multi-Objective Cliffs:** A drug must simultaneously hit the target, avoid 50 off-targets, dissolve, survive the liver, and remain non-toxic. Failing *one* constraint sends value to **\$0**.
- **Wet-Lab Turnaround Latency:** You cannot run 10 million RL rollouts per second against living cells. **Active learning** (choosing the exact 50 experiments with highest information gain) beats brute-force generation.
- **Real Moat = Composition-of-Matter Patents + Clean Wet-Lab Data:** Pure software SaaS tools struggle to capture pharma value; owning the molecule patent yields a 20-year statutory monopoly.

### Who Wins & Anchor Papers
- **Isomorphic Labs** (AlphaFold 3 co-folding + multi-billion pharma co-discovery deals with Eli Lilly & Novartis), **Recursion** (robotic automated wet-lab phenomics + `BioHive`), and **Generate:Biomedicines / EvolutionaryScale / Chai Discovery** (de novo protein & antibody design).
- **Anchor Papers:** *AlphaFold 2* (Jumper et al., Nature 2021); *AlphaFold 3* (Abramson et al., Nature 2024) & *Boltz-1/2* (MIT, 2024–2025); *RFdiffusion* (Watson et al., Nature 2023) & *ESM3* (Hayes et al., Science 2025).

---

## 5. Frontier Wave 4 — Test-Time Compute, 3D World Models & Neural MRI Scans

### Three Colliding Frontier Limits
1. **The Pre-Training Wall:** Frontier training runs now cost **\$100M–\$1B+** while clean web text saturates. Progress shifts to **test-time compute** — letting models search and verify at inference time (only works with verifiable intermediate steps).
2. **Pixels vs. Physics (World Models):** Pretty 2D video clips still morph objects mid-air. Real robotics, gaming, and architecture need **persistent, action-conditioned 3D world models** obeying object permanence and gravity at 20–60 FPS.
3. **Black-Box Audits (Mechanistic Interpretability):** Asking a model *"Why did you reject this wire?"* yields a plausible story, not the actual internal circuit. Because single neurons fire for dozens of unrelated concepts (**superposition**), auditing requires **Sparse Autoencoders (SAEs)** to extract clean, steerable internal features.

### Who Wins & Anchor Papers
- **OpenAI, Anthropic, Google DeepMind, xAI** (frontier reasoning + dual subscription/API engines), **World Labs** (persistent interactive 3D spatial intelligence), and **Goodfire** (applied mechanistic interpretability platform `Ember`).
- **Anchor Papers:** *Chinchilla Compute-Optimal Scaling* (Hoffmann et al., NeurIPS 2022); *Scaling Monosemanticity* (Templeton et al., Anthropic 2024); *Genie Interactive World Models* (Bruce et al., ICML 2024) & *V-JEPA*; *Scaling LLM Test-Time Compute Optimally* (Snell et al., 2024).

---

## 6. Where Our Own Stack Fits — And Honest Scope Boundaries

- **What our analytical & systems tools genuinely model today:**
  - `inferlens-bench` (`20` tests) models exact KV-cache memory & roofline ceilings (compute vs. HBM bandwidth) plus streaming TTFT/ITL tail latency.
  - `ai-engineering-portfolio` (`roofline.html`, `cluster-lab.html`) models 3D distributed parallelism (`DP × TP × PP × CP`), checkpointing goodput, and voice/edge latency budgets alongside our 3-way job census (`22,375` live postings).
- **What This Does Not Show (Honest Scope Boundaries):**
  1. **No Physical Silicon Tape-Out:** Analytical roofline and pre-silicon models do **not** measure real fab yield, IR drop, thermal throttling, or physical 10,000-GPU cluster MTBF.
  2. **No Live PSTN Cellular Voice Benchmarks:** Local transport/latency budgeting does **not** measure live noisy 8 kHz telephony Word Error Rate (WER) across real carrier jitter.
  3. **No Wet-Lab Synthesis or Clinical Trials:** In-silico co-folding and scoring are hypothesis-generation tools, **not** wet-lab assay validation or human clinical efficacy.
  4. **No 100B+ Frontier Pre-Training Weights:** We build transparent analytical models, evaluation harnesses, and audit architectures — **not** closed frontier foundation weights or production-scale SAEs on closed models.

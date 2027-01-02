# JF06 · GPU Kernels, Compilers & Training Infra — Ready-to-Apply Blueprint

## 1. Tailored Resume Headline & Positioning
**GPU Kernel & AI Compiler Engineer | Triton Fusion, Tiled FlashAttention & HBM Roofline Modeling**

- **Lead Proof Repositories:** [`triton-kernel-lab`](https://github.com/mehtama1234/triton-kernel-lab), [`inferlens-bench`](https://github.com/mehtama1234/inferlens-bench)
- **Supporting Repositories:** [`silicon-roofline-rtl`](https://github.com/mehtama1234/silicon-roofline-rtl)
- **Live Portfolio Hub:** https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html
- **16-Slide Master Keynote (HTML / PDF):** https://mehtama1234.github.io/ai-engineering-portfolio/docs/keynotes/00_state_of_production_ai_2026_keynote.html

## 2. Verified Quantitative Receipts to Put on Your Resume
- `triton-kernel-lab`: `@triton.jit` fused RMSNorm (`2.5x` HBM reduction) and SRAM-tiled online-softmax FlashAttention (`33.0x` HBM reduction, `max_abs_err < 1e-12` causal & non-causal).
- H100 SXM5 (`295.2 FLOPs/Byte` ridge) and B200 SXM (`281.2 FLOPs/Byte` ridge) roofline analysis (`4.76x` / `4.53x` analytical speedup).
- `silicon-roofline-rtl`: Bit-exact 4x4 INT8 systolic array simulator verifying `100x` HBM-vs-MAC energy ratio.

## 3. Target ATS & Hiring-Manager Keywords
`Triton` · `CUDA` · `Kernel Fusion` · `FlashAttention` · `MLIR / LLVM` · `HBM3e Bandwidth` · `Roofline` · `Distributed Training`

## 4. 3-Sentence Hiring-Manager Outreach Template
> Hi [Name] — I saw [Company] is hiring for [Role] in **GPU Kernels, Compilers & Training Infra (JF06)**. I built `triton-kernel-lab` with deterministic CI verification and quantitative receipts, alongside a live empirical audit of 23,893 AI job postings across Startups, 100% of the Fortune 1000, and 873 open-market employers. Happy to share a 2-minute walkthrough of the code or the live 16-slide keynote if relevant to your team: `https://mehtama1234.github.io/ai-engineering-portfolio/docs/index.html`.

## 5. Interview Preparation Link
- Matched 5-round live JD-backed drill pack: `all-market-ai-jobs/reports/interview-packs/JF06_senior_interview_pack.md`

## 6. What This Does Not Show
- CPU CI verifies bit/numerical equivalence and analytical roofline models; live Nsight Compute warp occupancy requires physical NVIDIA H100/B200 GPUs.

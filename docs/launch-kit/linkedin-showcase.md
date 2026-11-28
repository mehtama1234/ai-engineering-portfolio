# LinkedIn & Portfolio Launch Kit

Ready-to-use showcase templates backed by measured receipts in this repository (zero hype, zero clichés).

## Post 1 — Launch Announcement (Two-Stream AI Jobs Platform)
> I analyzed 3,341 deduplicated AI job postings across 389 companies to figure out what engineering teams actually test for—not just the buzzwords in titles.
>
> Three patterns stood out across roles:
> 1. Evaluation gates and locked holdouts matter more than prompt tweaks.
> 2. Tool-using agents fail on permissions, retries, and idempotency—not reasoning alone.
> 3. Inference unit economics and human rework rates decide whether a pilot survives production.
>
> Instead of stopping at a report, I built an open, zero-dependency engineering portfolio:
> • 50 standalone, unit-tested Python packages covering 10 AI job profiles (evals, RAG, agents, inference, post-training, security, product ROI, clinical safety, robotics/hardware, and domain frontiers)
> • 10 plain-language chapters with worked numerical examples
> • An interactive browser workbench where you can paste a job description, test a bounded agent sandbox, verify RAG citations, or calculate 70B KV-cache OOM limits live.
>
> Explore the live site & workbench: https://mehtama1234.github.io/ai-engineering-portfolio/

## Post 2 — Technical Deep Dive (Inference & Rework Math)
> Two back-of-the-envelope calculations that separate production AI engineers from demo builders:
>
> 1. **KV-Cache OOM Wall:** A 70B GQA-8 model at 32k context in FP16 uses 5.0 GB of KV cache per request. At batch size 16, KV cache alone hits 80.0 GB—before model weights even fit on an 80 GB GPU. Switching KV cache to FP8 halves that to 40.0 GB.
> 2. **Rework Trap:** Saving 6 minutes per ticket looks great until a 45% error rate forces a 12-minute human review—turning 1,000 tickets into a net +10 hours of extra work instead of savings.
>
> Both calculators are live in my open-source AI Jobs Workbench (built with zero external dependencies and verified via automated Playwright + pytest gates): https://mehtama1234.github.io/ai-engineering-portfolio/workbench.html

## 30-Second Recruiter Walkthrough Checklist
1. Open **Workbench → Job-to-Portfolio Matcher** and paste the target role's JD.
2. Click **Download Recruiter Proof Packet** to export matched packages, chapters, and test commands.
3. Run `PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all` locally or point to the green GitHub Actions CI run.

# Decisions Log

*Recent decisions (past 2 weeks). Older decisions archived in `/twin/memories/archive/`*

---

## 2026-03-30 — Active memory pruning executed
- Archived Q1 decisions (Feb 25 - Mar 21) to `/twin/memories/archive/decisions_2026_Q1.md`
- Condensed publication tree details in current_projects.md
- Removed completed Week 2-3 tasks from task_queue.md
- Rationale: Active memory footprint growing (~22KB), impacting context efficiency
- Result: ~6KB reduction (~27% savings), cleaner working memory

## 2026-03-30 — Publication Tree Research marked COMPLETE
- Phase 4 (CV cross-reference) identified 7 additional conference abstracts/proceedings from PhD period
- Total bibliography: 32+ publications (2010-2026)
- PhD period: COMPREHENSIVE (14 publications, validated via CV)
- Industry period: COMPREHENSIVE (5 publications)
- Elephas period: COMPREHENSIVE at title/abstract level (13+ publications)
- Refinement opportunity: 8-10 Elephas posters have partial author lists, can extract later if needed
- Decision: Mark research COMPLETE, defer full author list extraction to "when needed"
- Files stored in `/twin/outputs/research/publication_tree/RESEARCH_COMPLETE.md`

## 2026-03-30 — CV cross-reference reveals 7 missing publications
- User's CV (dated 2018-08-23) publications section identified 7 new publications our Phase 1-3 searches missed
- 2 HRS conference proceedings (2011, 2012), 5 conference abstracts (SPIE, IEEE, HRS, 2013-2015)
- Root cause: Phase 1-3 focused on PubMed/Google Scholar, missed standalone conference abstracts
- Bibliography grows 25+ → 32+ publications (+28%)
- PhD period now COMPREHENSIVE (all CV publications validated)

## 2026-03-28 — Alpaca trading platform research complete
- Comprehensive ecosystem analysis: API capabilities, paper trading, backtesting, integrations
- Identified setup pipeline: Paper Only Account → alpaca-py development → backtest → paper validation → live deployment
- Documented gaps: no slippage simulation in paper trading, 15min delay on free historical data, no native backtesting framework
- Full report stored in `/twin/outputs/research/2026-03-28_alpaca_ecosystem/`

## 2026-03-28 — Week 3 Telegram integration complete
- Telegram bot successfully created and connected
- Message handling operational via Telegram interface
- Remote access validated from phone
- Week 3 milestone achieved
- Moving to Week 4 polish phase

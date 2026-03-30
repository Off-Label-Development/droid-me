# Technical Preferences

## Model Routing
- **Haiku 4.5** (`claude-haiku-4-5-20251001`) — classification, routing, simple extraction
- **Sonnet 4.5** (`claude-sonnet-4-5-20250929`) — default workhorse for research, drafts, code review
- **Opus 4.6** (`claude-opus-4-6`) — architecture, strategy, complex debugging, deep reasoning, deep research
- **Sonnet via Batch API** — scheduled jobs (digests, indexing) at 50% discount

## Languages
- **Primary:** Python 3.12+
- **Comfortable:** Docker, bash, SQL
- **Learning:** Go (watching, not building yet)

## Philosophy
- Modular systems over monoliths
- Reproducibility over cleverness
- Self-hosted and vendor-independent where practical
- Understand the system, don't just use it

## Current Tools
- Claude (primary AI)
- GitHub (code, version control)
- Docker (infrastructure)
- Obsidian (knowledge management, migrating)
- VS Code with Claude Code plugin

## Patterns
- Type hints on all function signatures
- Docstrings on public functions
- External state (never globals)
- Generic tool interfaces (not provider-specific)

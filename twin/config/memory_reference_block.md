## Working Memory — On-Demand Files

The following files exist but are NOT pre-loaded. Fetch them via `fs_read` when the
session requires them. Do not load speculatively.

| File | Load when... |
|------|-------------|
| `memories/active/task_queue.md` | User references tasks, backlog, priorities, or asks "what should I work on" |
| `memories/active/decisions_log.md` | User references past decisions, architecture choices, or asks "why did we..." |
| `memories/active/current_projects.md` | User references project status, milestones, or phase progress |
| `memories/meta/feedback_log.md` | User references past corrections or interaction history |

**Default load rule:** If the first message is open-ended planning or prioritization
("what should I focus on", "where are we", "catch me up"), load `task_queue.md` and
`current_projects.md` before responding.

All other sessions: wait for a specific reference before fetching.

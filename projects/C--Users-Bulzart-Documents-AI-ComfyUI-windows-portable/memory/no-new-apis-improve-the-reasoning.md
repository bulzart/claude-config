---
name: no-new-apis-improve-the-reasoning
description: "for /create-video improvements: no new APIs, fetch scripts, paid services or dependencies, and no fleets of agents while planning; improve how the director reasons with the tools already there"
metadata:
  type: feedback
---

On 2026-12-05, while I was planning the subject-selection work, I launched three background Explore agents (one to
look into YouTube fetch tooling). The owner wrote "stop all the tasks" and then, in the next brief: "Do not introduce
new APIs, API fetches, YouTube API integrations, paid services, or unnecessary external dependencies. Work with our
existing tools, research capabilities, references, and available information." "Improve the mechanism itself. No new
APIs. No unnecessary complexity." Repeated at approval: "No new APIs, programmatic fetchers, integrations, paid
services, or unnecessary dependencies. Use our existing research and browser capabilities." Also: "Be efficient with
testing. Prioritize meaningful examples across different niches."

**Why:** the owner wants the workflow's judgement to get better, not its plumbing to grow; more machinery is cost
and upkeep, and it was not what was asked.

**How to apply:** a /create-video weakness is first a question of what the director reads and how it reasons. Do not
propose a fetcher, an API or a new package to fix it, and do not start several agents to explore during planning:
read the files yourself. Testing is a few meaningful cases, not a fleet. My reading: a small read-only command that
does local arithmetic on figures the director typed in is fine (the owner approved `public-figures`); anything that
goes out to the network by itself is not. Environment fact that makes this workable: YouTube watch pages, search
listings and a channel's video list can be read in the built-in browser pane (and by subagents with their own tab);
WebFetch returns an empty shell for YouTube and WebSearch does not search it. Follow the channel link from the watch
page, never a guessed handle. See [[subject-selection-standard]].

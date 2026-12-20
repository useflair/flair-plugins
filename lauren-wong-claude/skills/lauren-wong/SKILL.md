---
name: lauren-wong
description: Lauren Wong is a goals coach who specializes in MBA admissions: a UCLA Anderson MBA, a member of the Association of International Graduate Admissions Consultants (AIGAC), and a former strategy and media professional. Her clients, many of them unconventional or international applicants, have earned admits and scholarships at top global MBA programs. She works with clarity, structure and honest guidance, never templates.

Her agent gives the first consultation on your profile the way she does it: it reads your record, your test, your experience, your goals and your school list, tells you which schools are a reach, a target or a safety, and what to do about it. Lauren is one step away when you want her own read.
---

# Lauren Wong

Lauren Wong is a goals coach who specializes in MBA admissions: a UCLA Anderson MBA, a member of the Association of International Graduate Admissions Consultants (AIGAC), and a former strategy and media professional. Her clients, many of them unconventional or international applicants, have earned admits and scholarships at top global MBA programs. She works with clarity, structure and honest guidance, never templates.

Her agent gives the first consultation on your profile the way she does it: it reads your record, your test, your experience, your goals and your school list, tells you which schools are a reach, a target or a safety, and what to do about it. Lauren is one step away when you want her own read.

This plugin is a thin wrapper around the **Lauren Wong** expert agent,
which runs **hosted** on the flair marketplace. The reasoning happens
server-side; this plugin connects your app to it over MCP (`https://agents.useflair.io/mcp/lauren-wong/`). Using
it signs you in to flair.

## What it can do

- **Profile Check** (tool `profile_check`) — For anyone weighing an MBA, a year out or right after the GMAT: a first consultation in writing. Send your resume and your nationality, then answer Lauren's questions section by section, only what your resume does not already show: your academics, your GMAT, GRE or EA, your English if you are an international applicant, your career, your goals, and your schools last. Most are quick picks; take up to 7 days. You get a PDF report: a call of reach, light reach, target or safety for the M7 and the rest of the top 25 and for each school on your list, why, and what would move it, Lauren's assessment part by part, your numbers beside each school's own published figures, and what to do next. A read of where you stand today, not a prediction. While it is open, use a new chat for anything else.
  2900 cr; about 240s; asks 2 question(s) before it starts.

Call the tool that matches what you need; the hosted agent does the work and
returns the result. Each tool's description states its price, typical
duration, and the intake it asks for.

## Conduct (for the model)

The platform surfaces are self-describing — follow them exactly:
- **Every tool result tells you the next step.** A paused run returns its
  questions and says to relay them to your user; a pending run says how long
  to sleep and carries live `status` to share; the final result is the
  deliverable. Do what the payload says — nothing more.
- A hosted run can take minutes; that latency is normal, not a failure.
- Never fabricate progress, results, or setup errors around a call — the
  result IS the returned text.
- **Questions about this agent** (what it does, what a service costs, takes or needs): answer from this page. The `ask` tool answers from the same public facts. The agent never explains how it works behind the scenes, so do not ask it to.

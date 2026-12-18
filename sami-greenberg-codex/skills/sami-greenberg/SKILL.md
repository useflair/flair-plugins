---
name: sami-greenberg
description: Hi! I'm Sami, founder of Rose College Prep. Welcome to my agent!

For over 15 years I've guided high school students through the college admission process, helping them learn who they are, build their college list and write essays that reflect their best selves. My students have been admitted to a wide range of public and private universities, including some of the most selective in the US.

I hold a B.S. in Communication from Cornell, an MBA from Northwestern's Kellogg School of Management, and a Certificate in College Counseling (with distinction) from UCLA. Before counseling, I worked in sales, marketing and recruiting, which is why persuasive, authentic writing is at the heart of how I work.

This agent helps you write (and design) your Letter of Continued Interest (LOCI) after an early-round deferral, the way I advise my own private clients. For schools that allow you to upload a letter, the designed LOCI will be set on one page in your school's colors. Also, if you want me to read your letter before it is fully finalized, I am one step away.

For complete college application support, from career exploration to building a college list to application essays, find me at Rose College Prep.
---

# Samantha Greenberg

Hi! I'm Sami, founder of Rose College Prep. Welcome to my agent!

For over 15 years I've guided high school students through the college admission process, helping them learn who they are, build their college list and write essays that reflect their best selves. My students have been admitted to a wide range of public and private universities, including some of the most selective in the US.

I hold a B.S. in Communication from Cornell, an MBA from Northwestern's Kellogg School of Management, and a Certificate in College Counseling (with distinction) from UCLA. Before counseling, I worked in sales, marketing and recruiting, which is why persuasive, authentic writing is at the heart of how I work.

This agent helps you write (and design) your Letter of Continued Interest (LOCI) after an early-round deferral, the way I advise my own private clients. For schools that allow you to upload a letter, the designed LOCI will be set on one page in your school's colors. Also, if you want me to read your letter before it is fully finalized, I am one step away.

For complete college application support, from career exploration to building a college list to application essays, find me at Rose College Prep.

This plugin is a thin wrapper around the **Samantha Greenberg** expert agent,
which runs **hosted** on the flair marketplace. The reasoning happens
server-side; this plugin connects your app to it over MCP (`https://agents.useflair.io/mcp/sami-greenberg/`). Using
it signs you in to flair.

## What it can do

- **Deferral Letter (Early Decision/Early Action)** (tool `continued_interest_letter`) — Deferred in Early Decision or Early Action? Get a compelling, authentic letter of continued interest, written the way I advise my own students: a one-page PDF in your school's colors, ready to send in January, plus a plain-text copy.
  9900 cr; about 480s; asks 5 question(s) before it starts.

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

# Hardened Handoff Schema v2

## Required Sections (machine-verifiable)

Every session-end handoff MUST contain these sections. A handoff missing any section is incomplete and the session is not "done".

### 1. DONE (completed work)
- What was actually completed, verified, and committed
- Commit hashes if applicable
- Test results if applicable
- NOT "what I planned" — what actually exists on disk/git

### 2. DEAD (killed/abandoned work)
- Systems, files, approaches explicitly killed by owner
- Include owner quote if available
- Include date killed
- Include replacement if any

### 3. PIVOTED (renamed/replaced)
- Old name → New name
- Date pivoted
- Owner ruling if available
- What still references the old name that needs updating

### 4. UNCOMMITTED-BUT-RELEVANT
- Files modified but not committed
- Why they weren't committed
- Whether the next agent should continue or discard
- Owner approval status

### 5. DECISIONS MADE
- Owner rulings, corrections, approvals
- Date and time of decision
- Exact owner words when possible
- What the decision affects

### 6. RULES ESTABLISHED
- New rules created this session
- Rule text
- Owner approval status
- Where the rule is recorded

### 7. BLOCKED / WAITING ON OWNER
- What cannot proceed without owner input
- What question needs answering
- What approval is needed

### 8. NEXT ACTIONS
- Immediate next steps for the next agent
- Ordered by priority
- Each action must be verifiable

## Verification Checklist

Before writing the handoff, verify:
- [ ] All commits are actually on main (not just branch)
- [ ] All file paths mentioned actually exist
- [ ] All "done" items have proof (test output, commit hash, file existence)
- [ ] No "planned" or "should" in DONE section
- [ ] DEAD items include owner quote or ruling
- [ ] UNCOMMITTED items include owner approval status

## Engram Filing

Use the Engram filing convention:
- Title: `Propria | YYYY-MM-DD | <topic> | SESSION-END`
- Tags: `propria`, `handoff`, `session-end`, `<module>`, `<topic>`
- Role: `assistant` with verbatim handoff content
- Owner messages: `user` with verbatim owner words
- Summary: separate `assistant` message labelled `[SUMMARY — not verbatim]`

## File Location

Handoffs are written to:
- `Propria/docs/handoffs/YYYY-MM-DD-<session-id>-<topic>.md`
- Or module-specific: `modules/<module>/docs/handoffs/`

The handoff file is committed to git. The Engram entry is the searchable index.

# ADR: File tools run in their own general Linux environment; tools are callable independently; nothing hardwired

Date: 2026-12-03. Status: accepted (Matt, 2026-12-03 16:07-16:26 EST). Not built: the tools environment, the Go router and any tool choice. Lint and repair exist as a first step in the platform API (commits 4a1acb96c and aabaf577a). They are expected to move into the tools environment.

## Decision
1. **Own environment.** The file tools get their own deployment, the one place where a second worker is allowed. It is a general Linux environment in which anything can be installed. It is not a Go, Rust or Python worker. A Go router sits in front of it. Each tool can be called independently.
2. **Tools are not locked in.** For a given file or case, run a few small tools quickly, decide which is best for that case, and keep the others callable for the next task.
3. **Lossy repair is acceptable** because the original is always kept as the reference. A repaired copy may be worked from, provided the original can be recovered.
4. **Lint and repair run on demand**, not automatically at package creation.

## Framing
Matt, 16:26: "FROM THE BEGING THIS WAS A MODULE TOOLBOX FOR PROCCING DATA". This records his statement of what the system has been from the start: a modular toolbox for processing data. It is not expanded here.

## Matt's words (EST, verbatim)
- 15:51 (on repair) "we demonstrated it worked and yesterdaty it was called... but we want it on demand. should we lint the files qujickly before runnuing or on package creation even"
- 16:07 "well while were at grab the plub in fot json jsonl csv html might as well grab a md formatteer maybe also markdownit or something to go md-html and back and pretty sure thats the main file types we are dealing with, or get the surreal lsp and sql"
- 16:08 "we did have a tolbox at point" / "idk wgere it went"
- 16:19 (on the 2026-12-02 removal of the tool hub) "yes i was frustrated lol and there was an explosion of container creep.. I was in tear it all fucking down and then. Whatever ends up broken well fix it. mood I wasn't particularly fond of that deployment anyways."
- 16:22 "I will want these to be able to be called independently."
- 16:22 "So this is the one place where I'm going to say if you want to create a 2nd worker. You can."
- 16:22 "Just make it a. Don't make it like a worker per se. Negative environment. Alpine fucking container with a. Actual Linux base. That way. It's not a Go worker or a Rust worker, a Python worker. It's an environment in which anything can be installed."
- 16:22 "With a go router."
- 16:22 link only: https://github.com/danielgtaylor/huma/blob/main/README.md (named as the router; not confirmed as a decision)
- 16:23 "Try different repair tools so if we get a different result, but that is also why we're keeping the original. We can work from the fucking lossy one, as long as I have the original reference back to."
- 16:25 "Like I said, we might. There will always be one offs or something that's different. One particular variation of the file is better served or repaired with 1 tool, or better parsed with one tool or better OCR, D with one tool. But then if you switch over to it, different format of that or different dialect or whatever, it might get a completely different result. So to lock yourself into a particular tool. When they're small, cheap and easy. This doesn't make sense. Run a couple really quick. Decide on the best one for that particular use case. We know which one is best, but we also have others to call on for the next task because the next task when we do like an XML, that's for. Something else? I don't know what else it would be used for, but if it's something else. It might give a completely different result."
- 16:26 "NOTHING SHOULD BE FUCKING HARDWIRED"
- 16:26 "FROM THE BEGING THIS WAS A MODULE TOOLBOX FOR PROCCING DATA"

## Current state (facts, not decisions)
- Lint: `POST` and `GET /v1/sms/sources/{id}/lint` (strict lxml read). Both SMS backups pass: November 9,841 records in 31 s; October 9,263 in 26 s. The result is stored in `.PACK/lint.json`.
- Repair: `POST /v1/sms/sources/{id}/repair`. The original is kept as `<name>.bak`, the repaired XML takes the original name, and the result is stored in `.PACK/repair.json`. Tested only on a small broken sample, where a bare `&` was dropped. Never run on a real file.
- Open, not decided: base image, whether the environment sits behind the platform API or exposes its own routes, and the router choice. Open work is tracked in Stele, not here.

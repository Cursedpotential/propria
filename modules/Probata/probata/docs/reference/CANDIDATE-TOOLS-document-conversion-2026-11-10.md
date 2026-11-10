# Candidate tools: document conversion (noted 2026-11-10)

> _Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner, 15:06: "Make note of the other applications too, as they may
> [be] handy for a different test down the road."_

The owner pasted these while choosing how reports become PDFs. **None has been evaluated**: the descriptions are the
projects' own one-line summaries as pasted, not findings. Pandoc is the tool chosen for the shared Markdown-to-PDF
conversion (a platform tool, not a Geo Data feature); the rest are kept here for later tests.

| Project | Its own description | Possible use here | Status |
|---|---|---|---|
| [gastongouron/ironpress](https://github.com/gastongouron/ironpress) | Pure Rust PDF converter, no browser, no external dependencies. Supports HTML with inline CSS, Markdown, and document conversion with a built-in layout engine. | A second Markdown/HTML-to-PDF engine with nothing to install beside it | Not evaluated |
| [xberg-io/html-to-markdown](https://github.com/xberg-io/html-to-markdown) | Turn messy, real-world HTML into clean Markdown, from every major language. | HTML exports and saved pages into Markdown for context and search (sibling of the `extract.html_text` tools) | Not evaluated |
| [clockless-org/html-anything](https://github.com/clockless-org/html-anything) | Turn any file into a beautiful, interactive, shareable HTML: WhatsApp logs, PDFs, transcripts, code, anything. | Readable HTML views of message logs and transcripts | Not evaluated |
| [fredysomy/MarkdownIt](https://github.com/fredysomy/MarkdownIt) | Efficient Code Editor to live render Markdown and save. | A Markdown editor with live preview, if reports become editable | Not evaluated |
| [ZhgChgLi/ZMarkupParser](https://github.com/ZhgChgLi/ZMarkupParser) | A pure-Swift library that converts HTML strings into NSAttributedString with customized styles and tags. | Apple-platform apps only; no use on the current stack | Not evaluated |

Also from the same list: the GitHub topic page [html-converter](https://github.com/topics/html-converter), a starting point for more of the same.

Other PDF routes looked at the same day (from their documentation and search results, not tested): WeasyPrint
(HTML and CSS to PDF; attachments, PDF/A-3), fpdf2 (pages built in code; attachments, XMP metadata, repeating table
headings), Typst (typesetting program; a PDF engine pandoc can drive), ReportLab (pages built in code).

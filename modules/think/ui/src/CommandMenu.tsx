import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { tool } from "./bridge";
import type { Command, CommandTarget, ToolArguments } from "./model";
import { COMMANDS, WORKFLOW_PRESETS } from "./model";

const errorText = (error: unknown) => error instanceof Error ? error.message : String(error);

// Searchable, dark, minimal command menu. Opened from the header (/menu button).
// Clicking a command reports it to the shell: operations run through Think code
// mode, presets pre-fill the run editor, actions are handled by the shell.
export interface CommandMenuProps {
  open: boolean;
  onToggle: () => void;
  onCommand: (command: Command) => void;
}

export function CommandMenu({ open, onToggle, onCommand }: CommandMenuProps) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const [commands, setCommands] = useState<Command[]>(COMMANDS);

  // think.commands_list is CodeOnly and read-only: discover it through the same
  // bridge reads as the graph tools, falling back to the bundled registry when
  // the host cannot reach it.
  useEffect(() => {
    if (!open) return;
    let mounted = true;
    (async () => {
      try {
        const fetched = await tool<{ commands: unknown[] }>("think.commands_list", {});
        if (mounted && Array.isArray(fetched.commands) && fetched.commands.length > 0) {
          setCommands(fetched.commands as unknown as Command[]);
        }
      } catch {
        setCommands(COMMANDS);
      }
    })();
    return () => { mounted = false; };
  }, [open]);

  const term = query.toLowerCase().trim();
  const found = useMemo(() => commands.filter((command) =>
    term ? [command.name, command.description, command.category]
      .some((value) => value.toLowerCase().includes(term)) :
    true), [commands, term]);

  useEffect(() => {
    if (!open || !inputRef.current) return;
    inputRef.current.focus();
  }, [open]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!open) return;
      if (event.key === "Escape") { onToggle(); return; }
      if (event.key === "Enter" && found.length === 1) {
        event.preventDefault();
        onCommand(found[0]);
        onToggle();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, found, onToggle, onCommand]);

  const runCommand = useCallback((command: Command) => {
    onToggle();
    onCommand(command);
  }, [onToggle, onCommand]);

  if (!open) return null;

  return (
    <section className="command-menu" aria-label="Think commands">
      <button className="command-close" aria-label="Close command menu" onClick={onToggle}>✕</button>
      <h2>Command menu</h2>
      <p className="muted compact">Type to filter · Enter runs the top result · Esc closes</p>
      <div className="command-search">
        <input ref={inputRef} autoFocus type="search" placeholder="Run a command… (/think, /sequential, /graph, /resume, /menu …)"
          value={query} onChange={(event) => setQuery(event.target.value)} maxLength={200} />
        <span className="muted compact">{found.length} {found.length === 1 ? "result" : "results"}</span>
      </div>
      <ul className="command-list">
        {found.length === 0 && <li className="command-empty">No matching commands.</li>}
        {found.map((command) => (
          <li key={command.name} className="command-item">
            <button className="command-button" onClick={() => runCommand(command)}>
              <span className="command-name">{command.name}</span>
              <span className="command-kind">{command.target.kind}</span>
              <span className="command-description">{command.description}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

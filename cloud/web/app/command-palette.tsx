"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, Search, X } from "lucide-react";

export type Command = { label: string; action: () => void; disabled?: boolean };

export default function CommandPalette({ commands }: { commands: Command[] }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);
  const matches = commands.filter(command => command.label.toLowerCase().includes(query.toLowerCase()));
  function open() {
    setQuery("");
    setIndex(0);
    dialog.current?.showModal();
  }
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (dialog.current?.open) dialog.current.close();
        else open();
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  function run(command?: Command) {
    if (!command || command.disabled) return;
    dialog.current?.close();
    command.action();
  }
  return <>
    <button ref={trigger} className="command-trigger" aria-label="Open command palette" onClick={open}>
      <Search size={16}/><span>Find a command</span><kbd>⌘ K</kbd>
    </button>
    <dialog ref={dialog} className="palette" aria-label="Command palette" onClose={() => trigger.current?.focus()}>
      <div className="palette-search">
        <Search size={19}/>
        <input aria-label="Search commands" placeholder="Search pages and actions…" value={query} autoFocus
          onChange={event => {setQuery(event.target.value); setIndex(0);}}
          onKeyDown={event => {
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
              event.preventDefault();
              setIndex(current => Math.max(0, Math.min(matches.length - 1, current + (event.key === "ArrowDown" ? 1 : -1))));
            } else if (event.key === "Enter") { event.preventDefault(); run(matches[index]); }
          }}/>
        <button className="icon" onClick={() => dialog.current?.close()} aria-label="Close command palette"><X size={18}/></button>
      </div>
      <div className="palette-results">
        {matches.map((command, i) => <button className={i === index ? "highlight" : ""} disabled={command.disabled}
          key={command.label} onClick={() => run(command)}>{command.label}<ArrowRight size={15}/></button>)}
        {!matches.length && <p>No matching commands.</p>}
      </div>
      <div className="palette-hint"><kbd>↑ ↓</kbd> Select <kbd>↵</kbd> Run <kbd>Esc</kbd> Close</div>
    </dialog>
  </>;
}

import { FormEvent, useState } from "react";
import type { Website } from "../../types";

type Props = {
  websites: Website[];
  active?: Website;
  busy: boolean;
  errorMessage?: string;
  onIngest: (url: string) => void;
  onSelect: (website: Website) => void;
  onDelete: (website: Website) => void;
};

const dot: Record<string, string> = { completed: "bg-emerald-500", failed: "bg-red-500" };
const statusLabel: Record<string, string> = { pending: "Queued", crawling: "Crawling", processing: "Indexing", completed: "Ready", failed: "Failed" };

export function WebsitePanel({ websites, active, busy, errorMessage, onIngest, onSelect, onDelete }: Props) {
  const [url, setUrl] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const trimmedUrl = url.trim();
    if (trimmedUrl) onIngest(trimmedUrl);
  };

  return (
    <aside className="w-full border-b border-slate-900/10 bg-white px-5 py-6 lg:sticky lg:top-0 lg:h-screen lg:w-80 lg:shrink-0 lg:overflow-y-auto lg:border-b-0 lg:border-r">
      <p className="text-base font-semibold text-slate-900">AI Chatbot</p>
      <p className="mt-1 text-sm leading-5 text-slate-500">Add a website, then ask questions answered from its own pages</p>

      <form onSubmit={submit} className="mt-8">
        <label className="text-sm font-medium text-slate-700" htmlFor="url">Website URL</label>
        <input id="url" type="url" required value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://example.com" className="mt-2 h-10 w-full rounded-lg border border-slate-900/15 px-3 text-sm outline-none transition-colors focus:border-cyan-700 focus:ring-2 focus:ring-cyan-700/20" />
        <button disabled={busy} className="mt-3 h-10 w-full rounded-lg bg-cyan-700 px-4 text-sm font-medium text-white transition-colors hover:bg-cyan-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-700 disabled:cursor-not-allowed disabled:opacity-60">
          {busy ? "Queueing…" : "Add website"}
        </button>
      </form>

      <h2 className="mt-8 text-sm font-medium text-slate-700">Websites</h2>
      <div className="mt-2 space-y-1">
        {errorMessage && <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm leading-5 text-amber-800">{errorMessage}</p>}
        {websites.length === 0 && !errorMessage && <p className="rounded-lg border border-dashed border-slate-900/15 p-4 text-sm text-slate-500">No websites yet</p>}
        {websites.map((website) => {
          const selected = active?.id === website.id;
          return (
            <div key={website.id} className={`rounded-lg border transition-colors ${selected ? "border-slate-900/10 bg-slate-100" : "border-transparent hover:bg-slate-50"}`}>
              <button onClick={() => onSelect(website)} aria-current={selected} className="w-full rounded-lg px-3 py-2 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-cyan-700">
                <span className="flex items-center gap-2">
                  <span className={`h-2 w-2 shrink-0 rounded-full ${dot[website.status] ?? "bg-amber-500"}`} aria-hidden />
                  <span className="truncate text-sm font-medium text-slate-800">{website.domain}</span>
                  <span className="ml-auto shrink-0 text-xs text-slate-500">{statusLabel[website.status] ?? website.status}</span>
                </span>
                <span className="mt-1 block truncate pl-4 font-mono text-xs tabular-nums text-slate-500">
                  {website.status === "completed" ? `${website.pages_count} pages · ${website.chunks_count} chunks` : website.processing_step}
                </span>
                {website.status === "failed" && website.error_message && <span className="mt-1 block pl-4 text-xs leading-4 text-red-700">{website.error_message}</span>}
              </button>
              {selected && (
                <button onClick={() => { if (confirm(`Delete ${website.domain} and its chat history?`)) onDelete(website); }} className="mb-2 ml-7 rounded text-xs font-medium text-red-700 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-red-700">
                  Delete website
                </button>
              )}
            </div>
          );
        })}
      </div>
    </aside>
  );
}

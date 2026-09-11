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

export function WebsitePanel({ websites, active, busy, errorMessage, onIngest, onSelect, onDelete }: Props) {
  const [url, setUrl] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const trimmedUrl = url.trim();
    if (trimmedUrl) onIngest(trimmedUrl);
  };

  return (
    <aside className="w-full border-b border-slate-200 bg-white p-5 lg:min-h-screen lg:w-[360px] lg:border-b-0 lg:border-r lg:p-7">
      <div className="mb-10">
        <div className="mb-5 flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-cyan-700 font-bold text-white">AI</div>
          <div>
            <p className="text-xl font-bold text-slate-900">AI Chatbot</p>
            <p className="text-xs text-slate-500">Website assistant</p>
          </div>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-950">Any Website Assistant</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">Enter a website URL and let the AI learn from its content.</p>
      </div>

      <form onSubmit={submit} className="space-y-3">
        <label className="text-sm font-medium text-slate-700" htmlFor="url">Website URL</label>
        <input id="url" type="url" required value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://example.com" className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none ring-cyan-600 focus:ring-2" />
        <button disabled={busy} className="w-full rounded-lg bg-cyan-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-cyan-800 disabled:cursor-not-allowed disabled:opacity-60">
          {busy ? "Queueing…" : "Submit"}
        </button>
      </form>

      <div className="mt-8">
        <label className="text-sm font-medium text-slate-700">History</label>
        <div className="mt-3 space-y-2">
          {errorMessage && <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm leading-5 text-amber-800">{errorMessage}</p>}
          {websites.length === 0 && !errorMessage && <p className="rounded-lg border border-dashed border-slate-300 p-4 text-sm text-slate-500">No website has been processed yet.</p>}
          {websites.map((website) => (
            <button key={website.id} onClick={() => onSelect(website)} className={`w-full rounded-lg border p-3 text-left transition ${active?.id === website.id ? "border-cyan-600 bg-cyan-50" : "border-slate-200 hover:border-slate-300"}`}>
              <div className="flex justify-between gap-2">
                <span className="truncate text-sm font-medium text-slate-800">{website.domain}</span>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${website.status === "completed" ? "bg-emerald-100 text-emerald-700" : website.status === "failed" ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-700"}`}>{website.status}</span>
              </div>
              <p className="mt-1 truncate text-xs text-slate-500">{website.processing_step || `${website.pages_count} pages · ${website.chunks_count} chunks`}</p>
              {active?.id === website.id && <span onClick={(event) => { event.stopPropagation(); if (confirm(`Delete ${website.domain}?`)) onDelete(website); }} className="mt-2 inline-block text-xs font-medium text-red-600 hover:underline">Delete website</span>}
            </button>
          ))}
        </div>
      </div>
    </aside>
  );
}

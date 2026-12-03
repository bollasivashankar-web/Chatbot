import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import type { Message, Website } from "../../types";

type Props = { website?: Website; messages: Message[]; sending: boolean; onSend: (question: string) => void };

const Key = ({ children }: { children: string }) => <kbd className="rounded border border-slate-900/15 bg-white px-1 font-mono text-[11px] text-slate-600">{children}</kbd>;

export function ChatWindow({ website, messages, sending, onSend }: Props) {
  const [question, setQuestion] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const ready = website?.status === "completed";
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (question.trim().length >= 3 && ready && !sending) { onSend(question.trim()); setQuestion(""); }
  };
  const keyboard = (event: KeyboardEvent<HTMLTextAreaElement>) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); submit(event); } };

  return (
    <main className="flex min-h-[70vh] min-w-0 flex-1 flex-col bg-slate-50 lg:h-screen">
      <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-slate-900/10 bg-white px-6 lg:px-10">
        <h1 className="truncate text-base font-medium text-slate-900">{website ? website.domain : "No website selected"}</h1>
        {website && !ready && <span className="shrink-0 text-sm text-slate-500">{website.status === "failed" ? "Indexing failed" : website.processing_step || "Processing"}</span>}
      </header>

      <section className="flex-1 overflow-y-auto px-6 py-8 lg:px-10">
        <div className="mx-auto max-w-3xl space-y-6">
          {messages.length === 0 && (
            <div className="mt-16 max-w-md">
              <h2 className="text-lg font-medium text-slate-900">{ready ? `Ask anything about ${website?.domain}` : "Add a website to start"}</h2>
              <p className="mt-2 text-sm leading-6 text-slate-500">Answers come from the site's own pages, with links to each source. When the site has nothing on a question, the reply says so and is marked as general guidance.</p>
            </div>
          )}
          {messages.map((message, index) => message.role === "user" ? (
            <article key={index} className="flex justify-end">
              <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl bg-slate-900 px-4 py-3 text-sm leading-6 text-white">{message.content}</p>
            </article>
          ) : (
            <article key={index} className="max-w-[85%] rounded-2xl border border-slate-900/10 bg-white px-5 py-4 text-sm leading-6 text-slate-700 shadow-[0_1px_2px_rgba(0,0,0,0.05)]">
              <p className="whitespace-pre-wrap">{message.content}</p>
              {message.sources?.length ? (
                <ol className="mt-4 space-y-1 border-t border-slate-900/10 pt-3">
                  {message.sources.map((source, number) => (
                    <li key={`${source.url}-${source.heading}`} className="flex gap-2 text-xs leading-5">
                      <span className="w-5 shrink-0 font-mono tabular-nums text-slate-400">[{number + 1}]</span>
                      <a className="min-w-0 truncate text-cyan-800 hover:underline" target="_blank" rel="noreferrer" href={source.url} title={source.url}>
                        {source.title || source.url}{source.heading ? <span className="text-slate-500"> · {source.heading}</span> : null}
                      </a>
                    </li>
                  ))}
                </ol>
              ) : null}
            </article>
          ))}
          {sending && <p className="text-sm text-slate-500">Searching the site's pages…</p>}
          <div ref={bottom} />
        </div>
      </section>

      <form onSubmit={submit} className="shrink-0 border-t border-slate-900/10 bg-white px-6 py-4 lg:px-10">
        <div className="mx-auto max-w-3xl">
          <div className="flex gap-2 rounded-xl border border-slate-900/15 bg-white p-2 transition-colors focus-within:border-cyan-700 focus-within:ring-2 focus-within:ring-cyan-700/20">
            <textarea aria-label="Question" rows={2} value={question} onKeyDown={keyboard} onChange={(event) => setQuestion(event.target.value)} disabled={!ready || sending} placeholder={ready ? "Ask about this website" : "Select a ready website to chat"} className="min-h-[44px] flex-1 resize-none border-0 bg-transparent px-2 py-1 text-sm outline-none" />
            <button disabled={question.trim().length < 3 || !ready || sending} className="self-end rounded-lg bg-cyan-700 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-cyan-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-700 disabled:cursor-not-allowed disabled:opacity-50">Send</button>
          </div>
          <p className="mt-2 text-xs text-slate-500"><Key>Enter</Key> to send · <Key>Shift</Key> + <Key>Enter</Key> for a new line</p>
        </div>
      </form>
    </main>
  );
}

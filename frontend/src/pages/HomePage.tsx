import { useEffect, useRef, useState } from "react";
import { isAxiosError } from "axios";
import { askWebsite } from "../api/chatApi";
import { deleteWebsite, getChatHistory, getWebsite, ingestWebsite, listWebsites } from "../api/websiteApi";
import { ChatWindow } from "../components/chatbot/ChatWindow";
import { WebsitePanel } from "../components/website/WebsitePanel";
import type { Message, Website } from "../types";

const errorText = (error: unknown) => {
  if (isAxiosError(error)) {
    if (!error.response) return "Cannot reach the FastAPI backend. Start it from backend with: python -m uvicorn app.main:app --reload";
    const detail = error.response.data && typeof error.response.data === "object" && "detail" in error.response.data ? error.response.data.detail : undefined;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && typeof detail[0]?.msg === "string") return detail[0].msg;
  }
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
};

export function HomePage() {
  const [websites, setWebsites] = useState<Website[]>([]); const [active, setActive] = useState<Website>(); const [messages, setMessages] = useState<Message[]>([]); const [busy, setBusy] = useState(false); const [sending, setSending] = useState(false); const [loadError, setLoadError] = useState<string>(); const timer = useRef<number | undefined>(undefined);
  const refresh = async () => { const items = await listWebsites(); setWebsites(items); setLoadError(undefined); setActive(current => current ? items.find(item => item.id === current.id) || items[0] : items.find(item => item.status === "completed") || items[0]); };
  useEffect(() => { refresh().catch(error => setLoadError(errorText(error))); return () => clearInterval(timer.current); }, []);
  useEffect(() => {
    if (!active) { setMessages([]); return; }
    getChatHistory(active.id).then(setMessages).catch(error => setLoadError(errorText(error)));
  }, [active?.id]);
  useEffect(() => { clearInterval(timer.current); if (active && !["completed", "failed"].includes(active.status)) timer.current = window.setInterval(() => getWebsite(active.id).then((item) => { setActive(item); setWebsites(items => items.map(old => old.id === item.id ? item : old)); }).catch(() => undefined), 2500); return () => clearInterval(timer.current); }, [active?.id, active?.status]);
  const ingest = async (url: string) => { setBusy(true); try { const result = await ingestWebsite(url); await refresh(); const item = await getWebsite(result.website_id); setActive(item); setMessages([]); } catch (error) { const message = errorText(error); setLoadError(message); alert(message); } finally { setBusy(false); } };
  const send = async (question: string) => { if (!active) return; setMessages(items => [...items, { role: "user", content: question }]); setSending(true); try { const reply = await askWebsite(active.id, question); setMessages(items => [...items, { role: "assistant", content: reply.answer, sources: reply.sources }]); } catch (error) { setMessages(items => [...items, { role: "assistant", content: errorText(error) }]); } finally { setSending(false); } };
  const remove = async (website: Website) => { try { await deleteWebsite(website.id); setMessages([]); await refresh(); } catch (error) { alert(errorText(error)); } };
  return <div className="min-h-screen lg:flex"><WebsitePanel websites={websites} active={active} busy={busy} errorMessage={loadError} onIngest={ingest} onSelect={(website) => { setActive(website); }} onDelete={remove}/><ChatWindow website={active} messages={messages} sending={sending} onSend={send}/></div>;
}

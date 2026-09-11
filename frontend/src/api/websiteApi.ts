import { client } from "./client";
import type { Message, Website } from "../types";
export const listWebsites = async () => (await client.get<Website[]>("/api/websites")).data;
export const ingestWebsite = async (url: string) => (await client.post<{website_id: string}>("/api/websites/ingest", { url })).data;
export const getWebsite = async (id: string) => (await client.get<Website>(`/api/websites/${id}`)).data;
export const getChatHistory = async (websiteId: string) => (await client.get<Message[]>(`/api/websites/${websiteId}/messages`)).data;
export const deleteWebsite = async (id: string) => { await client.delete(`/api/websites/${id}`); };

import { client } from "./client";
import type { ChatResponse } from "../types";
export const askWebsite = async (websiteId: string, question: string) => (await client.post<ChatResponse>("/api/chat", { website_id: websiteId, question })).data;

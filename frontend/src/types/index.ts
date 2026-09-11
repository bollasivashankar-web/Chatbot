export type Website = { id: string; base_url: string; normalized_url: string; domain: string; status: string; processing_step?: string; pages_count: number; chunks_count: number; error_message?: string };
export type Source = { title?: string; heading?: string; url: string };
export type ChatResponse = { answer: string; sources: Source[]; retrieval: { candidates_count: number; reranked_count: number; top_score?: number } };
export type Message = { id?: string; role: "user" | "assistant"; content: string; sources?: Source[]; created_at?: string };

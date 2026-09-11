create table public.chat_messages (
  id uuid primary key default gen_random_uuid(),
  website_id uuid not null references public.websites(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null check (length(trim(content)) > 0),
  sources jsonb not null default '[]'::jsonb check (jsonb_typeof(sources) = 'array'),
  created_at timestamptz not null default now()
);

create index chat_messages_website_created_idx
  on public.chat_messages (website_id, created_at, id);

alter table public.chat_messages enable row level security;

grant select, insert, delete on public.chat_messages to service_role;

-- Mr Chhote chat memory — Supabase me ek baar chalao.
-- Supabase Dashboard -> SQL Editor -> ye poora paste karke Run dabao.
-- (DATABASE_URL wala tareeka use karo to ye chalane ki zaroorat nahi,
--  app table khud bana leti hai.)

create table if not exists public.mc_chats (
  id text primary key,
  user_id text not null,
  title text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table if not exists public.mc_messages (
  id bigint generated always as identity primary key,
  chat_id text not null references public.mc_chats(id) on delete cascade,
  role text,
  text text,
  created_at timestamptz default now()
);

create index if not exists mc_chats_user_idx
  on public.mc_chats (user_id, updated_at desc);
create index if not exists mc_messages_chat_idx
  on public.mc_messages (chat_id, id);

-- App service-role key se aati hai, isliye RLS on rakhna safe hai:
-- aam public (anon) ko kuch nahi dikhega.
alter table public.mc_chats enable row level security;
alter table public.mc_messages enable row level security;

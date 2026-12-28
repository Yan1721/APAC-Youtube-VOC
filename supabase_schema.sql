-- Run this SQL in Supabase -> SQL Editor.
create table if not exists public.channels (
  channel_id text primary key,
  country text not null,
  channel_name text not null,
  handle text,
  last_video_scan_at timestamptz,
  initial_backfill_complete boolean not null default false,
  updated_at timestamptz default now()
);

create table if not exists public.videos (
  video_id text primary key,
  country text not null,
  channel_id text not null references public.channels(channel_id),
  channel_name text not null,
  title text not null,
  description text,
  published_at timestamptz,
  video_url text not null,
  updated_at timestamptz default now()
);
create index if not exists videos_published_at_idx on public.videos(published_at);
create index if not exists videos_channel_id_idx on public.videos(channel_id);

create table if not exists public.comments (
  comment_id text primary key,
  parent_comment_id text,
  video_id text not null references public.videos(video_id),
  country text not null,
  channel_id text not null,
  channel_name text not null,
  video_title text,
  video_url text,
  comment_type text not null check (comment_type in ('一级评论','回复')),
  author_name text,
  text text,
  like_count integer default 0,
  published_at timestamptz,
  updated_at timestamptz,
  collected_at timestamptz default now()
);
create index if not exists comments_video_id_idx on public.comments(video_id);
create index if not exists comments_parent_comment_id_idx on public.comments(parent_comment_id);
create index if not exists comments_published_at_idx on public.comments(published_at);

create table if not exists public.video_states (
  video_id text primary key references public.videos(video_id),
  last_top_comment_published_at timestamptz,
  last_checked_at timestamptz,
  status text,
  last_error text
);

-- Recommended: keep all tables private; the collector uses the service-role key
-- only in GitHub Actions secrets. Do not expose that key in browser code.
alter table public.channels enable row level security;
alter table public.videos enable row level security;
alter table public.comments enable row level security;
alter table public.video_states enable row level security;

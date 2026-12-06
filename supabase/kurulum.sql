-- Tarım Radar · Supabase veritabanı kurulumu
-- Supabase panelinde: SQL Editor → New query → bu dosyanın tamamını yapıştır → Run

create table if not exists public.parseller (
  id            text primary key,
  user_id       uuid not null default auth.uid() references auth.users (id) on delete cascade,
  ad            text not null,
  halka         jsonb not null,            -- tarla sınırı: [[boylam, enlem], ...]
  lat           double precision not null,
  lon           double precision not null,
  alan          double precision not null, -- dekar
  toprak        text not null,             -- kumlu | tinli | killi_tinli | killi
  yontem        text not null,             -- damla | yagmurlama | salma
  ekim          text not null,             -- "AA-GG"
  doku          jsonb,                     -- {kum, mil, kil} yüzde
  toprak_kaynak text,
  guncelleme    timestamptz not null default now()
);

create index if not exists parseller_user_idx on public.parseller (user_id);

-- Satır güvenliği: herkes yalnızca kendi parsellerini görür ve değiştirir
alter table public.parseller enable row level security;

drop policy if exists "parsel_oku"   on public.parseller;
drop policy if exists "parsel_ekle"  on public.parseller;
drop policy if exists "parsel_guncelle" on public.parseller;
drop policy if exists "parsel_sil"   on public.parseller;

create policy "parsel_oku"      on public.parseller for select using (auth.uid() = user_id);
create policy "parsel_ekle"     on public.parseller for insert with check (auth.uid() = user_id);
create policy "parsel_guncelle" on public.parseller for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "parsel_sil"      on public.parseller for delete using (auth.uid() = user_id);

-- ===== WhatsApp bildirimleri =====
-- Kullanıcı profili: telefon ve açık rıza (KVKK)
create table if not exists public.profiller (
  user_id        uuid primary key default auth.uid() references auth.users (id) on delete cascade,
  telefon        text,
  whatsapp_onay  boolean not null default false,
  onay_tarihi    timestamptz,
  guncelleme     timestamptz not null default now()
);
alter table public.profiller enable row level security;
drop policy if exists "profil_oku" on public.profiller;
drop policy if exists "profil_ekle" on public.profiller;
drop policy if exists "profil_guncelle" on public.profiller;
drop policy if exists "profil_sil" on public.profiller;
create policy "profil_oku"      on public.profiller for select using (auth.uid() = user_id);
create policy "profil_ekle"     on public.profiller for insert with check (auth.uid() = user_id);
create policy "profil_guncelle" on public.profiller for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "profil_sil"      on public.profiller for delete using (auth.uid() = user_id);

-- Gönderilen bildirimler: aynı sulama için ikinci mesajı engeller (yalnızca sunucu yazar)
create table if not exists public.bildirimler (
  user_id        uuid not null references auth.users (id) on delete cascade,
  parsel_id      text not null references public.parseller (id) on delete cascade,
  sulama_tarihi  date not null,
  gonderim       timestamptz not null default now(),
  primary key (user_id, parsel_id, sulama_tarihi)
);
alter table public.bildirimler enable row level security;
drop policy if exists "bildirim_oku" on public.bildirimler;
create policy "bildirim_oku" on public.bildirimler for select using (auth.uid() = user_id);

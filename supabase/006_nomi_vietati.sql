-- Aggiornamento 006: niente nomi utente offensivi.
-- Si può rieseguire senza danni. Per aggiungere parole basta inserirle in public.nomi_vietati.

create table if not exists public.nomi_vietati (
  parola text primary key,
  intera boolean not null default false   -- true = vietata solo come nome intero (evita falsi allarmi)
);
alter table public.nomi_vietati enable row level security;   -- nessuno la legge dal sito

-- Normalizza: minuscole, 0→o 1→i 3→e 4→a 5→s 7→t, via punti e trattini bassi, lettere doppie unite
create or replace function public.normalizza_nome(p text) returns text
language sql immutable as $$
  select regexp_replace(
           translate(lower(coalesce(p, '')), '013457@$_.', 'oieastas'),
           '(.)\1+', '\1', 'g')
$$;

insert into public.nomi_vietati (parola, intera) values
  -- insulti razziali, omofobi e simili
  ('negro', false), ('negra', false), ('negri', false), ('negre', false), ('nigga', false), ('nigger', false),
  ('frocio', false), ('froci', false), ('ricchione', false), ('recchione', false), ('culattone', false),
  ('faggot', false), ('fag', true), ('frosc', false), ('handicappato', false), ('mongoloide', false),
  ('mongoloid', false), ('retard', false), ('ritardato', false), ('hitler', false), ('nazi', true),
  ('pedofilo', false), ('pedo', true), ('kkk', true), ('zingaro', false),
  -- volgarità
  ('cazzo', false), ('cazzi', false), ('minchia', false), ('stronzo', false), ('stronza', false),
  ('coglione', false), ('coglioni', false), ('vaffanculo', false), ('fanculo', false), ('merda', false),
  ('puttana', false), ('puttane', false), ('troia', false), ('zoccola', false), ('mignotta', false),
  ('bastardo', false), ('sborra', false), ('pompino', false), ('figa', true), ('fica', true),
  ('suca', true), ('succhiamelo', false), ('culo', true), ('pene', true), ('vagina', false),
  ('fuck', false), ('shit', false), ('bitch', false), ('cunt', false), ('whore', false), ('slut', false),
  ('dick', true), ('porn', false), ('sesso', true), ('sex', true),
  -- bestemmie
  ('porcodio', false), ('diocane', false), ('dioporco', false), ('diobestia', false), ('diomerda', false),
  ('porcamadonna', false), ('madonnaputtana', false), ('diocan', false), ('porcodi', false)
on conflict (parola) do nothing;

-- true se il nome è accettabile
create or replace function public.nome_consentito(p_name text) returns boolean
language sql stable security definer set search_path = public as $$
  select not exists (
    select 1 from public.nomi_vietati v
    where case when v.intera
               then public.normalizza_nome(p_name) = public.normalizza_nome(v.parola)
               else position(public.normalizza_nome(v.parola) in public.normalizza_nome(p_name)) > 0 end)
$$;

-- Blocca i nomi vietati: alla registrazione il nome resta vuoto (lo sceglie al primo accesso),
-- quando lo cambia riceve un errore.
create or replace function public.blocca_nomi_vietati() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.username is not null and not public.nome_consentito(new.username) then
    if tg_op = 'INSERT' then
      new.username := null;
    else
      raise exception 'nome_non_consentito' using hint = 'Scegli un nome diverso';
    end if;
  end if;
  return new;
end $$;
revoke execute on function public.blocca_nomi_vietati() from public, anon, authenticated;

drop trigger if exists profiles_nomi_vietati on public.profiles;
create trigger profiles_nomi_vietati before insert or update of username on public.profiles
  for each row execute function public.blocca_nomi_vietati();

-- Il controllo "nome libero?" ora dice no anche ai nomi vietati
create or replace function public.username_available(p_name text) returns boolean
language sql stable security definer set search_path = public as $$
  select p_name ~ '^[A-Za-z0-9_.]{3,20}$'
     and public.nome_consentito(p_name)
     and not exists (select 1 from public.profiles where lower(username) = lower(p_name))
$$;
grant execute on function public.username_available(text) to anon, authenticated;

-- Pulizia dei nomi già registrati: chi ha un nome vietato dovrà sceglierne un altro al prossimo accesso
update public.profiles set username = null
where username is not null and not public.nome_consentito(username)
  and not is_admin;

-- 006: PIF-uri din alte surse decât lista Guvernului (10 decembrie 2026)
-- Datele țintă din contractele CfD, termenele anunțate de firme și punerile sub tensiune, legate de ATR-uri.
-- Nu schimbă nimic din `atr`: PIF-ul din listă (data_pif, pif_text) rămâne cel al operatorului. Datele din alte
-- surse stau separat și apar mereu cu tipul și linkul lor.
-- Definițiile și limitele: docs/decizii/2026-12-09_radar-termene.md. Descriere: backend/schema.md.
-- (005 e rezervat pentru ramura backend/harta-construit.)

-- O dată dintr-o sursă externă, cu legătura (după nume) la un ATR din listă.
--   cfd_data_tinta      = data țintă din lista câștigătorilor CfD; acoperă doar `mw_acoperit`, nu tot ATR-ul
--   declaratie_companie = termen anunțat de firmă (comunicat, presă)
--   pus_sub_tensiune    = o parte din parc a fost pusă sub tensiune; e doar o notă, nu face ATR-ul „construit”
-- `data` e ultima zi a perioadei: precizie 'luna' → ultima zi a lunii, 'trimestru' → ultima zi a trimestrului
-- (T4 2027 → 31.12.2027), ca un termen să fie „trecut” abia după ce s-a terminat toată perioada.
CREATE TABLE pif_alte_surse (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    atr_id              bigint REFERENCES atr (id) ON DELETE SET NULL,   -- NULL: nu am găsit exact un ATR
    numar_atr           text NOT NULL,
    cui                 text,
    titular             text NOT NULL,
    judet               text,                                            -- cum apare în sursă (ex. „Arad”)
    mw_atr              numeric(9, 3),                                   -- MW-ul ATR-ului, după sursă
    tip_sursa           text NOT NULL
                        CHECK (tip_sursa IN ('cfd_data_tinta', 'declaratie_companie', 'pus_sub_tensiune')),
    data                date NOT NULL,
    precizie            text NOT NULL CHECK (precizie IN ('zi', 'luna', 'trimestru')),
    mw_acoperit         numeric(9, 3) CHECK (mw_acoperit >= 0),          -- MW la care se referă data
    sursa_url           text NOT NULL CHECK (sursa_url ~ '^https?://'),
    sursa_publicata_la  date,
    potrivire           text NOT NULL,                                   -- cum am legat linia de ATR (ex. „nume”)
    cui_confirmat       boolean NOT NULL,
    nota                text
);

CREATE INDEX pif_alte_surse_atr_idx ON pif_alte_surse (atr_id);

-- Radarul, cu datele din alte surse. CREATE OR REPLACE păstrează coloanele din 004 în aceeași ordine și adaugă
-- patru la final, ca nimic din ce citește vederea să nu se strice:
--   data_cfd, mw_cfd  = data țintă CfD (cea mai târzie, dacă sunt mai multe) și MW acoperiți (suma)
--   alte_surse        = toate datele legate de ATR, ca listă JSON {tip, data, precizie, mw, url, nota}, după dată
--   conflict_surse    = sursele de termen (PIF estimat din listă, data CfD, data anunțată de firmă) nu sunt de acord
--                       dacă termenul a trecut: una e înainte de azi, alta e azi sau mai târziu
--
-- Semnalul, în ordinea priorității (definițiile: docs/decizii/2026-12-09_radar-termene.md):
--   anulat, construit, pif_depasit_dar_cfd, pif_depasit_neverificat, pif_depasit_santier, pif_depasit_teren_gol,
--   in_termen, termen_alta_sursa, alta_sursa_depasita, fara_pif
-- in_termen cere un PIF estimat în listă, iar termen_alta_sursa și alta_sursa_depasita cer ca lista să nu aibă
-- niciunul, deci ordinea dintre ele nu contează. Termenele din alte surse sunt doar CfD și anunțurile firmelor;
-- o punere sub tensiune nu e un termen, dar blochează alta_sursa_depasita (ceva s-a construit).
--
-- ATENȚIE (ca în 004): o migrare viitoare care reface v_atr cu DROP VIEW trebuie să șteargă întâi v_radar_termene
-- și s-o refacă în același fișier, în varianta de aici. Nu folosiți CASCADE.
CREATE OR REPLACE VIEW v_radar_termene AS
WITH unic AS (
    SELECT DISTINCT ON (v.id) v.*
    FROM v_atr v
    LEFT JOIN stadii s ON s.cod = v.stare_teren
    WHERE v.mw > 1
    ORDER BY v.id, s.ordine DESC NULLS LAST, v.detectie_id
), parc_atr AS (
    -- parcurile din setul de adevăr fără detecție confirmată, cu ATR-ul pe care îl numesc
    SELECT p.parc_id, p.stadiu_curent, s.ordine,
           (SELECT x.id FROM atr x WHERE x.numar = p.atr_numar
            ORDER BY (x.cui IS NOT DISTINCT FROM p.cui) DESC, (x.judet = p.judet) DESC, x.id LIMIT 1) AS atr_id
    FROM parcuri p
    JOIN stadii s ON s.cod = p.stadiu_curent
    WHERE p.atr_numar IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM detectii d JOIN legaturi_atr l ON l.detectie_id = d.detectie_id
                      WHERE d.parc_id = p.parc_id AND l.stare = 'confirmata')
), parc_unic AS (
    SELECT DISTINCT ON (atr_id) atr_id, parc_id, stadiu_curent
    FROM parc_atr
    WHERE atr_id IS NOT NULL
    ORDER BY atr_id, ordine DESC NULLS LAST, parc_id
), a AS (
    SELECT u.id, u.numar, u.data_atr, u.titular, u.cui, u.judet, u.judet_nume, u.judete_secundare, u.mw,
           u.operator, u.tehnologie, u.etapa, regula_etapa(u.etapa) AS regula,
           u.pif_text, u.stare_pif, u.data_pif, u.an_pif,
           coalesce(u.data_pif, make_date(u.an_pif, 12, 31)) AS data_pif_calcul,
           u.detectie_id,
           CASE WHEN u.detectie_id IS NULL THEN p.parc_id END AS parc_id,
           CASE WHEN u.detectie_id IS NOT NULL THEN u.stare_teren
                ELSE coalesce(p.stadiu_curent, 'fara_santier_legat') END AS stare_teren,
           CASE WHEN u.detectie_id IS NOT NULL THEN 'detectie'
                WHEN p.parc_id IS NOT NULL THEN 'setul_de_adevar' END AS sursa_teren,
           azi_ro() AS azi
    FROM unic u
    LEFT JOIN parc_unic p ON p.atr_id = u.id
), ext AS (
    -- datele din alte surse, pe ATR (doar liniile legate)
    SELECT atr_id,
           max(data) FILTER (WHERE tip_sursa = 'cfd_data_tinta')            AS data_cfd,
           sum(mw_acoperit) FILTER (WHERE tip_sursa = 'cfd_data_tinta')     AS mw_cfd,
           min(data) FILTER (WHERE tip_sursa <> 'pus_sub_tensiune')         AS termen_min,
           max(data) FILTER (WHERE tip_sursa <> 'pus_sub_tensiune')         AS termen_max,
           bool_or(tip_sursa = 'pus_sub_tensiune')                          AS sub_tensiune,
           jsonb_agg(jsonb_build_object('tip', tip_sursa, 'data', data, 'precizie', precizie, 'mw', mw_acoperit,
                                        'url', sursa_url, 'nota', nota) ORDER BY data, tip_sursa, id) AS alte_surse
    FROM pif_alte_surse
    WHERE atr_id IS NOT NULL
    GROUP BY atr_id
), b AS (
    SELECT a.*, x.data_cfd, x.mw_cfd, x.termen_min, x.termen_max, coalesce(x.sub_tensiune, false) AS sub_tensiune,
           x.alte_surse,
           -- PIF-ul din listă e un termen doar când e estimat și are dată sau an
           (a.stare_pif = 'estimat' AND a.data_pif_calcul IS NOT NULL) AS are_pif_lista
    FROM a
    LEFT JOIN ext x ON x.atr_id = a.id
)
SELECT id, numar, data_atr, titular, cui, judet, judet_nume, judete_secundare, mw, operator, tehnologie, etapa, regula,
       pif_text, stare_pif, data_pif, an_pif, data_pif_calcul, detectie_id, parc_id, stare_teren, sursa_teren, azi,
       CASE
           WHEN stare_pif = 'anulat'                                         THEN 'anulat'
           WHEN stare_pif = 'realizat' OR stare_teren = 'gata'               THEN 'construit'
           -- PIF-ul din listă a trecut, dar un contract CfD are încă termenul înainte
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi
                AND data_cfd >= azi                                          THEN 'pif_depasit_dar_cfd'
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi
                AND stare_teren IN ('fara_santier_legat', 'nesigur')         THEN 'pif_depasit_neverificat'
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi
                AND stare_teren IN ('santier', 'panouri')                    THEN 'pif_depasit_santier'
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi              THEN 'pif_depasit_teren_gol'
           -- in_termen doar pentru un PIF estimat care n-a trecut; restul (fără dată, retehnologizat) e fără PIF
           WHEN stare_pif = 'estimat' AND data_pif_calcul >= azi             THEN 'in_termen'
           -- de aici lista nu are PIF: decid termenele din alte surse (CfD, anunțul firmei)
           WHEN termen_max >= azi                                            THEN 'termen_alta_sursa'
           WHEN termen_max < azi AND NOT sub_tensiune                        THEN 'alta_sursa_depasita'
           ELSE 'fara_pif'
       END AS semnal,
       CASE WHEN stare_pif = 'estimat' AND data_pif_calcul < azi THEN azi - data_pif_calcul END AS zile_depasire,
       data_cfd,
       mw_cfd,
       coalesce(alte_surse, '[]'::jsonb) AS alte_surse,
       -- un termen trecut și unul azi sau în viitor, din oricare două surse
       coalesce((are_pif_lista AND data_pif_calcul < azi) OR termen_min < azi, false)
           AND coalesce((are_pif_lista AND data_pif_calcul >= azi) OR termen_max >= azi, false) AS conflict_surse
FROM b;

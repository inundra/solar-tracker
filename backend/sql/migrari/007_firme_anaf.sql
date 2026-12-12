-- 007: firma din spatele fiecărui aviz, din datele publice ANAF (11 decembrie 2026)
-- Pentru fiecare CUI din `atr`: registrul TVA (denumire, data înregistrării, CAEN, stare, județul sediului) și
-- ultimul bilanț găsit (2025, altfel 2024). Le scrie src/descarca_anaf.py, din răspunsurile brute păstrate în
-- date_brute/cache/anaf/<data interogării>/. Descriere: backend/schema.md.
-- (005 e rezervat pentru ramura backend/harta-construit.)
--
-- Datele descriu firma care deține avizul, nu proiectul: multe proiecte reale sunt dezvoltate prin firme-vehicul
-- fără angajați. Un bilanț care lipsește rămâne NULL, nu 0: ANAF răspunde atunci cu denumirea și lista de
-- indicatori goale, iar o firmă fără bilanț nu e o firmă cu 0 salariați.

CREATE TABLE firme_anaf (
    cui                text PRIMARY KEY CHECK (cui ~ '^[0-9]{2,10}$'),
    gasit_registru     boolean NOT NULL,          -- false: ANAF a pus CUI-ul în notFound la registrul TVA
    denumire           text,                      -- denumirea oficială, din registru
    data_inregistrare  date,                      -- data înregistrării firmei, din registru
    cod_caen           text,                      -- codul CAEN din registrul TVA
    -- inactiva = declarată inactivă fiscal; dizolvata = „DIZOLVARE FARA LICHIDARE(FUZIUNE)” (absorbită de altă firmă)
    stare              text CHECK (stare IN ('activa', 'inactiva', 'dizolvata', 'radiata')),
    stare_text         text,                      -- cum o scrie ANAF („INREGISTRAT din data 23.05.2023”)
    judet_sediu        text,                      -- codul județului sediului social (B, CT, ...)
    an_bilant          smallint,                  -- anul bilanțului folosit; NULL = n-am găsit bilanț pe 2025 sau 2024
    cifra_afaceri      numeric(16, 0),            -- lei; cifra de afaceri netă
    salariati          integer,                   -- numărul mediu de salariați
    profit_net         numeric(16, 0),            -- lei; negativ = pierdere netă
    active             numeric(16, 0),            -- lei; active imobilizate + active circulante
    caen_bilant        text CHECK (caen_bilant ~ '^[0-9]{4}$'),  -- codul CAEN declarat în același bilanț (`caen`)
    den_caen           text,                      -- descrierea lui, cum o scrie ANAF (`den_caen`)
    descarcat_la       date NOT NULL,             -- data interogării la ANAF
    sursa              text NOT NULL,
    CHECK (an_bilant IS NOT NULL OR (cifra_afaceri IS NULL AND salariati IS NULL AND profit_net IS NULL
                                     AND active IS NULL AND caen_bilant IS NULL AND den_caen IS NULL))
);

-- Radarul, cu firma care deține avizul. CREATE OR REPLACE păstrează coloanele din 004 și 006 în aceeași ordine și
-- adaugă la final:
--   firma_infiintata, firma_salariati, firma_cifra_afaceri, an_bilant, firma_stare  din firme_anaf (NULL fără date)
--   garantie_ai_eur   = mw * 30.000: garanția de 30 EUR/kW cerută la autorizația de înființare (Ordinul ANRE 16/2026,
--                       după rezumatul CMS din 28.05.2026); se calculează din MW, deci există și fără date ANAF
--   firma_active      = activele din același bilanț, în lei
--   firma_den_caen    = activitatea declarată în același bilanț (descrierea codului CAEN)
--
-- ATENȚIE (ca în 004 și 006): o migrare viitoare care reface v_atr cu DROP VIEW trebuie să șteargă întâi
-- v_radar_termene și s-o refacă în același fișier, în varianta de aici. Nu folosiți CASCADE.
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
), c AS (
    -- firma care deține avizul (NULL când n-avem date ANAF sau când lista nu dă CUI-ul)
    SELECT b.*, f.data_inregistrare AS firma_infiintata, f.salariati AS firma_salariati,
           f.cifra_afaceri AS firma_cifra_afaceri, f.an_bilant AS firma_an_bilant, f.stare AS firma_stare,
           f.active AS firma_active, f.den_caen AS firma_den_caen
    FROM b
    LEFT JOIN firme_anaf f ON f.cui = b.cui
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
           AND coalesce((are_pif_lista AND data_pif_calcul >= azi) OR termen_max >= azi, false) AS conflict_surse,
       -- 007: firma care deține avizul (ANAF) și garanția la autorizația de înființare
       firma_infiintata,
       firma_salariati,
       firma_cifra_afaceri,
       firma_an_bilant AS an_bilant,
       firma_stare,
       mw * 30000 AS garantie_ai_eur,
       firma_active,
       firma_den_caen
FROM c;

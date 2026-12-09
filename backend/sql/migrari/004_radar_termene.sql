-- 004: radarul de termene ANRE (9 decembrie 2026)
-- Pentru fiecare ATR peste 1 MW: ce regulă din Ordinul ANRE 15/2026 i se aplică (după etapa din listă),
-- PIF-ul estimat de operator și ce am văzut pe teren, rezumate într-un singur semnal.
-- Definițiile și ce NU spune radarul: docs/decizii/2026-12-09_radar-termene.md. Descriere: backend/schema.md.
--
-- ATENȚIE: v_radar_termene e construită peste v_atr. O migrare viitoare care reface v_atr (ca 003, cu DROP VIEW)
-- trebuie să șteargă întâi v_radar_termene și s-o refacă în același fișier. Nu folosiți CASCADE: ar șterge
-- radarul fără niciun mesaj.

-- Termenele din lege, cu data și dacă e confirmată. `parametri` ține doar numere, deci datele stau aici.
CREATE TABLE termene_legale (
    cheie      text PRIMARY KEY,
    data       date NOT NULL,
    confirmat  boolean NOT NULL,
    descriere  text NOT NULL,
    sursa      text
);

INSERT INTO termene_legale (cheie, data, confirmat, descriere, sursa) VALUES
    ('anre_15_2026_art_v', '2027-05-25', false,
     'Contractele de racordare existente, cu putere aprobată peste 1 MW: titularul trebuie să obțină autorizația de '
     'înființare în cel mult 12 luni de la intrarea în vigoare a Ordinului ANRE 15/2026 (art. V alin. 3). Dovada e doar '
     'pe acte. Data intrării în vigoare nu e confirmată: presupunem 25 mai 2026, ziua publicării în Monitorul Oficial '
     'nr. 436.',
     'https://www.transelectrica.ro/documents/10179/14698239/Ordinul+ANRE+nr.+15+din+2026.pdf/e3a8e115-b441-44fa-8176-7f7c689ab5ab'),
    ('anre_15_2026_art_v_prelungit', '2028-05-25', false,
     'Același termen, prelungit o singură dată cu cel mult 12 luni (art. 36 alin. 5^5–5^7). După textul publicat, '
     'prelungirea se aplică doar contractelor încheiate în 2026 până la intrarea în vigoare (art. V alin. 4); pentru '
     'contractele mai vechi ordinul nu prevede prelungire. Titularul o cere cu documente justificative; dacă operatorul '
     'nu răspunde în 10 zile lucrătoare, termenul crește automat cu durata întârzierii, cel mult 12 luni.',
     'https://www.transelectrica.ro/documents/10179/14698239/Ordinul+ANRE+nr.+15+din+2026.pdf/e3a8e115-b441-44fa-8176-7f7c689ab5ab');

-- „Azi” în ora României. Baza rulează în UTC, deci current_date ar rămâne în urmă cu o zi între 00:00 și 02:00
-- (03:00 vara), iar un PIF ar ieși „depășit” sau nu după ora la care întrebăm.
CREATE FUNCTION azi_ro() RETURNS date
    LANGUAGE sql STABLE AS $$ SELECT (now() AT TIME ZONE 'Europe/Bucharest')::date $$;

-- Ce regulă din ordin se aplică unui ATR, după coloana `etapa` (text liber, scris diferit de fiecare operator):
--   contract    = are contract de racordare: termenul general din art. V (termene_legale)
--   doar_atr    = are doar ATR, fără contract încă: regulă diferită (12 luni de la contract / 18 de la ATR)
--   necunoscut  = etapa lipsește sau nu se înțelege
-- Textul se compară fără diacritice, cu litere mici și un singur spațiu. Prefixele „IA”, „I”, „TI” din listă
-- sunt litere rămase de la extragerea din PDF; regulile de mai jos le ignoră.
CREATE FUNCTION regula_etapa(etapa text) RETURNS text
    LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE
        WHEN e = ''                                    THEN 'necunoscut'
        WHEN e ~ 'asteapta cerere|curs semnare'        THEN 'doar_atr'    -- contractul nu e încă semnat
        WHEN e ~ 'contract|probe|pus in functiune'     THEN 'contract'    -- probele și PIF-ul vin după contract
        WHEN e ~ 'atr|aviz tehnic'                     THEN 'doar_atr'
        ELSE 'necunoscut'
    END
    FROM (SELECT regexp_replace(lower(translate(coalesce(btrim(etapa), ''),
                                                'ĂÂÎȘŞȚŢăâîșşțţ', 'AAISSTTaaisstt')), '\s+', ' ', 'g') AS e) n
$$;

-- Radarul: un rând pe ATR peste 1 MW, cu regula, PIF-ul, ce s-a văzut pe teren și semnalul.
--
-- Pe teren: detecția confirmată (v_atr). Dacă ATR-ul are mai multe detecții confirmate, o luăm pe cea mai
-- avansată, ca ATR-ul să se numere o singură dată. Dacă nu are niciuna, folosim etapa parcului din setul de
-- adevăr care trimite la el prin `atr_numar`, ales la fel ca în /api/parcuri/{id} (același CUI, apoi același
-- județ). `sursa_teren` spune de unde vine: 'detectie', 'setul_de_adevar' sau NULL.
-- `stare_teren` = 'fara_santier_legat' înseamnă că n-am legat încă nimic de ATR, nu că terenul e gol.
--
-- Semnalul, în ordinea priorității (definițiile: docs/decizii/2026-12-09_radar-termene.md):
--   anulat, construit, pif_depasit_neverificat, pif_depasit_santier, pif_depasit_teren_gol, fara_pif, in_termen
-- Un PIF dat doar cu anul („Pif estimat 2033”) se socotește la 31 decembrie a acelui an.
CREATE VIEW v_radar_termene AS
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
)
SELECT a.*,
       CASE
           WHEN stare_pif = 'anulat'                                         THEN 'anulat'
           WHEN stare_pif = 'realizat' OR stare_teren = 'gata'               THEN 'construit'
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi
                AND stare_teren IN ('fara_santier_legat', 'nesigur')         THEN 'pif_depasit_neverificat'
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi
                AND stare_teren IN ('santier', 'panouri')                    THEN 'pif_depasit_santier'
           WHEN stare_pif = 'estimat' AND data_pif_calcul < azi              THEN 'pif_depasit_teren_gol'
           -- in_termen doar pentru un PIF estimat care n-a trecut; restul (fără dată, retehnologizat) e fara_pif
           WHEN stare_pif = 'estimat' AND data_pif_calcul >= azi             THEN 'in_termen'
           ELSE 'fara_pif'
       END AS semnal,
       CASE WHEN stare_pif = 'estimat' AND data_pif_calcul < azi THEN azi - data_pif_calcul END AS zile_depasire
FROM a;

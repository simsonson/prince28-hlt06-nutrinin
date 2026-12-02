WITH manifest(url, path, title) AS (
    VALUES
    ('https://www.nin.res.in/downloads/NNMBReport06Nov20.pdf', 'data/raw/nin/nnmbreport06nov20-3dd70499.pdf', 'National Nutrition Monitoring Bureau (NNMB) Report 2020'),
('https://www.nin.res.in/downloads/Report_Of_The_NNBB_NCAER94-95.pdf', 'data/raw/nin/report-of-the-nnbb-ncaer94-95-5a21bdac.pdf', 'National Nutrition Monitoring Bureau (NNMB) Report 1994-95'),
('https://www.nin.res.in/downloads/DietaryGuidelinesforNINwebsite.pdf', 'data/raw/nin/dietaryguidelinesforninwebsite-e40419ab.pdf', 'Dietary Guidelines for Indians 2024 (NIN website)'),
('https://www.nin.res.in/downloads/Report_Of_Urban_Population_75-80.pdf', 'data/raw/nin/report-of-urban-population-75-80-e1dc6dc5.pdf', 'National Nutrition Monitoring Bureau (NNMB) Report 1975-1980'),
('https://www.nin.res.in/downloads/Report_for_the_year_1977.pdf', 'data/raw/nin/report-for-the-year-1977-89248589.pdf', 'National Nutrition Monitoring Bureau (NNMB) Report 1977'),
('https://www.nin.res.in/downloads/Reports-for%20the%2025%20years(1972-97).pdf', 'data/raw/nin/reports-for-the-25-years-1972-97-79272799.pdf', 'National Nutrition Monitoring Bureau (NNMB) Report 1972-1997'),
('https://nin.res.in/annualreports/AR%2020-21%2010th%20Jan%202023.pdf?utm_source=chatgpt.com', '', 'AR 20-...'),
('https://www.nin.res.in/ebooks/Adolescence.pdf', 'data/raw/nin/adolescence-de044e51.pdf', 'Adolescence'),
('https://www.nin.res.in/ebooks/Adolescent_Growth_Spurt.pdf?utm_source=chatgpt.com', 'data/raw/nin/adolescent-growth-spurt-a7e35bd2.pdf', 'Adolescent Growth Spurt'),
('https://nin.res.in/annualreports/Annual_Report_2023_24.pdf?utm_source=chatgpt.com', 'data/raw/nin/annual-report-2023-24-8c75e89c.pdf', 'Annual Report 2023-24'),
('https://www.nin.res.in/ebooks/Anaemia_and_folates.pdf?utm_source=chatgpt.com', 'data/raw/nin/anaemia-and-folates-7d41de98.pdf', 'Anaemia and Folates'),
('https://www.nin.res.in/ebooks/Anaemia1.pdf?utm_source=chatgpt.com', 'data/raw/nin/anaemia1-06471f03.pdf', 'Anaemia 1'),
('https://www.nin.res.in/ebooks/ABCD%20Chart%20latest.pdf', 'data/raw/nin/abcd-chart-latest-eb9e0f76.pdf', 'ABCD Chart latest'),
('https://www.nin.res.in/ebooks/Calcium.pdf?utm_source=chatgpt.com', 'data/raw/nin/calcium-fd186cf7.pdf', 'Calcium'),
('https://nin.res.in/annualreports/AR%2017-18_1.pdf?utm_source=chatgpt.com', 'data/raw/nin/ar-17-18-1-f0cec71a.pdf', 'AR 17-18'),
('https://www.nin.res.in/ebooks/Dietary_Guidelines_for_Indians%20%28HINDI%29%20booklet%20-%20A4.pdf?utm_source=chatgpt.com', 'data/raw/nin/dietary-guidelines-for-indians-hindi-booklet-a4-9690de32.pdf', 'Dietary Guidelines for Indians (HINDI) booklet - A4'),
('https://www.nin.res.in/ebooks/Five_Keys_for_Household_Food_Safety.pdf?utm_source=chatgpt.com', 'data/raw/nin/five-keys-for-household-food-safety-d96a2931.pdf', 'Five Keys for Household Food Safety'),
('https://nin.res.in/annualreports/Annual%20Report%202018-19.pdf?utm_source=chatgpt.com', 'data/raw/nin/annual-report-2018-19-e649e1d6.pdf', 'Annual Report 2018-19'),
('https://nin.res.in/annualreports/AR_2015-16.pdf?utm_source=chatgpt.com', 'data/raw/nin/ar-2015-16-978a8dc3.pdf', 'AR 2015-16'),
('https://www.nin.res.in/ebooks/Functions_of_foods.pdf?utm_source=chatgpt.com', 'data/raw/nin/functions-of-foods-5b607bd4.pdf', 'Functions of Foods'),
('https://www.nin.res.in/ebooks/Infant_feeding.pdf?utm_source=chatgpt.com', 'data/raw/nin/infant-feeding-68ea033c.pdf', 'Infant Feeding'),
('https://nin.res.in/annualreports/AR13-14%20for%20web.pdf?utm_source=chatgpt.com', 'data/raw/nin/ar13-14-for-web-c426cc14.pdf', 'AR 13-14'),
('https://www.nin.res.in/ebooks/Low_cost_nut_recipes.pdf?utm_source=chatgpt.com', 'data/raw/nin/low-cost-nut-recipes-e3cf2201.pdf', 'Low Cost Nutritional Recipes'),
('https://nin.res.in/annualreports/AR12-13_final.pdf?utm_source=chatgpt.com', 'data/raw/nin/ar12-13-final-e46b3e2d.pdf', 'AR 12-13'),
('https://www.nin.res.in/ebooks/Mazy_Dazy_Game_on_Nutrition.pdf?utm_source=chatgpt.com', 'data/raw/nin/mazy-dazy-game-on-nutrition-654fbb64.pdf', 'Mazy Dazy Game on Nutrition'),
('https://www.nin.res.in/ebooks/Micronutrients.pdf?utm_source=chatgpt.com', 'data/raw/nin/micronutrients-ac7ca338.pdf', 'Micronutrients'),
('https://www.nin.res.in/ebooks/P_%26_E_H.pdf?utm_source=chatgpt.com', 'data/raw/nin/p-e-h-0ccbf111.pdf', 'Protein and Energy Requirements in Human Nutrition'),
('https://www.nin.res.in/ebooks/Family_life_education_for_Adolescent_girls.pdf?utm_source=chatgpt.com', 'data/raw/nin/family-life-education-for-adolescent-girls-0ccacdc6.pdf', 'Family Life Education for Adolescent Girls'),
('https://www.nin.res.in/ebooks/Read_b4_u_eat_hin.pdf?utm_source=chatgpt.com', 'data/raw/nin/read-b4-u-eat-hin-1e9c7771.pdf', 'Read Before You Eat (Hindi)'),
('https://www.nin.res.in/ebooks/Tasty_Bites.pdf?utm_source=chatgpt.com', 'data/raw/nin/tasty-bites-e45db2e3.pdf', 'Tasty Bites'),
('https://www.nin.res.in/ebooks/snakes_ladders_of_Nutrition.pdf?utm_source=chatgpt.com', 'data/raw/nin/snakes-ladders-of-nutrition-48c0278f.pdf', 'Snakes and Ladders of Nutrition'),
('https://www.nin.res.in/ebooks/The_goodness_of_greens.pdf?utm_source=chatgpt.com', 'data/raw/nin/the-goodness-of-greens-a228661b.pdf', 'The Goodness of Greens'),
('https://www.nin.res.in/ebooks/Read_b4_u_eat_Eng.pdf?utm_source=chatgpt.com', 'data/raw/nin/read-b4-u-eat-eng-75867a55.pdf', 'Read Before You Eat (English)'),
('https://www.nin.res.in/ebooks/Flipchart-II.pdf?utm_source=chatgpt.com', 'data/raw/nin/flipchart-ii-588ce197.pdf', 'Flipchart II'),
('https://www.nin.res.in/ebooks/Flipchart-IV.pdf?utm_source=chatgpt.com', 'data/raw/nin/flipchart-iv-d36fcf61.pdf', 'Flipchart IV'),
('https://www.nin.res.in/dietaryguidelines/pdfjs/locale/DGI24thJune2024fin.pdf?utm_source=chatgpt.com', '', 'Dietary Guidelines for Indians'),
('https://www.nin.res.in/ebooks/Flipchart-III.pdf?utm_source=chatgpt.com', 'data/raw/nin/flipchart-iii-89c95ab8.pdf', 'Flipchart III'),
('https://nin.res.in/annualreports/AR14-15%20for%20web.pdf?utm_source=chatgpt.com', 'data/raw/nin/ar14-15-for-web-e9d54f0c.pdf', 'AR 14-15'),
('https://www.nin.res.in/ebooks/Baby_care_study_for_Growth_%26_Development.pdf?utm_source=chatgpt.com', 'data/raw/nin/baby-care-study-for-growth-development-18f40c42.pdf', 'Baby Care Study for Growth & Development')
),
latest AS (
    SELECT DISTINCT ON (i.record->>'path')
        i.record->>'path' AS path,
        i.status,
        i.attempts,
        i.error,
        i.id AS item_id,
        i.job_id,
        i.updated_at
    FROM ingest_items i
    ORDER BY
        i.record->>'path',
        i.updated_at DESC,
        i.id DESC
),
history AS (
    SELECT
        i.record->>'path' AS path,
        COUNT(*) AS total_attempts,
        BOOL_OR(i.status = 'done') AS ever_done
    FROM ingest_items i
    GROUP BY i.record->>'path'
),
stored AS (
    SELECT
        source_url,
        COUNT(*) AS document_count
    FROM documents
    WHERE doc_type = 'pdf'
    GROUP BY source_url
)
SELECT
    m.title,
    m.url,
    m.path,
    CASE
        WHEN COALESCE(s.document_count, 0) > 0
            THEN 'IN_DATABASE'
        WHEN COALESCE(h.ever_done, false)
            THEN 'DONE_HISTORY_DOCUMENT_MISSING'
        WHEN l.status = 'done' THEN 'DONE'
        WHEN l.status = 'skipped' THEN 'SKIPPED'
        WHEN l.status = 'failed' THEN 'FAILED'
        WHEN l.status = 'running' THEN 'RUNNING'
        WHEN l.status = 'queued' THEN 'QUEUED'
        ELSE 'NOT_SUBMITTED'
    END AS final_status,
    l.item_id,
    l.status AS latest_job_status,
    COALESCE(h.total_attempts, 0) AS ingestion_attempts,
    l.attempts AS latest_attempts,
    COALESCE(s.document_count, 0) > 0 AS document_exists,
    LEFT(COALESCE(l.error, ''), 300) AS failure_reason
FROM manifest m
LEFT JOIN latest l ON l.path = m.path
LEFT JOIN history h ON h.path = m.path
LEFT JOIN stored s ON s.source_url = m.url
ORDER BY m.title;

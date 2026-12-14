-- 1) تطور سرعة النت في مصر ربع بربع
SELECT year, quarter, tiles, tests, avg_down_mbps, avg_latency_ms
FROM gold.national_quarter ORDER BY year, quarter;

-- 2) ترتيب المدن في آخر ربع سنة
SELECT city, tests, avg_down_mbps, avg_latency_ms, down_change_yoy
FROM gold.city_latest ORDER BY avg_down_mbps DESC;

-- 3) أسرع 10 مربعات في مصر آخر ربع
SELECT city, round(down_mbps,1) AS down_mbps, latency_ms, tests
FROM silver.tiles
WHERE year = 2026 AND quarter = 3
ORDER BY down_mbps DESC LIMIT 10;

-- 4) المدن اللي زمن الاستجابة فيها عالي (أكتر من 50 مللي)
SELECT city, avg_latency_ms, tests
FROM gold.city_latest WHERE avg_latency_ms > 50 ORDER BY avg_latency_ms DESC;

-- 5) توزيع السرعات في القاهرة آخر ربع (نسب مئوية)
SELECT
  round(quantile_cont(down_mbps, 0.10),1) AS p10,
  round(quantile_cont(down_mbps, 0.50),1) AS median,
  round(quantile_cont(down_mbps, 0.90),1) AS p90
FROM silver.tiles WHERE city = 'القاهرة' AND year = 2026 AND quarter = 3;

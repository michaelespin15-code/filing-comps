-- Fiscal years come from the periods each company filed in its 10-Ks, not from the calendar.
-- A year ending in the first week of January belongs to the year before.
create or replace table fiscal_years as
with annual as (
    select ticker, end_date as year_end, min(start_date) as year_start, max(days) as days
    from facts_known
    where form like '10-K%' and days between 350 and 380
      and tag in ('NetIncomeLoss', 'OperatingIncomeLoss', 'NetCashProvidedByUsedInOperatingActivities')
    group by ticker, end_date
),
-- One filer can date the same year two ways (Domino's 2022 ends 31 December in some tags and
-- 1 January in others). Two rows for a year would count every quarter in it twice.
closed as (
    select ticker, year(year_end - interval 7 day) as fiscal_year,
           min(year_start) as year_start, max(year_end) as year_end,
           max(days) > 367 as has_53_weeks
    from annual
    group by 1, 2
),
current_year as (
    -- The year in progress has quarters but no 10-K yet.
    select ticker, max(fiscal_year) + 1 as fiscal_year,
           cast(max(year_end) + interval 1 day as date) as year_start,
           cast(max(year_end) + interval 371 day as date) as year_end,
           false as has_53_weeks
    from closed
    group by ticker
)
select * from closed
union all
select * from current_year;

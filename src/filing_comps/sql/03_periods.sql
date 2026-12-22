-- Place every duration fact in a fiscal quarter. "ytd" runs from the start of the year,
-- "quarter" covers about three months that start later. Q1 is both, and counts as ytd.
create or replace table flow_facts as
select f.fact_id, f.ticker, f.tag, y.fiscal_year, f.end_date, f.value,
       case when date_diff('day', y.year_start, f.end_date) < 135 then 1
            when date_diff('day', y.year_start, f.end_date) < 225 then 2
            when date_diff('day', y.year_start, f.end_date) < 320 then 3
            else 4 end as quarter_no,
       case when abs(date_diff('day', y.year_start, f.start_date)) <= 6 then 'ytd'
            else 'quarter' end as basis,
       f.days
from facts_current f
join fiscal_years y
  on y.ticker = f.ticker
 and f.start_date >= y.year_start - interval 6 day
 and f.end_date <= y.year_end + interval 6 day
where f.start_date is not null
  and (abs(date_diff('day', y.year_start, f.start_date)) <= 6 and f.days >= 75
       or f.days between 75 and 125);

-- Balance sheet facts count only on dates that close a fiscal quarter.
create or replace table balance_facts as
with quarter_ends as (
    select distinct ticker, fiscal_year, quarter_no, end_date from flow_facts
)
select f.fact_id, f.ticker, f.tag, q.fiscal_year, q.quarter_no, f.end_date, f.value
from facts_current f
join quarter_ends q on q.ticker = f.ticker and q.end_date = f.end_date
where f.start_date is null;

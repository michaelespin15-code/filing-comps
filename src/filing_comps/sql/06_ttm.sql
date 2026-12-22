-- Trailing twelve months: four consecutive fiscal quarters or nothing.
create or replace table quarters as
select *, fiscal_year * 4 + cast(period[2] as integer) - 1 as quarter_index
from line_items where period <> 'FY';

create or replace table ttm as
select ticker, line_item, quarter_index, fiscal_year, period, period_end,
       case when count(*) over four = 4 and min(quarter_index) over four = quarter_index - 3
            then sum(value) over four end as value
from quarters
where line_item in (select line_item from tag_map where kind = 'flow' and additive)
window four as (partition by ticker, line_item order by quarter_index
                rows between 3 preceding and current row);

-- The comparison date for each company is its newest quarter with revenue.
create or replace table latest_quarter as
select ticker, max(quarter_index) as quarter_index, max(period_end) as period_end
from quarters where line_item = 'revenue'
group by ticker;

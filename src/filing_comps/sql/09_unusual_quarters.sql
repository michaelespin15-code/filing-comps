-- A filed number can be right and still mislead: a one-off gain sits inside operating or net
-- income. Flag a quarter whose margin moved far from the same quarter a year earlier, or whose
-- income is above its revenue. The 30 point line sits in a gap: proof/numbers.txt.
create or replace table margin_moves as
with q as (
    select ticker, quarter_index, fiscal_year, period,
           max(value) filter (line_item = 'revenue') as revenue,
           max(value) filter (line_item = 'operating_income') as operating_income,
           max(value) filter (line_item = 'net_income') as net_income
    from quarters
    group by all
),
ratios_by_quarter as (
    select ticker, quarter_index, fiscal_year, period,
           operating_income / revenue as operating_ratio, net_income / revenue as net_ratio
    from q
)
select now.ticker, now.quarter_index, now.fiscal_year, now.period,
       now.operating_ratio, before.operating_ratio as operating_ratio_before,
       now.net_ratio, before.net_ratio as net_ratio_before,
       greatest(abs(now.operating_ratio - before.operating_ratio),
                abs(now.net_ratio - before.net_ratio)) as move
from ratios_by_quarter now
left join ratios_by_quarter before
  on before.ticker = now.ticker and before.quarter_index = now.quarter_index - 4;

create or replace view unusual_quarters as
select m.*, m.quarter_index > l.quarter_index - 4 as in_last_12_months
from margin_moves m join latest_quarter l using (ticker)
where m.move > 0.30 or m.operating_ratio > 1 or m.net_ratio > 1;

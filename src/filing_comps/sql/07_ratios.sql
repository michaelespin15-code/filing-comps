create or replace table comps_inputs as
with flows as (
    select l.ticker, t.line_item, t.value, t.quarter_index = l.quarter_index as is_current
    from latest_quarter l
    join ttm t on t.ticker = l.ticker
     and t.quarter_index in (l.quarter_index, l.quarter_index - 4)
),
balances as (
    select q.ticker, q.line_item, q.value
    from latest_quarter l
    join quarters q on q.ticker = l.ticker and q.quarter_index = l.quarter_index
),
-- A share count is an average, so it cannot be subtracted to get a Q4; use the newest filed one.
shares as (
    select q.ticker, arg_max(q.value, q.period_end) as value
    from line_items q join latest_quarter l using (ticker)
    where q.line_item = 'diluted_shares' and q.period_end >= l.period_end - interval 100 day
    group by q.ticker
)
select l.ticker, l.period_end,
       max(f.value) filter (f.line_item = 'revenue' and f.is_current) as revenue,
       max(f.value) filter (f.line_item = 'revenue' and not f.is_current) as prior_revenue,
       max(f.value) filter (f.line_item = 'operating_income' and f.is_current) as operating_income,
       max(f.value) filter (f.line_item = 'depreciation_amortization' and f.is_current) as da,
       max(f.value) filter (f.line_item = 'net_income' and f.is_current) as net_income,
       max(f.value) filter (f.line_item = 'operating_lease_cost' and f.is_current) as lease_cost,
       (select value from balances b where b.ticker = l.ticker and line_item = 'total_debt') as debt,
       (select value from balances b where b.ticker = l.ticker
          and line_item = 'operating_lease_liabilities') as leases,
       (select value from balances b where b.ticker = l.ticker and line_item = 'cash') as cash,
       (select value from shares s where s.ticker = l.ticker) as shares
from latest_quarter l
left join flows f on f.ticker = l.ticker
group by l.ticker, l.period_end;

create or replace view ratios as
select c.ticker, c.period_end,
       revenue / prior_revenue - 1 as revenue_growth,
       operating_income / revenue as operating_margin,
       (operating_income + da) / revenue as ebitda_margin,
       debt / (operating_income + da) as debt_to_ebitda,
       (debt + leases) / (operating_income + da + lease_cost) as lease_adjusted_leverage,
       (p.price * shares + debt - cash) / (operating_income + da) as ev_to_ebitda,
       case when net_income > 0 then p.price * shares / net_income end as price_to_earnings
from comps_inputs c left join prices p using (ticker);

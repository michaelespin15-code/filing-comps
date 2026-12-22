-- One tag per line item component per period: best priority in tag_map, then the larger
-- total. The two D&A tags share a priority because the cash flow total includes the income
-- statement line, and some filers (McDonald's) use one tag for each.
create or replace table chosen as
with candidates as (
    select t.*, m.line_item, m.component, m.priority
    from (select * from flow_terms union all select * from balance_terms) t
    join tag_map m using (tag)
),
best_tag as (
    select c.ticker, c.fiscal_year, c.period, c.line_item, c.component, c.tag
    from candidates c join facts_current f using (fact_id)
    group by c.ticker, c.fiscal_year, c.period, c.line_item, c.component, c.tag, c.priority
    qualify row_number() over (partition by c.ticker, c.fiscal_year, c.period, c.line_item,
                               c.component
                               order by c.priority, sum(c.sign * f.value) desc, c.tag) = 1
)
select c.*
from candidates c
join best_tag b using (ticker, fiscal_year, period, line_item, component, tag);

create or replace table component_values as
select c.ticker, c.fiscal_year, c.period, c.line_item, c.component,
       sum(c.sign * f.value) as value
from chosen c join facts_current f using (fact_id)
group by all;

-- Which components make up each composite number. A component that was not filed is left
-- out; a number that lacks its main component is left missing, never zero.
create or replace table used_components as
with debt as (
    select ticker, fiscal_year, period,
           max(value) filter (component = 'long_term') as long_term,
           max(value) filter (component = 'with_current') as with_current,
           max(value) filter (component = 'current_all') as current_all,
           max(value) filter (component = 'current_portion') as current_portion,
           max(value) filter (component = 'short_term') as short_term
    from component_values where line_item = 'total_debt'
    group by all
),
debt_parts as (
    select ticker, fiscal_year, period, 'total_debt' as line_item,
           unnest(case
               when long_term is not null and current_all is not null then ['long_term', 'current_all']
               -- Some filers tag the same current maturities twice; count them once.
               when long_term is not null and current_portion = short_term
                   then ['long_term', 'current_portion']
               when long_term is not null then ['long_term', 'current_portion', 'short_term']
               when with_current is not null then ['with_current', 'short_term']
               else [] end) as component
    from debt
),
lease as (
    select ticker, fiscal_year, period, list(component) as present
    from component_values where line_item = 'operating_lease_liabilities'
    group by all
),
lease_parts as (
    select ticker, fiscal_year, period, 'operating_lease_liabilities' as line_item,
           unnest(case
               when list_contains(present, 'total') then ['total']
               when list_contains(present, 'current') and list_contains(present, 'noncurrent')
                   then ['current', 'noncurrent']
               else [] end) as component
    from lease
)
select * from debt_parts
union all
select * from lease_parts
union all
select ticker, fiscal_year, period, line_item, component
from component_values where component = 'value';

create or replace table line_terms as
select c.ticker, c.fiscal_year, c.period, c.line_item, c.tag, c.fact_id, c.sign, c.source,
       -- McDonald's tags its share count in millions (716.4). No chain here has under 100,000.
       case when c.line_item = 'diluted_shares' and f.value < 100000
            then 1000000 else 1 end as scale
from chosen c
join used_components u using (ticker, fiscal_year, period, line_item, component)
join facts_current f using (fact_id);

create or replace table line_items as
select t.ticker, t.fiscal_year, t.period, t.line_item,
       sum(t.sign * t.scale * f.value) as value,
       max(f.end_date) as period_end,
       string_agg(distinct t.tag, ' + ' order by t.tag) as tags,
       bool_or(t.source = 'derived') as derived,
       bool_or(f.restated) as restated
from line_terms t join facts_current f using (fact_id)
group by t.ticker, t.fiscal_year, t.period, t.line_item;

-- Does the sum of separately filed quarters equal the separately filed year-to-date total?
-- Derived quarters are left out: they add up by construction and would prove nothing.
create or replace table tie_outs as
with filed as (
    select distinct t.ticker, t.tag, t.fiscal_year, cast(t.period[2] as integer) as quarter_no,
           f.value, f.fact_id
    from flow_terms t
    join facts_current f using (fact_id)
    join (select distinct tag from tag_map where kind = 'flow' and additive) using (tag)
    where t.source = 'filed' and t.period <> 'FY'
),
totals as (
    select ticker, tag, fiscal_year, quarter_no, value, fact_id
    from flow_facts
    join (select distinct tag from tag_map where kind = 'flow' and additive) using (tag)
    where basis = 'ytd' and quarter_no > 1
)
select t.ticker, t.tag, t.fiscal_year, t.quarter_no as quarters,
       sum(q.value) as sum_of_quarters, any_value(t.value) as filed_total,
       list(q.fact_id order by q.quarter_no) as quarter_facts, any_value(t.fact_id) as total_fact,
       abs(sum(q.value) - any_value(t.value))
           <= greatest(1e6, 0.001 * abs(any_value(t.value))) as ties
from totals t
join filed q on q.ticker = t.ticker and q.tag = t.tag and q.fiscal_year = t.fiscal_year
 and q.quarter_no <= t.quarter_no
group by t.ticker, t.tag, t.fiscal_year, t.quarter_no
having count(*) = t.quarters;

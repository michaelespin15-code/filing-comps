-- A term is one filed fact with a sign. Every number the tool reports is a sum of terms,
-- so the workbook can write the same sum as a formula.
create or replace table flow_terms as
with flows as (
    select f.*, m.additive
    from flow_facts f
    join (select distinct tag, additive from tag_map where kind = 'flow') m using (tag)
),
filed_quarter as (
    select ticker, tag, fiscal_year, quarter_no, fact_id
    from flows
    where basis = 'quarter' or (basis = 'ytd' and quarter_no = 1 and days <= 125)
    qualify row_number() over (partition by ticker, tag, fiscal_year, quarter_no
                               order by days, fact_id) = 1
),
-- Q4 is never filed alone by most companies, and cash flows are only filed year to date.
derived_quarter as (
    select now.ticker, now.tag, now.fiscal_year, now.quarter_no,
           now.fact_id as add_id, before.fact_id as subtract_id
    from flows now
    join flows before
      on before.ticker = now.ticker and before.tag = now.tag
     and before.fiscal_year = now.fiscal_year and before.basis = 'ytd'
     and before.quarter_no = now.quarter_no - 1
    where now.basis = 'ytd' and now.additive
      and not exists (select 1 from filed_quarter q
                      where q.ticker = now.ticker and q.tag = now.tag
                        and q.fiscal_year = now.fiscal_year and q.quarter_no = now.quarter_no)
)
select ticker, tag, fiscal_year, 'Q' || quarter_no as period, fact_id, 1 as sign, 'filed' as source
from filed_quarter
union all
select ticker, tag, fiscal_year, 'Q' || quarter_no, add_id, 1, 'derived' from derived_quarter
union all
select ticker, tag, fiscal_year, 'Q' || quarter_no, subtract_id, -1, 'derived' from derived_quarter
union all
select ticker, tag, fiscal_year, 'FY', fact_id, 1, 'filed'
from flows where basis = 'ytd' and quarter_no = 4 and days >= 350;

create or replace table balance_terms as
select ticker, tag, fiscal_year, 'Q' || quarter_no as period, fact_id, 1 as sign, 'filed' as source
from balance_facts
union all
select ticker, tag, fiscal_year, 'FY', fact_id, 1, 'filed' from balance_facts where quarter_no = 4;

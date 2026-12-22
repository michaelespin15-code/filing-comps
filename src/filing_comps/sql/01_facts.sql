-- Only what had been filed by the as-of date. Everything downstream reads this, so the
-- same models answer "what is it now" and "what was known then".
create or replace view facts_known as
select f.*, date_diff('day', f.start_date, f.end_date) + 1 as days
from raw_facts f, params
where f.filed <= params.as_of
  and f.form in ('10-K', '10-Q', '10-K/A', '10-Q/A')
  and f.tag in (select tag from tag_map where tag_map.unit = f.unit);

-- A later filing repeats earlier periods. Keep one row per period: the latest value,
-- credited to the first filing that reported that value.
create or replace table facts_current as
with latest as (
    select ticker, tag, unit, start_date, end_date,
           arg_max(value, (filed, accession)) as value,
           arg_min(value, (filed, accession)) as first_value,
           count(distinct value) as versions
    from facts_known
    group by all
),
credited as (
select l.ticker, l.tag, l.unit, l.start_date, l.end_date, l.value, l.first_value,
       l.versions > 1 as restated,
       date_diff('day', l.start_date, l.end_date) + 1 as days,
       arg_min(k.accession, (k.filed, k.accession)) as accession,
       arg_min(k.form, (k.filed, k.accession)) as form,
       min(k.filed) as filed
from latest l
join facts_known k
  on k.ticker = l.ticker and k.tag = l.tag and k.unit = l.unit and k.value = l.value
 and k.end_date = l.end_date and k.start_date is not distinct from l.start_date
group by all
)
select row_number() over (order by ticker, tag, end_date, start_date nulls first) as fact_id, *
from credited;

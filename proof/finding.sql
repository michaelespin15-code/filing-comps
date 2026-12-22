-- Leverage three ways, latest closed fiscal year of each company.
with annual as (
    select ticker, fiscal_year, line_item, value from line_items where period = 'FY'
),
latest as (
    select ticker, max(fiscal_year) as fiscal_year from annual where line_item = 'revenue'
    group by ticker
),
year as (
    select ticker, fiscal_year,
           sum(value) filter (line_item = 'operating_income') as operating_income,
           sum(value) filter (line_item = 'depreciation_amortization') as da,
           sum(value) filter (line_item = 'total_debt') as debt,
           sum(value) filter (line_item = 'operating_lease_liabilities') as leases,
           sum(value) filter (line_item = 'operating_lease_cost') as lease_cost
    from annual join latest using (ticker, fiscal_year)
    group by ticker, fiscal_year
)
select ticker, fiscal_year,
       round(debt / (operating_income + da), 2) as debt_to_ebitda,
       round((debt + leases) / (operating_income + da), 2) as with_leases_naive,
       round((debt + leases) / (operating_income + da + lease_cost), 2) as with_leases_matched
from year order by debt_to_ebitda, ticker

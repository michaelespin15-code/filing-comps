-- Operating margin of every company in the same closed year, fiscal 2025.
select c.name, c.model,
       round(100 * sum(value) filter (line_item = 'operating_income')
             / sum(value) filter (line_item = 'revenue'), 1) as operating_margin_percent
from line_items join companies c using (ticker)
where period = 'FY' and fiscal_year = 2025
group by all order by operating_margin_percent desc

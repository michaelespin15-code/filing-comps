-- Yum's latest 12 months, as filed and without the $1,683M pre-tax gain on the Pizza Hut
-- divestitures that its third quarter 2026 release reports.
select round(100 * operating_income / revenue, 1) as margin_as_filed,
       round(100 * (operating_income - 1683e6) / revenue, 1) as margin_without_gain,
       round(debt / (operating_income + da), 2) as debt_to_ebitda_as_filed,
       round(debt / (operating_income - 1683e6 + da), 2) as debt_to_ebitda_without_gain
from comps_inputs where ticker = 'YUM'

-- How far did a quarter's margin move from the same quarter a year earlier? "move" is the
-- larger of the operating and net income moves, in percentage points of revenue.
select case when move is null then 'no quarter a year earlier'
            when move < 0.05 then '00 to 05'
            when move < 0.10 then '05 to 10'
            when move < 0.15 then '10 to 15'
            when move < 0.20 then '15 to 20'
            when move < 0.25 then '20 to 25'
            when move < 0.30 then '25 to 30'
            when move < 0.35 then '30 to 35'
            when move < 0.40 then '35 to 40'
            else '40 and over' end as move_points,
       count(*) as quarters
from margin_moves
group by 1 order by 1

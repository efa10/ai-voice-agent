-- Tomorrow's schedule, India time. The PRIMARY KEY prevents same technician/date/slot duplication.
SELECT s.visit_date, t.name AS technician, s.slot, v.visit_id, c.name AS customer,
       v.status, v.reason
FROM final_schedule s
JOIN technicians t USING (technician_id)
JOIN visits v USING (visit_id)
JOIN customers c USING (customer_id)
WHERE s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.name, s.slot;

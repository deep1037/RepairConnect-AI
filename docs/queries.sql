-- PostgreSQL: tomorrow's schedule (mock day frozen when seeded).
SELECT t.name AS technician, s.service_day, s.slot, v.id AS visit_id,
       c.name AS customer, v.status
FROM schedule s JOIN technicians t ON t.id=s.technician_id
JOIN visits v ON v.id=s.visit_id JOIN customers c ON c.id=v.customer_id
WHERE s.service_day=(SELECT value FROM metadata WHERE name='service_day')
ORDER BY t.name,s.slot;

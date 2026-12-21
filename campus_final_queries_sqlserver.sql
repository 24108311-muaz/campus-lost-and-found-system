/* =====================================================================
   CAMPUS LOST & FOUND SYSTEM - FINAL-TERM QUERIES  (SQL Server 2016 SP1+ / SSMS)
   Run AFTER campus_lost_found_portable.sql (the database must exist).
   SSMS: open this file, press F5. (GO separates batches; SSMS understands it.)
   Lines starting with "-- expected rows" tell you what you should see.
   ===================================================================== */

USE campus_lost_found;
GO

/* ======================================================================
   WEEK 9 - RELATIONAL ALGEBRA
   ====================================================================== */

-- SELECT (sigma): choose ROWS that match a condition
SELECT * FROM student WHERE dept_id = 1 AND enroll_year = 2024;
-- expected rows: 24

-- PROJECT (pi): choose COLUMNS
SELECT full_name, email FROM student WHERE student_id <= 20;
-- expected rows: 20

-- RENAME (rho): give columns and tables new names (aliases)
SELECT c.category_id AS type_no, c.category_name AS item_type FROM category c;
-- expected rows: 12

-- UNION: students who filed a lost report OR made a claim (duplicates removed)
SELECT student_id FROM lost_report
UNION
SELECT student_id FROM claim;
-- expected rows: 1036

-- INTERSECTION: students who filed a lost report AND made a claim
SELECT DISTINCT student_id FROM lost_report
WHERE student_id IN (SELECT student_id FROM claim);
-- expected rows: 594

-- Same thing with the INTERSECT keyword (SQL Server, or MySQL 8.0.31+):
-- SELECT student_id FROM lost_report INTERSECT SELECT student_id FROM claim;

-- MINUS (set difference): students who filed a lost report but NEVER made a claim
SELECT DISTINCT student_id FROM lost_report
WHERE student_id NOT IN (SELECT student_id FROM claim);
-- expected rows: 302

-- Same thing with the EXCEPT keyword (SQL Server, or MySQL 8.0.31+):
-- SELECT student_id FROM lost_report EXCEPT SELECT student_id FROM claim;

-- CARTESIAN PRODUCT: every department paired with every category (12 x 12 rows)
SELECT d.dept_name, c.category_name
FROM department d CROSS JOIN category c;
-- expected rows: 144


/* ======================================================================
   WEEK 10 - JOINS AND VIEWS
   ====================================================================== */

-- EQUIJOIN: lost reports with student, item and place (modern syntax)
SELECT lr.lost_id, s.full_name, i.item_name, l.building, lr.date_lost
FROM lost_report lr
JOIN student  s ON lr.student_id  = s.student_id
JOIN item     i ON lr.item_id     = i.item_id
JOIN location l ON lr.location_id = l.location_id
WHERE lr.lost_id <= 10;
-- expected rows: 10

-- EQUIJOIN, old WHERE-style (same result)
SELECT lr.lost_id, s.full_name
FROM lost_report lr, student s
WHERE lr.student_id = s.student_id AND lr.lost_id <= 10;
-- expected rows: 10

-- NATURAL JOIN: joins on the column with the SAME NAME (dept_id) automatically
-- SQL Server has no NATURAL JOIN. Use the equijoin above, or:
-- SELECT s.student_id, s.full_name, d.dept_name FROM student s JOIN department d ON s.dept_id = d.dept_id WHERE s.student_id <= 5;

-- LEFT OUTER JOIN: ALL students, even those who never lost anything (NULL = no report)
SELECT s.student_id, s.full_name, lr.lost_id
FROM student s LEFT JOIN lost_report lr ON s.student_id = lr.student_id
WHERE lr.lost_id IS NULL;
-- expected rows: 604

-- RIGHT OUTER JOIN: ALL found items, even those nobody has claimed
SELECT f.found_id, f.date_found, c.claim_id
FROM claim c RIGHT JOIN found_report f ON c.found_id = f.found_id
WHERE c.claim_id IS NULL;
-- expected rows: 385

-- CREATE VIEW: save a query as a virtual table
GO
CREATE OR ALTER VIEW v_open_lost_reports AS
SELECT lr.lost_id, s.full_name, i.item_name, i.color, l.building, lr.date_lost
FROM lost_report lr
JOIN student s  ON lr.student_id  = s.student_id
JOIN item i     ON lr.item_id     = i.item_id
JOIN location l ON lr.location_id = l.location_id
WHERE lr.report_status = 'Open';
GO

-- CREATE VIEW (second one)
GO
CREATE OR ALTER VIEW v_pending_claims AS
SELECT c.claim_id, s.full_name, i.item_name, f.storage_shelf, c.claim_date
FROM claim c
JOIN student s      ON c.student_id = s.student_id
JOIN found_report f ON c.found_id   = f.found_id
JOIN item i         ON f.item_id    = i.item_id
WHERE c.claim_status = 'Pending';
GO

-- Use the views like normal tables
SELECT * FROM v_open_lost_reports WHERE building = 'Cafeteria';
-- expected rows: 28

SELECT COUNT(*) AS pending_claims FROM v_pending_claims;
-- expected rows: 1

-- REPLACE a view (change its definition)
GO
CREATE OR ALTER VIEW v_pending_claims AS
SELECT c.claim_id, s.full_name, s.phone, i.item_name, f.storage_shelf, c.claim_date
FROM claim c
JOIN student s      ON c.student_id = s.student_id
JOIN found_report f ON c.found_id   = f.found_id
JOIN item i         ON f.item_id    = i.item_id
WHERE c.claim_status = 'Pending';
GO

-- A throw-away view, so we can show DROP VIEW
GO
CREATE OR ALTER VIEW v_demo_items AS
SELECT item_id, item_name FROM item WHERE item_id <= 5;
GO

-- DROP VIEW: delete a view
DROP VIEW v_demo_items;


/* ======================================================================
   WEEK 11 - SUBQUERIES, AGGREGATES, GROUP BY, HAVING
   ====================================================================== */

-- Subquery with IN: students who lost something in the Cafeteria
SELECT student_id, full_name FROM student
WHERE student_id IN (SELECT lr.student_id FROM lost_report lr
                     JOIN location l ON lr.location_id = l.location_id
                     WHERE l.building = 'Cafeteria');
-- expected rows: 76

-- Scalar subquery: lost reports filed on the most recent date
SELECT * FROM lost_report
WHERE date_lost = (SELECT MAX(date_lost) FROM lost_report);
-- expected rows: 3

-- Subquery with EXISTS: found items that have at least one claim
SELECT f.found_id, f.date_found FROM found_report f
WHERE EXISTS (SELECT 1 FROM claim c WHERE c.found_id = f.found_id);
-- expected rows: 915

-- Subquery with NOT EXISTS: found items nobody has claimed (candidates for disposal)
SELECT f.found_id, f.date_found FROM found_report f
WHERE NOT EXISTS (SELECT 1 FROM claim c WHERE c.found_id = f.found_id);
-- expected rows: 385

-- Aggregate functions: COUNT, MIN, MAX, AVG
SELECT COUNT(*) AS total_students, MIN(enroll_year) AS earliest,
       MAX(enroll_year) AS latest, AVG(enroll_year) AS average_year
FROM student;
-- expected rows: 1

-- Aggregate with CASE: how many claims in each state
SELECT COUNT(*) AS total_claims,
       SUM(CASE WHEN claim_status = 'Approved' THEN 1 ELSE 0 END) AS approved,
       SUM(CASE WHEN claim_status = 'Pending'  THEN 1 ELSE 0 END) AS pending,
       SUM(CASE WHEN claim_status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
FROM claim;
-- expected rows: 1

-- GROUP BY: lost reports per building (hot-spot report)
SELECT l.building, COUNT(*) AS total_lost
FROM lost_report lr JOIN location l ON lr.location_id = l.location_id
GROUP BY l.building
ORDER BY total_lost DESC;
-- expected rows: 15

-- HAVING: only buildings with more than 90 lost reports
SELECT l.building, COUNT(*) AS total_lost
FROM lost_report lr JOIN location l ON lr.location_id = l.location_id
GROUP BY l.building
HAVING COUNT(*) > 90
ORDER BY total_lost DESC;
-- expected rows: 6

-- GROUP BY with a JOIN: recovery rate per item category
SELECT c.category_name, COUNT(*) AS lost_reports,
       SUM(CASE WHEN lr.report_status = 'Matched' THEN 1 ELSE 0 END) AS recovered
FROM lost_report lr
JOIN item i     ON lr.item_id = i.item_id
JOIN category c ON i.category_id = c.category_id
GROUP BY c.category_name
ORDER BY recovered DESC;
-- expected rows: 12

-- Students with 2 or more claims
SELECT student_id, COUNT(*) AS claims_made FROM claim
GROUP BY student_id HAVING COUNT(*) >= 2
ORDER BY claims_made DESC;
-- expected rows: 214


/* ======================================================================
   WEEK 12 - FILTERING, SORTING, AND A TABLE WITH CONSTRAINTS
   ====================================================================== */

-- DISTINCT: remove duplicates
SELECT DISTINCT color FROM item ORDER BY color;
-- expected rows: 12

-- TOP rows (SQL Server: TOP n, MySQL: LIMIT n): the 5 newest items
SELECT TOP 5  item_id, item_name, color FROM item
ORDER BY item_id DESC
;
-- expected rows: 5

-- LIKE: pattern search (% means any characters)
SELECT item_id, item_name FROM item WHERE item_name LIKE '%Umbrella%';
-- expected rows: 203

-- IN: match any value in a list
SELECT item_id, item_name, color FROM item WHERE color IN ('Red', 'Blue');
-- expected rows: 446

-- BETWEEN: a range of dates
SELECT lost_id, date_lost FROM lost_report
WHERE date_lost BETWEEN '2026-01-01' AND '2026-01-31';
-- expected rows: 111

-- Logical operators AND / OR / NOT
SELECT item_id, item_name, color, status FROM item
WHERE (color = 'Black' OR color = 'Navy') AND NOT status = 'Claimed' AND category_id = 1;
-- expected rows: 20

-- ORDER BY two columns
SELECT student_id, full_name, enroll_year FROM student
WHERE dept_id = 1
ORDER BY enroll_year DESC, full_name ASC;
-- expected rows: 127

-- Re-run safe: remove the table if it exists (works in both systems, 2016+)
DROP TABLE IF EXISTS feedback;

-- CREATE a new table with attribute, key, referential and CHECK-on-tuple constraints
CREATE TABLE feedback (
    feedback_id INT          NOT NULL,
    claim_id    INT          NOT NULL,
    rating      INT          NOT NULL,
    comments    VARCHAR(200),
    given_on    DATE         NOT NULL,
    CONSTRAINT pk_feedback       PRIMARY KEY (feedback_id),
    CONSTRAINT uq_feedback_claim UNIQUE (claim_id),
    CONSTRAINT ck_rating         CHECK (rating BETWEEN 1 AND 5),
    CONSTRAINT ck_feedback_date  CHECK (given_on >= '2024-01-01'),
    CONSTRAINT ck_low_needs_note CHECK (rating >= 4 OR comments IS NOT NULL),
    CONSTRAINT fk_feedback_claim FOREIGN KEY (claim_id) REFERENCES claim (claim_id)
);

-- Fill the new table (60 rows; each rating belongs to an approved claim)
INSERT INTO feedback (feedback_id, claim_id, rating, comments, given_on) VALUES
  (1, 1, 4, 'Staff asked too many questions', '2026-10-28'),
  (2, 2, 4, 'Got my item back, thank you', '2026-10-29'),
  (3, 3, 4, 'Got my item back, thank you', '2026-10-22'),
  (4, 4, 5, NULL, '2026-10-29'),
  (5, 5, 3, 'Easy process', '2026-10-31'),
  (6, 6, 5, 'Staff asked too many questions', '2026-10-31'),
  (7, 7, 4, 'Item was damaged', '2026-10-21'),
  (8, 8, 3, 'Quick and polite service', '2026-10-21'),
  (9, 9, 5, 'Item was damaged', '2026-10-21'),
  (10, 10, 3, 'Long waiting time', '2026-10-28'),
  (11, 11, 4, NULL, '2026-10-24'),
  (12, 12, 4, NULL, '2026-10-31'),
  (13, 13, 5, 'Staff asked too many questions', '2026-10-29'),
  (14, 14, 1, 'Quick and polite service', '2026-10-25'),
  (15, 15, 5, NULL, '2026-10-25'),
  (16, 16, 5, 'Quick and polite service', '2026-10-27'),
  (17, 17, 5, NULL, '2026-10-22'),
  (18, 18, 1, 'Easy process', '2026-10-21'),
  (19, 19, 5, 'Quick and polite service', '2026-10-28'),
  (20, 20, 5, 'Staff asked too many questions', '2026-10-22'),
  (21, 21, 4, NULL, '2026-10-31'),
  (22, 22, 5, NULL, '2026-10-26'),
  (23, 23, 5, NULL, '2026-10-22'),
  (24, 24, 5, 'Quick and polite service', '2026-10-21'),
  (25, 25, 4, NULL, '2026-10-31'),
  (26, 26, 4, NULL, '2026-10-24'),
  (27, 27, 1, 'Got my item back, thank you', '2026-10-27'),
  (28, 28, 4, NULL, '2026-10-27'),
  (29, 29, 1, 'Quick and polite service', '2026-10-25'),
  (30, 30, 3, 'Item was damaged', '2026-10-25'),
  (31, 31, 1, 'Quick and polite service', '2026-10-24'),
  (32, 32, 5, 'Item was damaged', '2026-10-31'),
  (33, 33, 4, NULL, '2026-10-23'),
  (34, 34, 5, NULL, '2026-10-30'),
  (35, 35, 5, NULL, '2026-10-22'),
  (36, 36, 5, NULL, '2026-10-31'),
  (37, 37, 5, 'Long waiting time', '2026-10-30'),
  (38, 38, 4, 'Staff asked too many questions', '2026-10-30'),
  (39, 39, 5, NULL, '2026-10-31'),
  (40, 40, 5, 'Item was damaged', '2026-10-24'),
  (41, 41, 4, NULL, '2026-10-31'),
  (42, 42, 2, 'Got my item back, thank you', '2026-10-31'),
  (43, 43, 1, 'Staff asked too many questions', '2026-10-30'),
  (44, 44, 5, NULL, '2026-10-22'),
  (45, 45, 5, 'Got my item back, thank you', '2026-10-27'),
  (46, 46, 5, 'Item was damaged', '2026-10-28'),
  (47, 47, 5, NULL, '2026-10-22'),
  (48, 48, 5, NULL, '2026-10-31'),
  (49, 49, 3, 'Item was damaged', '2026-10-22'),
  (50, 50, 5, 'Got my item back, thank you', '2026-10-21'),
  (51, 51, 5, NULL, '2026-10-24'),
  (52, 52, 5, NULL, '2026-10-26'),
  (53, 53, 4, 'Quick and polite service', '2026-10-26'),
  (54, 54, 5, NULL, '2026-10-26'),
  (55, 55, 4, 'Item was damaged', '2026-10-23'),
  (56, 56, 4, 'Staff asked too many questions', '2026-10-26'),
  (57, 57, 4, 'Quick and polite service', '2026-10-30'),
  (58, 58, 4, NULL, '2026-10-25'),
  (59, 59, 5, 'Quick and polite service', '2026-10-28'),
  (60, 60, 4, 'Easy process', '2026-10-23');

-- Use it: average rating per category (a 4-table JOIN + GROUP BY)
SELECT cat.category_name, COUNT(*) AS feedback_count, AVG(fb.rating) AS avg_rating
FROM feedback fb
JOIN claim c         ON fb.claim_id = c.claim_id
JOIN found_report f  ON c.found_id  = f.found_id
JOIN item i          ON f.item_id   = i.item_id
JOIN category cat    ON i.category_id = cat.category_id
GROUP BY cat.category_name
ORDER BY avg_rating DESC;
-- expected rows: 12


/* ======================================================================
   WEEK 13 - NORMALIZATION CHECKS (see report for the full explanation)
   ====================================================================== */

-- 1NF: every column holds one atomic value, no repeating groups.
-- 2NF: every primary key is a single column, so no partial dependency is possible.
-- 3NF: no non-key column depends on another non-key column
--      (department name lives in department, not in student).
-- A data-quality check that supports the design: no found item has 2 APPROVED claims.

-- Should return ZERO rows (a returned row would be a data error)
SELECT found_id, COUNT(*) AS approved_claims FROM claim
WHERE claim_status = 'Approved'
GROUP BY found_id HAVING COUNT(*) > 1;
-- expected rows: 0

-- Should return ZERO rows: approved claims whose item is not marked Claimed
SELECT c.claim_id FROM claim c
JOIN found_report f ON c.found_id = f.found_id
JOIN item i ON f.item_id = i.item_id
WHERE c.claim_status = 'Approved' AND i.status <> 'Claimed';
-- expected rows: 0


/* ======================================================================
   WEEK 14 - INDEXING AND BACKUP
   ====================================================================== */

-- CREATE INDEX: speeds up searches on columns we filter by often
CREATE INDEX idx_item_color ON item (color);

CREATE INDEX idx_lost_date ON lost_report (date_lost);

CREATE INDEX idx_claim_status ON claim (claim_status);

-- List indexes on a table
EXEC sp_helpindex 'item';

-- DROP INDEX (same syntax on both systems)
DROP INDEX idx_claim_status ON claim;

/* BACKUP (SQL Server): change the folder to one that exists on your PC, then run it. */
-- BACKUP DATABASE campus_lost_found TO DISK = 'C:\Backup\campus_lost_found.bak' WITH FORMAT;
-- RESTORE:  RESTORE DATABASE campus_lost_found FROM DISK = 'C:\Backup\campus_lost_found.bak' WITH REPLACE;
-- Or use SSMS: right-click the database > Tasks > Back Up...

/* BONUS (SQL Server only): the database itself blocks a second APPROVED claim per found item */
-- CREATE UNIQUE INDEX ux_one_approved_claim ON claim (found_id) WHERE claim_status = 'Approved';

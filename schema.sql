CREATE DATABASE IF NOT EXISTS staff_register;
USE staff_register;

CREATE TABLE IF NOT EXISTS teachers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    dept VARCHAR(100) NOT NULL,
    period_1 VARCHAR(150) NULL,
    period_2 VARCHAR(150) NULL,
    period_3 VARCHAR(150) NULL,
    period_4 VARCHAR(150) NULL,
    period_5 VARCHAR(150) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

INSERT INTO teachers (name, dept, period_1, period_2, period_3, period_4, period_5) VALUES
('Anjali Mehta','Mathematics','10A · Algebra',NULL,'9B · Geometry','10A · Algebra',NULL),
('Rohan Kulkarni','Mathematics',NULL,'9A · Trigonometry',NULL,'11C · Calculus','9A · Trigonometry'),
('Sunita Rao','Mathematics','11C · Statistics',NULL,NULL,NULL,'10B · Algebra'),
('Devendra Pillai','Science','9B · Physics','9B · Physics',NULL,NULL,'10A · Physics'),
('Meera Iyer','Science',NULL,'10B · Chemistry','9A · Chemistry',NULL,NULL),
('Kabir Sheikh','Science','11C · Biology',NULL,NULL,'9B · Biology','10A · Biology'),
('Fatima Ansari','English',NULL,'9A · Literature','10B · Grammar',NULL,NULL),
('Karan Malhotra','English','10A · Literature',NULL,NULL,'9B · Comprehension','11C · Literature'),
('Sneha Kapoor','History',NULL,'11C · World History',NULL,'10A · Civics',NULL),
('Arvind Bose','History','9A · Ancient History','9A · Ancient History',NULL,NULL,'10B · Civics'),
('Neha Joshi','Computer Science',NULL,NULL,'11C · Programming','10B · Programming',NULL),
('Vikram Nair','Computer Science','9B · Basics of CS',NULL,NULL,NULL,'11C · Data Structures');

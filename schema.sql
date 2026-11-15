CREATE DATABASE IF NOT EXISTS staff_register CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE staff_register;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin','staff') NOT NULL DEFAULT 'staff',
    active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS teachers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    dept VARCHAR(100) NOT NULL,
    active TINYINT(1) NOT NULL DEFAULT 1,
    period_1 VARCHAR(150) NULL,
    period_2 VARCHAR(150) NULL,
    period_3 VARCHAR(150) NULL,
    period_4 VARCHAR(150) NULL,
    period_5 VARCHAR(150) NULL,
    period_6 VARCHAR(150) NULL,
    period_7 VARCHAR(150) NULL,
    period_8 VARCHAR(150) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_teachers_active (active),
    INDEX idx_teachers_dept (dept)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS leave_requests (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    teacher_id INT NOT NULL,
    leave_date DATE NOT NULL,
    reporter VARCHAR(100) NOT NULL,
    reason VARCHAR(500) NULL,
    status ENUM('pending','verified','rejected') NOT NULL DEFAULT 'pending',
    filed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verifier VARCHAR(100) NULL,
    verified_at TIMESTAMP NULL,
    CONSTRAINT fk_leave_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id),
    INDEX idx_leave_day (leave_date, status),
    INDEX idx_leave_teacher_day (teacher_id, leave_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS substitutions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    work_date DATE NOT NULL,
    teacher_id INT NOT NULL,
    period TINYINT NOT NULL,
    substitute_id INT NOT NULL,
    assigned_by VARCHAR(100) NOT NULL,
    assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sub_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id),
    CONSTRAINT fk_substitute_teacher FOREIGN KEY (substitute_id) REFERENCES teachers(id),
    CONSTRAINT chk_period CHECK (period BETWEEN 1 AND 8),
    UNIQUE KEY uq_class_cover (work_date, teacher_id, period),
    UNIQUE KEY uq_sub_cover (work_date, substitute_id, period),
    INDEX idx_sub_day (work_date)
) ENGINE=InnoDB;

INSERT INTO teachers (name, dept, period_1, period_2, period_3, period_4, period_5)
SELECT * FROM (
    SELECT 'Anjali Mehta','Mathematics','10A · Algebra',NULL,'9B · Geometry','10A · Algebra',NULL UNION ALL
    SELECT 'Rohan Kulkarni','Mathematics',NULL,'9A · Trigonometry',NULL,'11C · Calculus','9A · Trigonometry' UNION ALL
    SELECT 'Sunita Rao','Mathematics','11C · Statistics',NULL,NULL,NULL,'10B · Algebra' UNION ALL
    SELECT 'Devendra Pillai','Science','9B · Physics','9B · Physics',NULL,NULL,'10A · Physics' UNION ALL
    SELECT 'Meera Iyer','Science',NULL,'10B · Chemistry','9A · Chemistry',NULL,NULL UNION ALL
    SELECT 'Kabir Sheikh','Science','11C · Biology',NULL,NULL,'9B · Biology','10A · Biology' UNION ALL
    SELECT 'Fatima Ansari','English',NULL,'9A · Literature','10B · Grammar',NULL,NULL UNION ALL
    SELECT 'Karan Malhotra','English','10A · Literature',NULL,NULL,'9B · Comprehension','11C · Literature' UNION ALL
    SELECT 'Sneha Kapoor','History',NULL,'11C · World History',NULL,'10A · Civics',NULL UNION ALL
    SELECT 'Arvind Bose','History','9A · Ancient History','9A · Ancient History',NULL,NULL,'10B · Civics' UNION ALL
    SELECT 'Neha Joshi','Computer Science',NULL,NULL,'11C · Programming','10B · Programming',NULL UNION ALL
    SELECT 'Vikram Nair','Computer Science','9B · Basics of CS',NULL,NULL,NULL,'11C · Data Structures'
) AS seed
WHERE NOT EXISTS (SELECT 1 FROM teachers LIMIT 1);

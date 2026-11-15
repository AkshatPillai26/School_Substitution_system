-- Run as a MySQL administrator AFTER schema.sql if you want a restricted application DB user.
CREATE USER IF NOT EXISTS 'staff_app'@'localhost' IDENTIFIED BY 'CHANGE_THIS_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON staff_register.* TO 'staff_app'@'localhost';
FLUSH PRIVILEGES;

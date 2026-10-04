import os
from flask import Flask, jsonify, request, send_from_directory
import mysql.connector
from mysql.connector import Error

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=BASE_DIR, static_url_path='')

DB_CONFIG = {
    'host': os.getenv('MYSQL_HOST', '127.0.0.1'),
    'port': int(os.getenv('MYSQL_PORT', '3306')),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', ''),
    'database': os.getenv('MYSQL_DATABASE', 'staff_register'),
}


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def teacher_json(row):
    return {
        'id': row[0],
        'name': row[1],
        'dept': row[2],
        'periods': {
            '1': row[3], '2': row[4], '3': row[5], '4': row[6], '5': row[7]
        }
    }


@app.get('/')
def index():
    return send_from_directory(BASE_DIR, 'index.html')


@app.get('/api/teachers')
def get_teachers():
    try:
        db = get_db()
        cur = db.cursor()
        cur.execute('''
            SELECT id, name, dept, period_1, period_2, period_3, period_4, period_5
            FROM teachers ORDER BY id
        ''')
        rows = cur.fetchall()
        cur.close(); db.close()
        return jsonify([teacher_json(r) for r in rows])
    except Error as e:
        return jsonify({'error': str(e)}), 500


@app.post('/api/teachers')
def create_teacher():
    data = request.get_json(force=True)
    required = ['name', 'dept']
    if not all(data.get(k) for k in required):
        return jsonify({'error': 'name and dept are required'}), 400
    periods = data.get('periods', {})
    try:
        db = get_db(); cur = db.cursor()
        cur.execute('''
            INSERT INTO teachers (name, dept, period_1, period_2, period_3, period_4, period_5)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        ''', (data['name'], data['dept'], periods.get('1'), periods.get('2'), periods.get('3'), periods.get('4'), periods.get('5')))
        db.commit(); new_id = cur.lastrowid
        cur.close(); db.close()
        return jsonify({'id': new_id, **data}), 201
    except Error as e:
        return jsonify({'error': str(e)}), 500


@app.put('/api/teachers/<int:teacher_id>')
def update_teacher(teacher_id):
    data = request.get_json(force=True)
    periods = data.get('periods', {})
    try:
        db = get_db(); cur = db.cursor()
        cur.execute('''
            UPDATE teachers
            SET name=%s, dept=%s, period_1=%s, period_2=%s, period_3=%s, period_4=%s, period_5=%s
            WHERE id=%s
        ''', (data.get('name'), data.get('dept'), periods.get('1'), periods.get('2'), periods.get('3'), periods.get('4'), periods.get('5'), teacher_id))
        db.commit()
        if cur.rowcount == 0:
            cur.close(); db.close()
            return jsonify({'error': 'Teacher not found'}), 404
        cur.close(); db.close()
        return jsonify({'message': 'Teacher updated'})
    except Error as e:
        return jsonify({'error': str(e)}), 500


@app.delete('/api/teachers/<int:teacher_id>')
def delete_teacher(teacher_id):
    try:
        db = get_db(); cur = db.cursor()
        cur.execute('DELETE FROM teachers WHERE id=%s', (teacher_id,))
        db.commit()
        if cur.rowcount == 0:
            cur.close(); db.close()
            return jsonify({'error': 'Teacher not found'}), 404
        cur.close(); db.close()
        return jsonify({'message': 'Teacher deleted'})
    except Error as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.getenv('PORT', '5000')))

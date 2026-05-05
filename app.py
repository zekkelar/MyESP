from flask import Flask, jsonify, request
from flask_cors import CORS
from database import get_db

app = Flask(__name__)
CORS(app)

# ============================================
# API: LOGIN
# ============================================
@app.route('/api/v1/auth/login', methods=['POST'])
def login():
    data = request.json
    nik = data.get('nik', '').strip()
    
    if not nik:
        return jsonify({'error': 'NIK tidak boleh kosong'}), 400
    
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE nik = ?', (nik,)).fetchone()
    db.close()
    
    if user is None:
        return jsonify({'error': 'NIK tidak terdaftar'}), 404
    
    return jsonify({
        'id': user['id'],
        'nik': user['nik'],
        'nama': user['nama'],
        'message': 'Login berhasil'
    })
# ============================================
# API: GET SILOS
# ============================================
@app.route('/api/v1/silos', methods=['GET'])
def get_silos():
    db = get_db()
    silos = db.execute('SELECT * FROM silos').fetchall()
    db.close()
    
    result = []
    for s in silos:
        result.append({
            'id': s['id'],
            'nama': s['nama'],
            'nomor': s['nomor'],
            'lokasi': s['lokasi'],
            'status': s['status']
        })
    
    return jsonify(result)

from datetime import date

# ============================================
# API: ASSIGN SILO (User pilih silo hari ini)
# ============================================
@app.route('/api/v1/assign', methods=['POST'])
def assign_silo():
    data = request.json
    user_id = data.get('user_id')
    silo_id = data.get('silo_id')
    today = str(date.today())
    
    # Validasi
    if not user_id or not silo_id:
        return jsonify({'error': 'user_id dan silo_id wajib'}), 400
    
    db = get_db()
    
    # Cek user ada?
    user = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user:
        db.close()
        return jsonify({'error': 'User tidak ditemukan'}), 404
    
    # Cek silo ada & running?
    silo = db.execute('SELECT * FROM silos WHERE id = ?', (silo_id,)).fetchone()
    if not silo:
        db.close()
        return jsonify({'error': 'Silo tidak ditemukan'}), 404
    
    if silo['status'] != 'running':
        db.close()
        return jsonify({'error': 'Silo sedang maintenance'}), 400
    
    # Cek user sudah assign hari ini?
    existing = db.execute(
        'SELECT * FROM daily_assignments WHERE user_id = ? AND tanggal = ?',
        (user_id, today)
    ).fetchone()
    
    if existing:
        db.close()
        return jsonify({
            'error': 'Anda sudah memilih silo hari ini',
            'silo_id': existing['silo_id']
        }), 400
    
    # Insert assignment
    db.execute(
        'INSERT INTO daily_assignments (user_id, silo_id, tanggal) VALUES (?, ?, ?)',
        (user_id, silo_id, today)
    )
    db.commit()
    db.close()
    
    return jsonify({
        'message': f'Berhasil assign ke {silo["nama"]}',
        'user_id': user_id,
        'silo_id': silo_id,
        'nama_silo': silo['nama'],
        'tanggal': today
    })


# ============================================
# API: CHECK SPIN (sudah spin di silo ini?)
# ============================================
@app.route('/api/v1/spins/check', methods=['GET'])
def check_spin():
    silo_id = request.args.get('silo_id')
    today = str(date.today())
    
    if not silo_id:
        return jsonify({'error': 'silo_id wajib'}), 400
    
    db = get_db()
    spin = db.execute(
        'SELECT * FROM spin_logs WHERE silo_id = ? AND spin_date = ?',
        (silo_id, today)
    ).fetchone()
    db.close()
    
    if spin:
        return jsonify({
            'has_spun': True,
            'panel': spin['panel_user_id'],
            'mixer1': spin['mixer1_user_id'],
            'mixer2': spin['mixer2_user_id']
        })
    else:
        return jsonify({'has_spun': False})


# ============================================
# API: SUBMIT SPIN (user spin, simpan hasil)
# ============================================
@app.route('/api/v1/spins/submit', methods=['POST'])
def submit_spin():
    data = request.json
    user_id = data.get('user_id')
    silo_id = data.get('silo_id')
    panel_id = data.get('panel_user_id')
    mixer1_id = data.get('mixer1_user_id')
    mixer2_id = data.get('mixer2_user_id')
    today = str(date.today())
    
    # Validasi
    if not all([user_id, silo_id, panel_id, mixer1_id, mixer2_id]):
        return jsonify({'error': 'Semua field wajib diisi'}), 400
    
    db = get_db()
    
    # Cek user sudah assign ke silo ini?
    assign = db.execute(
        'SELECT * FROM daily_assignments WHERE user_id = ? AND silo_id = ? AND tanggal = ?',
        (user_id, silo_id, today)
    ).fetchone()
    
    if not assign:
        db.close()
        return jsonify({'error': 'Anda belum assign ke silo ini'}), 400
    
    # Cek silo ini sudah ada yang spin?
    existing = db.execute(
        'SELECT * FROM spin_logs WHERE silo_id = ? AND spin_date = ?',
        (silo_id, today)
    ).fetchone()
    
    if existing:
        db.close()
        return jsonify({'error': 'Silo ini sudah spin hari ini'}), 400
    
    # Simpan spin
    db.execute('''
        INSERT INTO spin_logs (silo_id, panel_user_id, mixer1_user_id, mixer2_user_id, spun_by, spin_date)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (silo_id, panel_id, mixer1_id, mixer2_id, user_id, today))
    
    # Ambil nama-nama buat response
    panel = db.execute('SELECT nama FROM users WHERE id = ?', (panel_id,)).fetchone()
    mixer1 = db.execute('SELECT nama FROM users WHERE id = ?', (mixer1_id,)).fetchone()
    mixer2 = db.execute('SELECT nama FROM users WHERE id = ?', (mixer2_id,)).fetchone()
    
    db.commit()
    db.close()
    
    return jsonify({
        'message': 'Spin berhasil',
        'silo_id': silo_id,
        'panel': {'id': panel_id, 'nama': panel['nama']},
        'mixer1': {'id': mixer1_id, 'nama': mixer1['nama']},
        'mixer2': {'id': mixer2_id, 'nama': mixer2['nama']},
        'tanggal': today
    })


@app.route('/api/v1/inputs/submit', methods=['POST'])
def submit_input():
    data = request.json
    user_id = data.get('user_id')
    silo_id = data.get('silo_id')
    jam_masuk = data.get('jam_masuk')
    jam_keluar = data.get('jam_keluar')
    no_dt = data.get('no_dt', '')
    no_tdt = data.get('no_tdt', '')
    tipe_ash = data.get('tipe_ash', '')
    today = str(date.today())
    
    if not all([user_id, silo_id, jam_masuk, jam_keluar]):
        return jsonify({'error': 'user_id, silo_id, jam_masuk, jam_keluar wajib'}), 400
    
    db = get_db()
    
    # Cek spin (LONGGARIN: kalau ga ada spin, kasih point aja ke user sendiri)
    spin = db.execute(
        'SELECT * FROM spin_logs WHERE silo_id = ? AND spin_date = ?',
        (silo_id, today)
    ).fetchone()
    
    if not spin:
        # Belum spin → point cuma ke user yang input (sementara)
        cursor = db.execute('''
            INSERT INTO inputs (user_id, silo_id, jam_masuk, jam_keluar, no_dt, no_tdt, tipe_ash, input_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, silo_id, jam_masuk, jam_keluar, no_dt, no_tdt, tipe_ash, today))
        
        input_id = cursor.lastrowid
        
        # Point cuma ke user sendiri
        db.execute('''
            INSERT INTO points (input_id, user_id, silo_id, points, role, point_date)
            VALUES (?, ?, ?, 3, 'panel', ?)
        ''', (input_id, user_id, silo_id, today))
        
        db.commit()
        db.close()
        
        return jsonify({
            'message': 'Input berhasil (belum spin, point sementara)',
            'input_id': input_id,
            'points': {
                'panel': {'nama': 'Anda', 'point': '+3'},
                'mixer1': {'nama': '-', 'point': '0'},
                'mixer2': {'nama': '-', 'point': '0'}
            },
            'tanggal': today
        })
    
    # Insert input (dengan tipe_ash)
    cursor = db.execute('''
        INSERT INTO inputs (user_id, silo_id, jam_masuk, jam_keluar, no_dt, no_tdt, tipe_ash, input_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, silo_id, jam_masuk, jam_keluar, no_dt, no_tdt, tipe_ash, today))
    
    input_id = cursor.lastrowid
    
    # Insert points (3 orang)
    db.execute('''
        INSERT INTO points (input_id, user_id, silo_id, points, role, point_date)
        VALUES (?, ?, ?, 3, 'panel', ?)
    ''', (input_id, spin['panel_user_id'], silo_id, today))
    
    db.execute('''
        INSERT INTO points (input_id, user_id, silo_id, points, role, point_date)
        VALUES (?, ?, ?, 2, 'mixer', ?)
    ''', (input_id, spin['mixer1_user_id'], silo_id, today))
    
    db.execute('''
        INSERT INTO points (input_id, user_id, silo_id, points, role, point_date)
        VALUES (?, ?, ?, 2, 'mixer', ?)
    ''', (input_id, spin['mixer2_user_id'], silo_id, today))
    
    panel = db.execute('SELECT nama FROM users WHERE id = ?', (spin['panel_user_id'],)).fetchone()
    mixer1 = db.execute('SELECT nama FROM users WHERE id = ?', (spin['mixer1_user_id'],)).fetchone()
    mixer2 = db.execute('SELECT nama FROM users WHERE id = ?', (spin['mixer2_user_id'],)).fetchone()
    
    db.commit()
    db.close()
    
    return jsonify({
        'message': 'Input berhasil, point ditambahkan',
        'input_id': input_id,
        'points': {
            'panel': {'nama': panel['nama'].strip(), 'point': '+3'},
            'mixer1': {'nama': mixer1['nama'].strip(), 'point': '+2'},
            'mixer2': {'nama': mixer2['nama'].strip(), 'point': '+2'}
        },
        'tanggal': today
    })


# ============================================
# API: LEADERBOARD (global, bulan ini)
# ============================================
@app.route('/api/v1/leaderboard', methods=['GET'])
def leaderboard():
    today = date.today()
    month_start = today.replace(day=1).isoformat()
    
    db = get_db()
    rows = db.execute('''
        SELECT 
            u.id,
            u.nama,
            SUM(p.points) as total_points
        FROM points p
        JOIN users u ON u.id = p.user_id
        WHERE p.point_date >= ?
        GROUP BY p.user_id
        ORDER BY total_points DESC
    ''', (month_start,)).fetchall()
    db.close()
    
    result = []
    for i, row in enumerate(rows, 1):
        result.append({
            'rank': i,
            'id': row['id'],
            'nama': row['nama'].strip(),
            'total_points': row['total_points']
        })
    
    return jsonify({
        'bulan': f"{today.year}-{today.month:02d}",
        'leaderboard': result
    })


# ============================================
# API: MY POINTS
# ============================================
@app.route('/api/v1/points/mine', methods=['GET'])
def my_points():
    user_id = request.args.get('user_id')
    today = str(date.today())
    month_start = date.today().replace(day=1).isoformat()
    
    if not user_id:
        return jsonify({'error': 'user_id wajib'}), 400
    
    db = get_db()
    
    # Point hari ini
    daily = db.execute(
        'SELECT COALESCE(SUM(points), 0) as total FROM points WHERE user_id = ? AND point_date = ?',
        (user_id, today)
    ).fetchone()
    
    # Point bulan ini
    monthly = db.execute(
        'SELECT COALESCE(SUM(points), 0) as total FROM points WHERE user_id = ? AND point_date >= ?',
        (user_id, month_start)
    ).fetchone()
    
    db.close()
    
    return jsonify({
        'user_id': user_id,
        'point_hari_ini': daily['total'],
        'point_bulan_ini': monthly['total']
    })

# ============================================
# API: CHECK TODAY ASSIGNMENT
# ============================================
@app.route('/api/v1/assign/today', methods=['GET'])
def check_today_assignment():
    user_id = request.args.get('user_id')
    today = str(date.today())
    
    if not user_id:
        return jsonify({'error': 'user_id wajib'}), 400
    
    db = get_db()
    
    # Ambil user NIK
    user = db.execute('SELECT nik FROM users WHERE id = ?', (user_id,)).fetchone()
    
    assign = db.execute(
        'SELECT daily_assignments.*, silos.nama as silo_name FROM daily_assignments '
        'JOIN silos ON silos.id = daily_assignments.silo_id '
        'WHERE user_id = ? AND tanggal = ?',
        (user_id, today)
    ).fetchone()
    db.close()
    
    response = {
        'has_assigned': assign is not None,
        'nik': user['nik'] if user else ''  # ← TAMBAH NIK
    }
    
    if assign:
        response['silo_id'] = assign['silo_id']
        response['silo_name'] = assign['silo_name']
    
    return jsonify(response)

# ============================================
# API: UPDATE ASSIGN (Pindah Silo)
# ============================================
@app.route('/api/v1/assign/update', methods=['PUT'])
def update_assign():
    data = request.json
    user_id = data.get('user_id')
    new_silo_id = data.get('silo_id')
    today = str(date.today())
    
    if not user_id or not new_silo_id:
        return jsonify({'error': 'user_id dan silo_id wajib'}), 400
    
    db = get_db()
    
    # Cek user ada?
    user = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user:
        db.close()
        return jsonify({'error': 'User tidak ditemukan'}), 404
    
    # Cek silo ada & running?
    silo = db.execute('SELECT * FROM silos WHERE id = ?', (new_silo_id,)).fetchone()
    if not silo:
        db.close()
        return jsonify({'error': 'Silo tidak ditemukan'}), 404
    
    if silo['status'] != 'running':
        db.close()
        return jsonify({'error': 'Silo sedang maintenance'}), 400
    
    # Cek assignment hari ini
    assign = db.execute(
        'SELECT * FROM daily_assignments WHERE user_id = ? AND tanggal = ?',
        (user_id, today)
    ).fetchone()
    
    if not assign:
        db.close()
        return jsonify({'error': 'Anda belum memilih silo hari ini'}), 400
    
    if assign['silo_id'] == new_silo_id:
        db.close()
        return jsonify({'message': 'Anda sudah di silo ini', 'silo_id': new_silo_id})
    
    # Update assignment
    db.execute(
        'UPDATE daily_assignments SET silo_id = ? WHERE id = ?',
        (new_silo_id, assign['id'])
    )
    
    # Hapus spin log (karena pindah silo = harus spin ulang)
    db.execute(
        'DELETE FROM spin_logs WHERE silo_id = ? AND spin_date = ?',
        (assign['silo_id'], today)
    )
    
    db.commit()
    db.close()
    
    return jsonify({
        'message': f'Berhasil pindah ke {silo["nama"]}',
        'silo_id': new_silo_id,
        'silo_name': silo['nama'],
        'note': 'Silakan spin ulang di silo baru'
    })
# ============================================
# HOME
# ============================================

# ============================================
# API: DAILY LOGS (Semua input hari ini)
# ============================================
@app.route('/api/v1/inputs/today', methods=['GET'])
def get_today_inputs():
    today = str(date.today())
    
    db = get_db()
    rows = db.execute('''
        SELECT 
            i.id,
            i.jam_masuk,
            i.jam_keluar,
            i.no_dt,
            i.no_tdt,
            i.tipe_ash,
            i.input_date,
            u.nama as user_nama,
            s.nama as silo_nama
        FROM inputs i
        JOIN users u ON u.id = i.user_id
        JOIN silos s ON s.id = i.silo_id
        WHERE i.input_date = ?
        ORDER BY i.created_at DESC
    ''', (today,)).fetchall()
    db.close()
    
    result = []
    for row in rows:
        result.append({
            'id': row['id'],
            'jam_masuk': row['jam_masuk'],
            'jam_keluar': row['jam_keluar'],
            'no_dt': row['no_dt'],
            'no_tdt': row['no_tdt'],
            'tipe_ash': row['tipe_ash'],
            'user_nama': row['user_nama'].strip(),
            'silo_nama': row['silo_nama'],
            'input_date': row['input_date']
        })
    
    return jsonify({
        'tanggal': today,
        'total': len(result),
        'data': result
    })
    
@app.route('/')
def home():
    return jsonify({'status': 'OK', 'message': 'Harita API Running'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
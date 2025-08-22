from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)  # CORS'u etkinleştir

# Veritabanı bağlantısı
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

# Veritabanını başlat
def init_db():
    conn = get_db_connection()
    
    # Tabloları oluştur
    conn.execute('''
        CREATE TABLE IF NOT EXISTS kullanicilar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            isim TEXT NOT NULL,
            departman TEXT,
            pozisyon TEXT,
            eposta TEXT UNIQUE NOT NULL,
            sifre TEXT NOT NULL,
            yetki INTEGER NOT NULL DEFAULT 1
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS isler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            baslik TEXT NOT NULL,
            aciklama TEXT,
            tarih DATE NOT NULL,
            guncelleme_tarih DATE NOT NULL,
            personel TEXT NOT NULL,
            durum INTEGER NOT NULL DEFAULT 1
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS gonderici_tipi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tip TEXT NOT NULL
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS gondericiler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            isim TEXT,
            telefon TEXT,
            eposta TEXT,
            tip_id INTEGER,
            FOREIGN KEY (tip_id) REFERENCES gonderici_tipi (id)
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS yazi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            baslik TEXT NOT NULL,
            aciklama TEXT,
            tarih DATE NOT NULL,
            is_id INTEGER NOT NULL,
            yon INTEGER NOT NULL DEFAULT 0,
            gonderen_id INTEGER,
            FOREIGN KEY (is_id) REFERENCES isler (id),
            FOREIGN KEY (gonderen_id) REFERENCES gondericiler (id)
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS ekler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            yazi_id INTEGER NOT NULL,
            dosya_adi TEXT NOT NULL,
            orjinal_adi TEXT NOT NULL,
            FOREIGN KEY (yazi_id) REFERENCES yazi (id)
        )
    ''')
    
    # Örnek verileri ekle
    # Gönderici tipleri
    conn.execute("INSERT OR IGNORE INTO gonderici_tipi (id, tip) VALUES (1, 'Dış Kurum')")
    conn.execute("INSERT OR IGNORE INTO gonderici_tipi (id, tip) VALUES (2, 'Kurum İçi')")
    conn.execute("INSERT OR IGNORE INTO gonderici_tipi (id, tip) VALUES (3, 'Şahıs')")
    conn.execute("INSERT OR IGNORE INTO gonderici_tipi (id, tip) VALUES (4, 'Sulama')")
    
    # Örnek kullanıcılar
    conn.execute("INSERT OR IGNORE INTO kullanicilar (isim, departman, pozisyon, eposta, sifre, yetki) VALUES ('Ahmet Yılmaz', 'İdari', 'Memur', 'user1@example.com', 'password1', 1)")
    conn.execute("INSERT OR IGNORE INTO kullanicilar (isim, departman, pozisyon, eposta, sifre, yetki) VALUES ('Ayşe Demir', 'Yazışma', 'Şef', 'user2@example.com', 'password2', 2)")
    conn.execute("INSERT OR IGNORE INTO kullanicilar (isim, departman, pozisyon, eposta, sifre, yetki) VALUES ('Mehmet Kaya', 'Yönetim', 'Müdür', 'admin@example.com', 'admin123', 3)")
    
    # Örnek işler
    conn.execute("INSERT OR IGNORE INTO isler (baslik, aciklama, tarih, guncelleme_tarih, personel, durum) VALUES ('Vatandaş Şikayeti - Çöp Toplama', 'Mahallede çöp toplama saatlerine uyulmaması şikayeti', '2023-05-12', '2023-05-18', 'Ahmet Yılmaz', 1)")
    conn.execute("INSERT OR IGNORE INTO isler (baslik, aciklama, tarih, guncelleme_tarih, personel, durum) VALUES ('Altyapı Çalışması', 'Yol genişletme çalışması için izin talebi', '2023-05-10', '2023-05-15', 'Mehmet Kaya', 0)")
    
    conn.commit()
    conn.close()

# Ana sayfa
@app.route('/')
def index():
    return render_template('index.html')

# API Routes
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM kullanicilar WHERE eposta = ? AND sifre = ?', 
                       (email, password)).fetchone()
    conn.close()
    
    if user:
        return jsonify({
            'id': user['id'],
            'isim': user['isim'],
            'departman': user['departman'],
            'pozisyon': user['pozisyon'],
            'eposta': user['eposta'],
            'yetki': user['yetki']
        })
    else:
        return jsonify({'error': 'Geçersiz kullanıcı adı veya şifre'}), 401

@app.route('/api/jobs')
def get_jobs():
    conn = get_db_connection()
    jobs = conn.execute('SELECT * FROM is ORDER BY tarih DESC').fetchall()
    conn.close()
    
    jobs_list = [dict(job) for job in jobs]
    return jsonify(jobs_list)

@app.route('/api/jobs/<int:job_id>', methods=['PUT'])
def update_job(job_id):
    data = request.get_json()
    durum = data.get('durum')
    
    conn = get_db_connection()
    conn.execute('UPDATE is SET durum = ?, guncelleme_tarih = ? WHERE id = ?',
                (durum, datetime.now().strftime('%Y-%m-%d'), job_id))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/api/documents/<int:job_id>')
def get_documents(job_id):
    conn = get_db_connection()
    documents = conn.execute('''
        SELECT y.*, g.isim as gonderen_isim, g.telefon, g.eposta, gt.tip as gonderen_tip
        FROM yazi y 
        LEFT JOIN gondericiler g ON y.gonderen_id = g.id
        LEFT JOIN gonderici_tipi gt ON g.tip_id = gt.id
        WHERE y.is_id = ?
        ORDER BY y.tarih DESC
    ''', (job_id,)).fetchall()
    conn.close()
    
    documents_list = [dict(doc) for doc in documents]
    return jsonify(documents_list)

@app.route('/api/documents', methods=['POST'])
def add_document():
    try:
        # Form verilerini al
        baslik = request.form.get('baslik')
        aciklama = request.form.get('aciklama')
        tarih = request.form.get('tarih')
        is_id = request.form.get('is_id')
        yon = request.form.get('yon')
        gonderen_tip = request.form.get('gonderen_tip')
        gonderen_isim = request.form.get('gonderen_isim')
        gonderen_telefon = request.form.get('gonderen_telefon')
        gonderen_eposta = request.form.get('gonderen_eposta')
        
        conn = get_db_connection()
        
        # Gelen yazı ise gönderici ekle
        gonderen_id = None
        if yon == '0':  # Gelen yazı
            cursor = conn.execute(
                'INSERT INTO gondericiler (isim, telefon, eposta, tip_id) VALUES (?, ?, ?, ?)',
                (gonderen_isim, gonderen_telefon, gonderen_eposta, gonderen_tip)
            )
            gonderen_id = cursor.lastrowid
        
        # Yazıyı ekle
        cursor = conn.execute(
            'INSERT INTO yazi (baslik, aciklama, tarih, is_id, yon, gonderen_id) VALUES (?, ?, ?, ?, ?, ?)',
            (baslik, aciklama, tarih, is_id, yon, gonderen_id)
        )
        yazi_id = cursor.lastrowid
        
        # Ek dosyaları kaydet
        if 'ekler' in request.files:
            files = request.files.getlist('ekler')
            for file in files:
                if file.filename:
                    filename = f"{yazi_id}_{file.filename}"
                    file.save(os.path.join('uploads', filename))
                    
                    conn.execute(
                        'INSERT INTO ekler (yazi_id, dosya_adi, orjinal_adi) VALUES (?, ?, ?)',
                        (yazi_id, filename, file.filename)
                    )
        
        # İşin güncelleme tarihini güncelle
        conn.execute(
            'UPDATE isler SET guncelleme_tarih = ? WHERE id = ?',
            (datetime.now().strftime('%Y-%m-%d'), is_id)
        )
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Yazı başarıyla eklendi'})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/download/<filename>')
def download_file(filename):
    return send_file(os.path.join('uploads', filename), as_attachment=True)

if __name__ == '__main__':
    # Uploads klasörünü oluştur
    if not os.path.exists('uploads'):
        os.makedirs('uploads')
    
    # Veritabanını başlat
    init_db()
    
    # Uygulamayı çalıştır
    app.run(debug=True)
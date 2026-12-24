from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
import sqlite3, hashlib, json

DB = "kivy.db"
app = FastAPI(title="Ayam Bakar Kivy")

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS menu(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, deskripsi TEXT, harga INTEGER, foto TEXT, aktif INTEGER DEFAULT 1)")
    conn.execute("CREATE TABLE IF NOT EXISTS pelanggan(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, hp TEXT UNIQUE, sandi TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS pesanan(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, hp TEXT, alamat TEXT, isi TEXT, items TEXT, total INTEGER, tanggal TEXT, metode_bayar TEXT, status TEXT DEFAULT 'BARU', pembayaran TEXT DEFAULT 'BELUM LUNAS')")
    conn.execute("CREATE TABLE IF NOT EXISTS ulasan(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, bintang TEXT, teks TEXT, foto TEXT, tanggal TEXT)")
    if conn.execute("SELECT COUNT(*) FROM menu").fetchone()[0] == 0:
        data = [
            ("Ayam Bakar 1 Ekor", "1 Ekor Utuh + Sambal + Lalapan", 75000, "ayam1.jpg"),
            ("Paket Komplit", "Ayam Bakar + Nasi + Es Teh", 25000, "paket.jpg"),
            ("Ayam Bakar Per Potong", "1 Potong Ayam Bakar + Sambal", 18000, "ayam-potong.jpg"),
            ("Nasi Putih", "Nasi Putih Hangat", 7000, "nasi.jpg"),
            ("Sambal Terasi", "Sambal Terasi Pedas", 5000, "sambal.jpg"),
            ("Es Teh Manis", "Es Teh Manis Segar", 5000, "esteh.jpg"),
        ]
        conn.executemany("INSERT INTO menu(nama,deskripsi,harga,foto) VALUES(?,?,?,?)", data)
    conn.commit(); conn.close()

init_db()

def hash_sandi(sandi):
    return hashlib.sha256(("kivy313-" + sandi).encode()).hexdigest()

class DaftarIn(BaseModel):
    nama: str; hp: str; sandi: str

class LoginIn(BaseModel):
    hp: str; sandi: str

class PesanItem(BaseModel):
    menu_id: int; jumlah: int

class PesananIn(BaseModel):
    nama: str; hp: str; alamat: str; tanggal: str
    items: List[PesanItem]; metode_bayar: str = "DANA"

class UlasanIn(BaseModel):
    nama: str; bintang: str; teks: str; foto: str = ""; tanggal: str = ""

@app.get("/")
def home():
    return {"pesan": "Server Ayam Bakar Kivy jalan"}

@app.get("/menu")
def list_menu():
    conn = get_db()
    rows = conn.execute("SELECT * FROM menu WHERE aktif=1").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/daftar")
def daftar(p: DaftarIn):
    conn = get_db()
    if conn.execute("SELECT * FROM pelanggan WHERE hp=?", (p.hp,)).fetchone():
        conn.close(); raise HTTPException(400, "No WhatsApp sudah terdaftar, silakan login")
    cur = conn.execute("INSERT INTO pelanggan(nama,hp,sandi) VALUES(?,?,?)", (p.nama, p.hp, hash_sandi(p.sandi)))
    conn.commit(); id_baru = cur.lastrowid; conn.close()
    return {"id": id_baru, "nama": p.nama, "hp": p.hp}

@app.post("/login")
def login(p: LoginIn):
    conn = get_db()
    user = conn.execute("SELECT * FROM pelanggan WHERE hp=? AND sandi=?", (p.hp, hash_sandi(p.sandi))).fetchone()
    conn.close()
    if not user:
        raise HTTPException(401, "No WhatsApp atau sandi salah")
    return {"id": user["id"], "nama": user["nama"], "hp": user["hp"]}

@app.get("/pelanggan")
def list_pelanggan():
    conn = get_db()
    rows = conn.execute("SELECT id,nama,hp FROM pelanggan ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/pesanan")
def buat_pesanan(p: PesananIn):
    conn = get_db(); total = 0; isi = []
    for it in p.items:
        m = conn.execute("SELECT * FROM menu WHERE id=?", (it.menu_id,)).fetchone()
        if not m:
            conn.close(); raise HTTPException(404, "Menu tidak ditemukan")
        total += m["harga"] * it.jumlah
        isi.append(f"{m['nama']} x{it.jumlah}")
    cur = conn.execute("INSERT INTO pesanan(nama,hp,alamat,isi,items,total,tanggal,metode_bayar) VALUES(?,?,?,?,?,?,?,?)",
                       (p.nama, p.hp, p.alamat, ", ".join(isi), json.dumps([i.dict() for i in p.items]), total, p.tanggal, p.metode_bayar))
    conn.commit(); id_baru = cur.lastrowid; conn.close()
    return {"id": id_baru, "total": total, "isi": ", ".join(isi), "status": "BARU", "pembayaran": "BELUM LUNAS"}

@app.get("/pesanan")
def list_pesanan():
    conn = get_db()
    rows = conn.execute("SELECT * FROM pesanan ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/pesanan/{id}/status")
def ubah_status(id: int, status: str):
    conn = get_db()
    conn.execute("UPDATE pesanan SET status=? WHERE id=?", (status, id))
    conn.commit(); conn.close()
    return {"id": id, "status": status}

@app.post("/pesanan/{id}/pembayaran")
def ubah_pembayaran(id: int, pembayaran: str):
    conn = get_db()
    conn.execute("UPDATE pesanan SET pembayaran=? WHERE id=?", (pembayaran, id))
    conn.commit(); conn.close()
    return {"id": id, "pembayaran": pembayaran}

@app.post("/ulasan")
def tambah_ulasan(u: UlasanIn):
    conn = get_db()
    cur = conn.execute("INSERT INTO ulasan(nama,bintang,teks,foto,tanggal) VALUES(?,?,?,?,?)", (u.nama, u.bintang, u.teks, u.foto, u.tanggal))
    conn.commit(); id_baru = cur.lastrowid; conn.close()
    return {"id": id_baru, "pesan": "Ulasan terkirim"}

@app.get("/ulasan")
def list_ulasan():
    conn = get_db()
    rows = conn.execute("SELECT * FROM ulasan ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/menu/{id}/harga")
def ubah_harga(id: int, harga: int):
    conn = get_db()
    conn.execute("UPDATE menu SET harga=? WHERE id=?", (harga, id))
    conn.commit(); conn.close()
    return {"id": id, "harga": harga}
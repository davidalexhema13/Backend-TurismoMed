from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import pymysql
import pymysql.cursors
import shutil
import os
import uuid

app = FastAPI(
    title="Tourismed API",
    description="API de lugares turísticos de Medellín",
    version="2.0"
)

# ── CORS (para que el panel web pueda hacer peticiones) ──────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Carpeta de imágenes subidas ──────────────────────────────────────────
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def conectar_db():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="",
        database="turismed",
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )

# ────────────────────────────────────────────────────────────────────────
# MODELOS
# ────────────────────────────────────────────────────────────────────────

class Favorito(BaseModel):
    usuario_uid: str
    lugar_id: int

class LugarCreate(BaseModel):
    nombre: str
    descripcion: Optional[str] = None
    direccion: Optional[str] = None
    latitud: float
    longitud: float
    categoria_id: int
    imagen_url: Optional[str] = None

class LugarUpdate(BaseModel):
    nombre: Optional[str] = None
    descripcion: Optional[str] = None
    direccion: Optional[str] = None
    latitud: Optional[float] = None
    longitud: Optional[float] = None
    categoria_id: Optional[int] = None
    imagen_url: Optional[str] = None

class CategoriaCreate(BaseModel):
    nombre: str
    descripcion: Optional[str] = None

class CategoriaUpdate(BaseModel):
    nombre: Optional[str] = None
    descripcion: Optional[str] = None

# ────────────────────────────────────────────────────────────────────────
# ROOT
# ────────────────────────────────────────────────────────────────────────

@app.get("/")
def inicio():
    return {"status": "ok", "mensaje": "API Tourismed v2 funcionando"}

# ────────────────────────────────────────────────────────────────────────
# LUGARES — lectura (igual que antes)
# ────────────────────────────────────────────────────────────────────────

@app.get("/lugares")
def lista_lugares():
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT * FROM lugares ORDER BY id DESC")
            return c.fetchall()
    finally:
        con.close()

@app.get("/lugares/{lugar_id}")
def obtener_lugar(lugar_id: int):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT * FROM lugares WHERE id = %s", (lugar_id,))
            lugar = c.fetchone()
            if not lugar:
                raise HTTPException(status_code=404, detail="Lugar no encontrado")
            return lugar
    finally:
        con.close()

@app.get("/lugares/categoria/{categoria_id}")
def lugares_por_categoria(categoria_id: int):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT * FROM lugares WHERE categoria_id = %s", (categoria_id,))
            return c.fetchall()
    finally:
        con.close()

@app.get("/lugares/{lugar_id}/imagenes")
def imagenes_lugar(lugar_id: int):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute(
                "SELECT * FROM lugar_imagenes WHERE lugar_id = %s ORDER BY orden",
                (lugar_id,)
            )
            return c.fetchall()
    finally:
        con.close()

# ────────────────────────────────────────────────────────────────────────
# LUGARES — ADMIN (crear, editar, eliminar)
# ────────────────────────────────────────────────────────────────────────

@app.post("/admin/lugares")
def crear_lugar(lugar: LugarCreate):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute(
                """INSERT INTO lugares (nombre, descripcion, direccion, latitud, longitud, categoria_id, imagen_url)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (lugar.nombre, lugar.descripcion, lugar.direccion,
                 lugar.latitud, lugar.longitud, lugar.categoria_id, lugar.imagen_url)
            )
            con.commit()
            nuevo_id = c.lastrowid
            c.execute("SELECT * FROM lugares WHERE id = %s", (nuevo_id,))
            return c.fetchone()
    finally:
        con.close()

@app.put("/admin/lugares/{lugar_id}")
def editar_lugar(lugar_id: int, lugar: LugarUpdate):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT id FROM lugares WHERE id = %s", (lugar_id,))
            if not c.fetchone():
                raise HTTPException(status_code=404, detail="Lugar no encontrado")

            campos = {k: v for k, v in lugar.dict().items() if v is not None}
            if not campos:
                raise HTTPException(status_code=400, detail="Sin campos para actualizar")

            set_clause = ", ".join(f"{k} = %s" for k in campos)
            valores    = list(campos.values()) + [lugar_id]
            c.execute(f"UPDATE lugares SET {set_clause} WHERE id = %s", valores)
            con.commit()
            c.execute("SELECT * FROM lugares WHERE id = %s", (lugar_id,))
            return c.fetchone()
    finally:
        con.close()

@app.delete("/admin/lugares/{lugar_id}")
def eliminar_lugar(lugar_id: int):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT id FROM lugares WHERE id = %s", (lugar_id,))
            if not c.fetchone():
                raise HTTPException(status_code=404, detail="Lugar no encontrado")
            # Eliminar imágenes asociadas primero
            c.execute("DELETE FROM lugar_imagenes WHERE lugar_id = %s", (lugar_id,))
            c.execute("DELETE FROM favoritos WHERE lugar_id = %s", (lugar_id,))
            c.execute("DELETE FROM lugares WHERE id = %s", (lugar_id,))
            con.commit()
            return {"status": "success", "mensaje": f"Lugar {lugar_id} eliminado"}
    finally:
        con.close()

# ────────────────────────────────────────────────────────────────────────
# IMÁGENES — subir, listar, eliminar
# ────────────────────────────────────────────────────────────────────────

@app.post("/admin/lugares/{lugar_id}/imagenes")
async def subir_imagen(lugar_id: int, file: UploadFile = File(...), orden: int = Form(0)):
    con = conectar_db()
    try:
        # Guardar archivo
        ext      = os.path.splitext(file.filename)[1]
        nombre   = f"{uuid.uuid4().hex}{ext}"
        ruta     = os.path.join(UPLOAD_DIR, nombre)
        with open(ruta, "wb") as f:
            shutil.copyfileobj(file.file, f)

        imagen_url = f"http://localhost:8000/uploads/{nombre}"

        with con.cursor() as c:
            c.execute(
                "INSERT INTO lugar_imagenes (lugar_id, imagen_url, orden) VALUES (%s, %s, %s)",
                (lugar_id, imagen_url, orden)
            )
            con.commit()
            img_id = c.lastrowid
            c.execute("SELECT * FROM lugar_imagenes WHERE id = %s", (img_id,))
            return c.fetchone()
    finally:
        con.close()

@app.post("/admin/lugares/{lugar_id}/imagenes/url")
def agregar_imagen_url(lugar_id: int, imagen_url: str = Form(...), orden: int = Form(0)):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute(
                "INSERT INTO lugar_imagenes (lugar_id, imagen_url, orden) VALUES (%s, %s, %s)",
                (lugar_id, imagen_url, orden)
            )
            con.commit()
            img_id = c.lastrowid
            c.execute("SELECT * FROM lugar_imagenes WHERE id = %s", (img_id,))
            return c.fetchone()
    finally:
        con.close()

@app.delete("/admin/imagenes/{imagen_id}")
def eliminar_imagen(imagen_id: int):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT * FROM lugar_imagenes WHERE id = %s", (imagen_id,))
            img = c.fetchone()
            if not img:
                raise HTTPException(status_code=404, detail="Imagen no encontrada")
            c.execute("DELETE FROM lugar_imagenes WHERE id = %s", (imagen_id,))
            con.commit()
            return {"status": "success", "mensaje": "Imagen eliminada"}
    finally:
        con.close()

# ────────────────────────────────────────────────────────────────────────
# CATEGORÍAS — CRUD completo
# ────────────────────────────────────────────────────────────────────────

@app.get("/categorias")
def obtener_categorias():
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT * FROM categorias ORDER BY id")
            return c.fetchall()
    finally:
        con.close()

@app.post("/admin/categorias")
def crear_categoria(cat: CategoriaCreate):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute(
                "INSERT INTO categorias (nombre, descripcion) VALUES (%s, %s)",
                (cat.nombre, cat.descripcion)
            )
            con.commit()
            c.execute("SELECT * FROM categorias WHERE id = %s", (c.lastrowid,))
            return c.fetchone()
    finally:
        con.close()

@app.put("/admin/categorias/{cat_id}")
def editar_categoria(cat_id: int, cat: CategoriaUpdate):
    con = conectar_db()
    try:
        with con.cursor() as c:
            campos = {k: v for k, v in cat.dict().items() if v is not None}
            if not campos:
                raise HTTPException(status_code=400, detail="Sin campos")
            set_clause = ", ".join(f"{k} = %s" for k in campos)
            c.execute(f"UPDATE categorias SET {set_clause} WHERE id = %s",
                      list(campos.values()) + [cat_id])
            con.commit()
            c.execute("SELECT * FROM categorias WHERE id = %s", (cat_id,))
            return c.fetchone()
    finally:
        con.close()

@app.delete("/admin/categorias/{cat_id}")
def eliminar_categoria(cat_id: int):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("SELECT COUNT(*) as total FROM lugares WHERE categoria_id = %s", (cat_id,))
            if c.fetchone()["total"] > 0:
                raise HTTPException(
                    status_code=400,
                    detail="No se puede eliminar: hay lugares usando esta categoría"
                )
            c.execute("DELETE FROM categorias WHERE id = %s", (cat_id,))
            con.commit()
            return {"status": "success", "mensaje": "Categoría eliminada"}
    finally:
        con.close()

# ────────────────────────────────────────────────────────────────────────
# FAVORITOS (igual que antes)
# ────────────────────────────────────────────────────────────────────────

@app.post("/favoritos/agregar")
def agregar_favorito(favorito: Favorito):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute(
                "SELECT * FROM favoritos WHERE usuario_uid = %s AND lugar_id = %s",
                (favorito.usuario_uid, favorito.lugar_id)
            )
            if c.fetchone():
                return {"status": "warning", "mensaje": "Ya existe en favoritos"}
            c.execute(
                "INSERT INTO favoritos (usuario_uid, lugar_id) VALUES (%s, %s)",
                (favorito.usuario_uid, favorito.lugar_id)
            )
            con.commit()
            return {"status": "success", "mensaje": "Agregado correctamente"}
    finally:
        con.close()

@app.get("/favoritos/mis-lugares/{usuario_uid}")
def listar_favoritos(usuario_uid: str):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute("""
                SELECT l.id, l.nombre, l.descripcion, l.direccion, l.categoria_id,
                       l.latitud, l.longitud,
                       (SELECT li.imagen_url FROM lugar_imagenes li
                        WHERE li.lugar_id = l.id ORDER BY li.orden ASC LIMIT 1) AS imagen_url
                FROM lugares l
                INNER JOIN favoritos f ON l.id = f.lugar_id
                WHERE f.usuario_uid = %s
            """, (usuario_uid,))
            return c.fetchall()
    finally:
        con.close()

@app.post("/favoritos/eliminar")
def eliminar_favorito(favorito: Favorito):
    con = conectar_db()
    try:
        with con.cursor() as c:
            c.execute(
                "DELETE FROM favoritos WHERE usuario_uid = %s AND lugar_id = %s",
                (favorito.usuario_uid, favorito.lugar_id)
            )
            con.commit()
            return {"status": "success", "mensaje": "Eliminado correctamente"}
    finally:
        con.close()

# ────────────────────────────────────────────────────────────────────────
# Servir archivos subidos
# ────────────────────────────────────────────────────────────────────────
from fastapi.staticfiles import StaticFiles
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
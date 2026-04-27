from fastapi import FastAPI
import pymysql
from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base

app = FastAPI()

Base = declarative_base()

def conectar_db():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="",
        database="turismed",
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )

@app.get("/")
def inicio():
    return {"mensaje": "API Turismo Medellin"}

@app.get("/lugares")
def obtener_lugares():

    conexion = conectar_db()
    cursor = conexion.cursor()

    cursor.execute("SELECT * FROM lugares")
    lugares = cursor.fetchall()

    cursor.close()
    conexion.close()

    return lugares

# MODELO LUGAR
class Lugar(Base):
    __tablename__ = "lugares"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String)
    descripcion = Column(String)
    imagen_url = Column(String)
    latitud = Column(Float)
    longitud = Column(Float)

    categoria_id = Column(Integer, ForeignKey("categorias.id"))

    categoria = relationship("Categoria", back_populates="lugares")


# MODELO CATEGORIA
class Categoria(Base):
    __tablename__ = "categorias"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String)

    lugares = relationship("Lugar", back_populates="categoria")
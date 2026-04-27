from fastapi import FastAPI
import pymysql
from sqlalchemy import Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import relationship

app = FastAPI()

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



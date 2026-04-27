from pydantic import BaseModel

# -----------------------------
# CATEGORIAS
# -----------------------------

class CategoriaBase(BaseModel):
    nombre: str

class CategoriaCreate(CategoriaBase):
    pass

class Categoria(CategoriaBase):
    id: int

    class Config:
        orm_mode = True


# -----------------------------
# FAVORITOS
# -----------------------------

class FavoritoRequest(BaseModel):
    usuario_uid: str
    lugar_id: int
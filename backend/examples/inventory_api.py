"""A separate test system, not the FORJA fixture."""
from fastapi import FastAPI

app = FastAPI(title="Sistema de estoque de exemplo", version="1.0")

@app.get("/products", tags=["Estoque"], summary="Listar produtos")
def products():
    return [{"id": "A", "name": "Produto A", "stock": 2}]

@app.get("/products/{product_id}", tags=["Estoque"], summary="Consultar produto")
def product(product_id: str):
    return {"id": product_id, "stock": 2}

@app.post("/products", tags=["Estoque"], summary="Cadastrar produto")
def create_product():
    return {"example": True}

@app.get("/orders", tags=["Pedidos"], summary="Consultar pedidos")
def orders():
    return []

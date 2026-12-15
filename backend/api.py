"""API REST do NexPlay: expõe o catálogo, as avaliações e o motor de recomendação."""
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from recommendation_engine import RecomendaJogosEngine

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="NexPlay API", version="1.0.0")
engine = RecomendaJogosEngine()


class NovaAvaliacao(BaseModel):
    jogo_id: int
    nota: float = Field(ge=0, le=5)


@contextmanager
def conexao():
    conn = engine._get_connection()
    try:
        yield conn
    finally:
        conn.close()


def exigir_usuario(conn, usuario_id):
    if conn.execute("SELECT 1 FROM usuarios WHERE id = ?", (usuario_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")


def buscar_titulo(conn, jogo_id):
    linha = conn.execute("SELECT titulo FROM jogos WHERE id = ?", (jogo_id,)).fetchone()
    if linha is None:
        raise HTTPException(status_code=404, detail="Jogo não encontrado.")
    return linha[0]


@app.get("/api/jogos")
def listar_jogos(genero: str | None = None):
    sql = ("SELECT id, titulo, genero, dificuldade_elevada, multiplayer_rapido, "
           "adaptacao_narrativa, tags FROM jogos")
    params = ()
    if genero:
        sql += " WHERE genero = ?"
        params = (genero,)
    with conexao() as conn:
        linhas = conn.execute(sql + " ORDER BY id", params).fetchall()
    return [
        {
            "id": l[0], "titulo": l[1], "genero": l[2],
            "dificuldade_elevada": bool(l[3]), "multiplayer_rapido": bool(l[4]),
            "adaptacao_narrativa": bool(l[5]), "tags": l[6],
        }
        for l in linhas
    ]


@app.get("/api/usuarios")
def listar_usuarios():
    with conexao() as conn:
        linhas = conn.execute("SELECT id, nome FROM usuarios ORDER BY id").fetchall()
    return [{"id": l[0], "nome": l[1]} for l in linhas]


@app.get("/api/usuarios/{usuario_id}/avaliacoes")
def listar_avaliacoes(usuario_id: int):
    with conexao() as conn:
        exigir_usuario(conn, usuario_id)
        linhas = conn.execute(
            "SELECT a.jogo_id, j.titulo, a.nota FROM historico_avaliacoes a "
            "JOIN jogos j ON j.id = a.jogo_id WHERE a.usuario_id = ? ORDER BY a.id",
            (usuario_id,),
        ).fetchall()
    return [{"jogo_id": l[0], "titulo": l[1], "nota": l[2]} for l in linhas]


@app.post("/api/usuarios/{usuario_id}/avaliacoes", status_code=201)
def avaliar_jogo(usuario_id: int, avaliacao: NovaAvaliacao):
    with conexao() as conn:
        exigir_usuario(conn, usuario_id)
        titulo = buscar_titulo(conn, avaliacao.jogo_id)
        # Uma avaliação por jogo: avaliar de novo substitui a nota anterior.
        conn.execute(
            "DELETE FROM historico_avaliacoes WHERE usuario_id = ? AND jogo_id = ?",
            (usuario_id, avaliacao.jogo_id),
        )
        conn.execute(
            "INSERT INTO historico_avaliacoes (usuario_id, jogo_id, nota) VALUES (?, ?, ?)",
            (usuario_id, avaliacao.jogo_id, avaliacao.nota),
        )
        conn.commit()
    return {"jogo_id": avaliacao.jogo_id, "titulo": titulo, "nota": avaliacao.nota}


@app.delete("/api/usuarios/{usuario_id}/avaliacoes/{jogo_id}", status_code=204)
def remover_avaliacao(usuario_id: int, jogo_id: int):
    with conexao() as conn:
        exigir_usuario(conn, usuario_id)
        removidas = conn.execute(
            "DELETE FROM historico_avaliacoes WHERE usuario_id = ? AND jogo_id = ?",
            (usuario_id, jogo_id),
        ).rowcount
        conn.commit()
    if removidas == 0:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada.")


@app.get("/api/usuarios/{usuario_id}/recomendacoes")
def recomendar(
    usuario_id: int,
    limite: int = Query(default=5, ge=1, le=50),
    genero: str | None = None,
):
    with conexao() as conn:
        exigir_usuario(conn, usuario_id)
    try:
        recomendacoes = engine.gerar_recomendacoes(usuario_id, limite=limite, genero_filtro=genero)
    except Exception as erro:
        # O motor sinaliza o limite de requisições por hora com uma Exception genérica.
        if "Limite de" in str(erro):
            raise HTTPException(status_code=429, detail=str(erro))
        raise
    return [{**r, "id": int(r["id"]), "escore": float(r["escore"])} for r in recomendacoes]


# Registrado por último para não encobrir as rotas /api.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

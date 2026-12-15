import logging
import os
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import config
from logs import configurar_logs
from recommendation_engine import RecomendaJogosEngine

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

logger = configurar_logs(config.LOG_LEVEL)
app = FastAPI(title="NexPlay API", version=config.APP_VERSION)
engine = RecomendaJogosEngine(db_filename=config.DATABASE_PATH)
logger.info(
    "API iniciada",
    extra={"dados": {"evento": "inicializacao", "versao": config.APP_VERSION, "banco": os.path.normpath(engine.db_path)}},
)


@app.middleware("http")
async def registrar_requisicao(request: Request, call_next):
    inicio = time.perf_counter()
    dados = {"evento": "requisicao", "metodo": request.method, "caminho": request.url.path}
    try:
        resposta = await call_next(request)
    except Exception:
        dados.update(status=500, duracao_ms=round((time.perf_counter() - inicio) * 1000, 1))
        logger.exception("Erro não tratado", extra={"dados": dados})
        return JSONResponse(status_code=500, content={"detail": "Erro interno."})
    dados.update(status=resposta.status_code, duracao_ms=round((time.perf_counter() - inicio) * 1000, 1))
    logger.log(
        logging.ERROR if resposta.status_code >= 500 else logging.INFO,
        "Requisição atendida",
        extra={"dados": dados},
    )
    return resposta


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


@app.get("/health")
def health():
    try:
        with conexao() as conn:
            jogos = conn.execute("SELECT COUNT(*) FROM jogos").fetchone()[0]
    except Exception as erro:
        logger.error(
            "Verificação de saúde falhou",
            extra={"dados": {"evento": "health_falhou", "causa": str(erro)}},
        )
        return JSONResponse(
            status_code=503,
            content={"status": "erro", "banco": "indisponivel", "versao": config.APP_VERSION},
        )
    return {"status": "ok", "banco": "ok", "jogos": jogos, "versao": config.APP_VERSION}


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


@app.get("/api/generos")
def listar_generos():
    with conexao() as conn:
        linhas = conn.execute("SELECT DISTINCT genero FROM jogos ORDER BY genero").fetchall()
    return [l[0] for l in linhas]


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
        if "Limite de" in str(erro):
            raise HTTPException(status_code=429, detail=str(erro))
        raise
    return [{**r, "id": int(r["id"]), "escore": float(r["escore"])} for r in recomendacoes]


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

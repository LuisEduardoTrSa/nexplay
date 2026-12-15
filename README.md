# NexPlay

Sistema de recomendação de jogos: API REST em Python (FastAPI) sobre um banco SQLite, com uma tela web simples.

## Como executar

Requer Python 3.14.

```bash
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn api:app --app-dir backend --port 8000
```

- Tela: http://localhost:8000
- Documentação interativa da API (Swagger): http://localhost:8000/docs

O banco `database/sistema.db` é criado na primeira execução a partir de `database/schema.sql`.

## Endpoints

| Método | Caminho | Descrição |
|---|---|---|
| GET | `/api/jogos?genero=` | Lista o catálogo, com filtro opcional por gênero |
| GET | `/api/usuarios` | Lista os usuários |
| GET | `/api/usuarios/{id}/avaliacoes` | Histórico de avaliações do usuário |
| POST | `/api/usuarios/{id}/avaliacoes` | Avalia um jogo (`{"jogo_id": 14, "nota": 4.5}`) |
| DELETE | `/api/usuarios/{id}/avaliacoes/{jogo_id}` | Remove uma avaliação |
| GET | `/api/usuarios/{id}/recomendacoes?limite=&genero=` | Recomendações (até 10 requisições por hora por usuário) |

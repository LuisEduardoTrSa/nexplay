import pytest
from fastapi.testclient import TestClient

import api
from recommendation_engine import RecomendaJogosEngine


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    engine = RecomendaJogosEngine(db_filename=str(tmp_path / "api.db"))
    monkeypatch.setattr(api, "engine", engine)
    return TestClient(api.app)


def esvaziar_banco():
    open(api.engine.db_path, "w").close()


def test_health_ok_quando_o_banco_responde(cliente):
    resposta = cliente.get("/health")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok", "banco": "ok", "jogos": 32, "versao": api.config.APP_VERSION}


def test_health_503_quando_o_banco_falha(cliente):
    esvaziar_banco()

    resposta = cliente.get("/health")

    assert resposta.status_code == 503
    assert resposta.json()["status"] == "erro"
    assert resposta.json()["banco"] == "indisponivel"


def test_erro_interno_nao_expoe_detalhes(cliente):
    esvaziar_banco()

    resposta = cliente.get("/api/jogos")

    assert resposta.status_code == 500
    assert resposta.json() == {"detail": "Erro interno."}


def test_lista_o_catalogo_completo(cliente):
    jogos = cliente.get("/api/jogos").json()

    assert len(jogos) == 32
    assert jogos[0] == {
        "id": 1,
        "titulo": "Sekiro: Shadows Die Twice",
        "genero": "Ação",
        "dificuldade_elevada": True,
        "multiplayer_rapido": False,
        "adaptacao_narrativa": False,
        "tags": "Soulslike,Single Player,Ninja,Stealth",
    }


def test_filtra_o_catalogo_por_genero(cliente):
    jogos = cliente.get("/api/jogos", params={"genero": "Narrativo"}).json()

    assert len(jogos) == 5
    assert {jogo["genero"] for jogo in jogos} == {"Narrativo"}


def test_lista_os_generos_do_catalogo(cliente):
    resposta = cliente.get("/api/generos")

    assert resposta.status_code == 200
    assert resposta.json() == ["Ação", "Hero Shooter", "Narrativo", "RPG"]


def test_lista_usuarios_sem_expor_email(cliente):
    assert cliente.get("/api/usuarios").json() == [
        {"id": 1, "nome": "João Silva"},
        {"id": 2, "nome": "Maria Oliveira"},
        {"id": 3, "nome": "Carlos Souza"},
    ]


def test_lista_o_historico_do_usuario(cliente):
    assert cliente.get("/api/usuarios/1/avaliacoes").json() == [
        {"jogo_id": 1, "titulo": "Sekiro: Shadows Die Twice", "nota": 5.0},
        {"jogo_id": 6, "titulo": "Lies of P", "nota": 4.5},
    ]


def test_avaliar_jogo_grava_no_historico(cliente):
    resposta = cliente.post("/api/usuarios/1/avaliacoes", json={"jogo_id": 14, "nota": 4.0})

    assert resposta.status_code == 201
    assert resposta.json() == {"jogo_id": 14, "titulo": "Bloodborne", "nota": 4.0}
    assert {"jogo_id": 14, "titulo": "Bloodborne", "nota": 4.0} in cliente.get(
        "/api/usuarios/1/avaliacoes"
    ).json()


def test_avaliar_o_mesmo_jogo_substitui_a_nota(cliente):
    cliente.post("/api/usuarios/1/avaliacoes", json={"jogo_id": 14, "nota": 4.0})
    cliente.post("/api/usuarios/1/avaliacoes", json={"jogo_id": 14, "nota": 2.0})

    notas = [a["nota"] for a in cliente.get("/api/usuarios/1/avaliacoes").json() if a["jogo_id"] == 14]

    assert notas == [2.0]


@pytest.mark.parametrize("nota", [-1, 5.5, "dez"])
def test_nota_invalida_e_rejeitada(cliente, nota):
    resposta = cliente.post("/api/usuarios/1/avaliacoes", json={"jogo_id": 14, "nota": nota})

    assert resposta.status_code == 422


def test_avaliar_jogo_inexistente_devolve_404(cliente):
    resposta = cliente.post("/api/usuarios/1/avaliacoes", json={"jogo_id": 777, "nota": 4.0})

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Jogo não encontrado."}


def test_remover_avaliacao(cliente):
    assert cliente.delete("/api/usuarios/1/avaliacoes/6").status_code == 204
    assert cliente.delete("/api/usuarios/1/avaliacoes/6").status_code == 404
    assert [a["jogo_id"] for a in cliente.get("/api/usuarios/1/avaliacoes").json()] == [1]


def test_recomendacoes_do_usuario(cliente):
    resposta = cliente.get("/api/usuarios/1/recomendacoes")

    assert resposta.status_code == 200
    assert [r["titulo"] for r in resposta.json()] == [
        "Bloodborne",
        "Star Wars Jedi: Survivor",
        "Elden Ring",
        "Dark Souls III",
        "God of War Ragnarök",
    ]


def test_recomendacoes_com_limite_e_genero(cliente):
    recomendacoes = cliente.get(
        "/api/usuarios/1/recomendacoes", params={"limite": 2, "genero": "RPG"}
    ).json()

    assert [r["titulo"] for r in recomendacoes] == ["Elden Ring", "Dark Souls III"]


def test_jogo_avaliado_sai_das_recomendacoes(cliente):
    cliente.post("/api/usuarios/1/avaliacoes", json={"jogo_id": 14, "nota": 5.0})

    titulos = [r["titulo"] for r in cliente.get("/api/usuarios/1/recomendacoes").json()]

    assert "Bloodborne" not in titulos


@pytest.mark.parametrize(
    "caminho",
    ["/api/usuarios/999/recomendacoes", "/api/usuarios/999/avaliacoes"],
)
def test_usuario_inexistente_devolve_404(cliente, caminho):
    resposta = cliente.get(caminho)

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Usuário não encontrado."}


@pytest.mark.parametrize("limite", [0, 51, "abc"])
def test_limite_invalido_e_rejeitado(cliente, limite):
    resposta = cliente.get("/api/usuarios/1/recomendacoes", params={"limite": limite})

    assert resposta.status_code == 422


def test_decima_primeira_recomendacao_na_hora_devolve_429(cliente):
    for _ in range(10):
        assert cliente.get("/api/usuarios/2/recomendacoes").status_code == 200

    resposta = cliente.get("/api/usuarios/2/recomendacoes")

    assert resposta.status_code == 429
    assert "Limite de 10 atualizações por hora" in resposta.json()["detail"]


def test_frontend_e_servido_na_raiz(cliente):
    resposta = cliente.get("/")

    assert resposta.status_code == 200
    assert "NexPlay" in resposta.text

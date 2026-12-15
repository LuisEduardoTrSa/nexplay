import json
import sqlite3
from pathlib import Path

import pytest

from recommendation_engine import RecomendaJogosEngine

RANKING_REGISTRADO = json.loads(
    (Path(__file__).parent / "ranking_registrado.json").read_text(encoding="utf-8")
)
CASOS = [
    (int(usuario), genero)
    for usuario, por_genero in RANKING_REGISTRADO.items()
    for genero in por_genero
]


@pytest.fixture
def engine(tmp_path):
    return RecomendaJogosEngine(db_filename=str(tmp_path / "teste.db"))


def executar_sql(engine, sql, parametros=()):
    conn = sqlite3.connect(engine.db_path)
    conn.execute(sql, parametros)
    conn.commit()
    conn.close()


@pytest.mark.parametrize("usuario, genero", CASOS)
def test_ranking_igual_ao_registrado(engine, usuario, genero):
    filtro = None if genero == "Todos" else genero
    esperado = RANKING_REGISTRADO[str(usuario)][genero]

    resultado = engine.gerar_recomendacoes(usuario, limite=32, genero_filtro=filtro)

    assert [r["id"] for r in resultado] == [jogo_id for jogo_id, _ in esperado]
    assert [r["escore"] for r in resultado] == pytest.approx(
        [escore for _, escore in esperado], abs=1e-12
    )


def test_top5_do_usuario_que_gosta_de_jogos_dificeis(engine):
    titulos = [r["titulo"] for r in engine.gerar_recomendacoes(1)]

    assert titulos == [
        "Bloodborne",
        "Star Wars Jedi: Survivor",
        "Elden Ring",
        "Dark Souls III",
        "God of War Ragnarök",
    ]


def test_formato_do_retorno(engine):
    resultado = engine.gerar_recomendacoes(2)

    assert len(resultado) == 5
    for item in resultado:
        assert list(item) == ["id", "titulo", "genero", "tags", "escore"]
        assert isinstance(item["id"], int)
        assert isinstance(item["titulo"], str)
        assert isinstance(item["escore"], float)


def test_respeita_o_limite(engine):
    assert len(engine.gerar_recomendacoes(1, limite=3)) == 3


def test_nao_recomenda_jogos_ja_avaliados(engine):
    ids = {r["id"] for r in engine.gerar_recomendacoes(1, limite=32)}

    assert ids.isdisjoint({1, 6})


def test_filtro_de_genero_inexistente_devolve_lista_vazia(engine):
    assert engine.gerar_recomendacoes(1, genero_filtro="Xadrez") == []


def test_usuario_sem_avaliacoes_recebe_os_primeiros_jogos_com_escore_zero(engine):
    executar_sql(
        engine,
        "INSERT INTO usuarios (id, nome, email) VALUES (4, 'Ana Lima', 'ana@example.com')",
    )

    resultado = engine.gerar_recomendacoes(4, limite=3)

    assert [r["id"] for r in resultado] == [1, 2, 3]
    assert [r["escore"] for r in resultado] == [0.0, 0.0, 0.0]
    assert list(resultado[0]) == ["id", "titulo", "genero", "tags", "escore"]


def test_nota_baixa_nao_entra_no_calculo_de_similaridade(engine):
    executar_sql(engine, "UPDATE historico_avaliacoes SET nota = 2.5 WHERE usuario_id = 1")

    resultado = engine.gerar_recomendacoes(1, limite=32)

    assert all(r["escore"] == 0 for r in resultado)


def test_decima_primeira_requisicao_na_mesma_hora_e_bloqueada(engine):
    for _ in range(10):
        engine.gerar_recomendacoes(3)

    with pytest.raises(Exception, match="Limite de 10 atualizações por hora excedido"):
        engine.gerar_recomendacoes(3)


def test_usuario_inexistente_gera_erro_de_integridade(engine):
    with pytest.raises(sqlite3.IntegrityError):
        engine.gerar_recomendacoes(999)

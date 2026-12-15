import datetime
import os
import sqlite3

import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

LIMITE_REQUISICOES_POR_HORA = 10
NOTA_MINIMA_PARA_SIMILARIDADE = 3.0
MEDIA_MINIMA_PARA_PERFIL = 4.0
BONUS_MULTIPLAYER = 1.3
BONUS_DIFICULDADE = 1.05
BONUS_NARRATIVA = 1.25
COLUNAS_RETORNO = ['id', 'titulo', 'genero', 'tags', 'escore']


class RecomendaJogosEngine:
    def __init__(self, db_filename='sistema.db'):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.db_path = os.path.join(self.base_dir, '..', 'database', db_filename)
        self._init_db()

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        if os.path.exists(self.db_path) and os.path.getsize(self.db_path) > 0:
            return
        schema_path = os.path.join(self.base_dir, '..', 'database', 'schema.sql')
        with open(schema_path, 'r', encoding='utf-8') as f:
            script = f.read()
        conn = sqlite3.connect(self.db_path)
        conn.executescript(script)
        conn.commit()
        conn.close()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _verificar_limite_requisicoes(self, usuario_id, conn):
        uma_hora_atras = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM log_requisicoes_ia WHERE usuario_id = ? AND data_hora >= ?",
            (usuario_id, uma_hora_atras.strftime('%Y-%m-%d %H:%M:%S')),
        )
        if cursor.fetchone()[0] >= LIMITE_REQUISICOES_POR_HORA:
            raise Exception("Limite de 10 atualizações por hora excedido. Tente novamente mais tarde.")

        cursor.execute("INSERT INTO log_requisicoes_ia (usuario_id) VALUES (?)", (usuario_id,))
        conn.commit()

    def _carregar_dados(self, conn):
        jogos_df = pd.read_sql_query("SELECT * FROM jogos", conn)
        jogos_df['genero'] = jogos_df['genero'].fillna('')
        jogos_df['tags'] = jogos_df['tags'].fillna('')
        jogos_df['features'] = jogos_df['genero'] + "," + jogos_df['tags']
        return jogos_df

    def _gosta_do_perfil(self, jogos_do_perfil, notas_usuario):
        if jogos_do_perfil.empty:
            return False
        media = sum([notas_usuario[jogo_id] for jogo_id in jogos_do_perfil['id']]) / len(jogos_do_perfil)
        return media >= MEDIA_MINIMA_PARA_PERFIL

    def gerar_recomendacoes(self, usuario_id, limite=5, genero_filtro=None):
        conn = self._get_connection()
        try:
            self._verificar_limite_requisicoes(usuario_id, conn)
            jogos_df = self._carregar_dados(conn)
            avaliacoes_df = pd.read_sql_query(
                "SELECT jogo_id, nota FROM historico_avaliacoes WHERE usuario_id = ?",
                conn, params=(usuario_id,)
            )
        finally:
            conn.close()

        if avaliacoes_df.empty:
            return self._fallback_recomendacao_popular(jogos_df, limite, genero_filtro)

        count_vec = CountVectorizer(tokenizer=lambda x: x.split(','), token_pattern=None)
        features_matrix = count_vec.fit_transform(jogos_df['features'])
        cosine_sim = cosine_similarity(features_matrix, features_matrix)

        jogos_avaliados = avaliacoes_df['jogo_id'].tolist()
        notas_usuario = avaliacoes_df.set_index('jogo_id')['nota'].to_dict()
        posicao_por_id = {jogo_id: posicao for posicao, jogo_id in enumerate(jogos_df['id'])}
        avaliados_relevantes = [
            (posicao_por_id[jogo_id], notas_usuario[jogo_id])
            for jogo_id in jogos_avaliados
            if jogo_id in posicao_por_id and notas_usuario[jogo_id] >= NOTA_MINIMA_PARA_SIMILARIDADE
        ]

        jogados_df = jogos_df[jogos_df['id'].isin(jogos_avaliados)]
        gosta_multi_rapido = self._gosta_do_perfil(
            jogados_df[jogados_df['multiplayer_rapido'] == 1], notas_usuario
        )
        gosta_dif_elevada = self._gosta_do_perfil(
            jogados_df[jogados_df['dificuldade_elevada'] == 1], notas_usuario
        )
        gosta_narrativa = self._gosta_do_perfil(
            jogados_df[(jogados_df['adaptacao_narrativa'] == 1) | (jogados_df['genero'] == 'Narrativo')],
            notas_usuario,
        )

        recomendacoes = []
        for posicao, jogo in jogos_df.iterrows():
            if jogo['id'] in jogos_avaliados:
                continue
            if genero_filtro and jogo['genero'] != genero_filtro:
                continue

            escore_base = 0
            peso_total = 0
            for posicao_avaliado, nota in avaliados_relevantes:
                escore_base += cosine_sim[posicao_avaliado][posicao] * nota
                peso_total += nota
            if peso_total > 0:
                escore_base /= peso_total

            multiplicador = 1.0
            if gosta_multi_rapido and (jogo['multiplayer_rapido'] == 1 or jogo['genero'] in ['Hero Shooter', 'Ação']):
                multiplicador *= BONUS_MULTIPLAYER
            if gosta_dif_elevada and (jogo['dificuldade_elevada'] == 1 or 'Soulslike' in jogo['tags']):
                multiplicador *= BONUS_DIFICULDADE
            if gosta_narrativa and (
                jogo['adaptacao_narrativa'] == 1
                or 'QTE' in jogo['tags']
                or 'História' in jogo['tags']
                or jogo['genero'] == 'Narrativo'
            ):
                multiplicador *= BONUS_NARRATIVA

            recomendacoes.append({
                'id': jogo['id'],
                'titulo': jogo['titulo'],
                'genero': jogo['genero'],
                'tags': jogo['tags'],
                'escore': escore_base * multiplicador,
            })

        recomendacoes.sort(key=lambda x: x['escore'], reverse=True)
        return recomendacoes[:limite]

    def _fallback_recomendacao_popular(self, jogos_df, limite, genero_filtro):
        if genero_filtro:
            jogos_df = jogos_df[jogos_df['genero'] == genero_filtro]

        df_fallback = jogos_df.head(limite).copy()
        df_fallback['escore'] = 0.0
        return df_fallback[COLUNAS_RETORNO].to_dict('records')


if __name__ == '__main__':
    engine = RecomendaJogosEngine()
    perfis = {1: 'Gosta de Difícil', 2: 'Gosta de Multi Rápido', 3: 'Gosta de Narrativo'}
    separador = ""
    for usuario_id, perfil in perfis.items():
        print(f"{separador}Recomendações Usuário {usuario_id} ({perfil}):")
        separador = "\n"
        for r in engine.gerar_recomendacoes(usuario_id):
            print(f" - {r['titulo']} (Score: {r['escore']:.2f})")

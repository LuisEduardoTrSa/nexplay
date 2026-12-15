const $ = id => document.getElementById(id);
const esc = texto => String(texto).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

const recomendacoesPorUsuario = {};
const desejosPorUsuario = {};
let jogos = [];
let usuario = 1;
let filtro = 'Todos';

async function api(caminho, opcoes) {
    const resposta = await fetch(`/api${caminho}`, opcoes);
    if (!resposta.ok) {
        const erro = await resposta.json().catch(() => ({}));
        throw new Error(typeof erro.detail === 'string' ? erro.detail : 'Erro ao acessar a API.');
    }
    return resposta.status === 204 ? null : resposta.json();
}

const opcoes = (itens, rotulo) =>
    itens.map(item => `<option value="${item.id}">${esc(item[rotulo])}</option>`).join('');

const aviso = (titulo, texto) => `
    <div style="grid-column: 1 / -1; text-align: center; padding: 2rem; color: var(--text-muted);">
        <h3>${esc(titulo)}</h3>
        <p>${esc(texto)}</p>
    </div>`;

const cartao = (jogo, extras) => `
    <div class="game-card">
        <div class="game-title">${esc(jogo.titulo)}</div>
        <div class="game-genre">${esc(jogo.genero)}</div>
        ${extras}
    </div>`;

const tags = jogo =>
    `<div style="font-size: 0.8rem; color: var(--text-muted); margin-bottom: 0.5rem;">${esc(jogo.tags)}</div>`;

async function carregarHistorico() {
    const avaliacoes = await api(`/usuarios/${usuario}/avaliacoes`);
    $('historyList').innerHTML = avaliacoes.length === 0
        ? aviso('Histórico vazio', 'Nenhum jogo avaliado.')
        : avaliacoes.map(a => `
            <div class="history-item">
                <strong>${esc(a.titulo)}</strong>
                <span>
                    <span style="color: var(--success); font-weight: bold;">⭐ ${a.nota.toFixed(1)}</span>
                    <button class="action-btn" data-remover="${a.jogo_id}" title="Remover avaliação">🗑️</button>
                </span>
            </div>`).join('');
}

async function carregarRecomendacoes(atualizar = false) {
    if (atualizar || !recomendacoesPorUsuario[usuario]) {
        try {
            recomendacoesPorUsuario[usuario] = await api(`/usuarios/${usuario}/recomendacoes`);
        } catch (erro) {
            $('recommendationsGrid').innerHTML = aviso('Não foi possível atualizar', erro.message);
            return;
        }
    }
    mostrarRecomendacoes();
}

function mostrarRecomendacoes() {
    const lista = (recomendacoesPorUsuario[usuario] || [])
        .filter(jogo => filtro === 'Todos' || jogo.genero === filtro);

    $('recommendationsGrid').innerHTML = lista.length === 0
        ? aviso('Lista vazia', 'Não há recomendações disponíveis para os critérios atuais.')
        : lista.map(jogo => cartao(jogo, `
            <div class="game-score">Score IA: ${Math.min(99, Math.round(jogo.escore * 100))}%</div>
            ${tags(jogo)}
            <div class="card-actions">
                <button class="action-btn btn-wishlist" data-desejar="${jogo.id}">+ Desejos</button>
            </div>`)).join('');
}

function mostrarDesejos() {
    const lista = desejosPorUsuario[usuario] || [];
    $('wishlistCount').innerText = lista.length;
    $('wishlistGrid').innerHTML = lista.length === 0
        ? aviso('Lista vazia', 'Sua lista de desejos está vazia.')
        : lista.map(jogo => cartao(jogo, `
            ${tags(jogo)}
            <div class="card-actions">
                <button class="action-btn" data-esquecer="${jogo.id}">Remover</button>
            </div>`)).join('');
}

function carregarTela(atualizar = false) {
    mostrarDesejos();
    return Promise.all([carregarHistorico(), carregarRecomendacoes(atualizar)]);
}

function alternarTela(mostrarLista) {
    $('navHome').classList.toggle('active', !mostrarLista);
    $('navWishlist').classList.toggle('active', mostrarLista);
    $('mainView').style.display = mostrarLista ? 'none' : 'grid';
    $('wishlistView').style.display = mostrarLista ? 'grid' : 'none';
}

$('navHome').addEventListener('click', () => alternarTela(false));
$('navWishlist').addEventListener('click', () => alternarTela(true));

$('userSelect').addEventListener('change', evento => {
    usuario = Number(evento.target.value);
    carregarTela();
});

document.querySelectorAll('.filter-btn').forEach(botao => {
    botao.addEventListener('click', () => {
        document.querySelector('.filter-btn.active').classList.remove('active');
        botao.classList.add('active');
        filtro = botao.dataset.genre;
        mostrarRecomendacoes();
    });
});

$('generateRecBtn').addEventListener('click', async evento => {
    evento.target.disabled = true;
    await carregarRecomendacoes(true);
    evento.target.disabled = false;
});

$('historyForm').addEventListener('submit', async evento => {
    evento.preventDefault();
    try {
        await api(`/usuarios/${usuario}/avaliacoes`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                jogo_id: Number($('gameSelect').value),
                nota: Number($('ratingInput').value),
            }),
        });
        $('ratingInput').value = '';
        await carregarTela(true);
    } catch (erro) {
        alert(erro.message);
    }
});

$('historyList').addEventListener('click', async evento => {
    const jogoId = evento.target.dataset.remover;
    if (!jogoId || !confirm('Remover este jogo do seu histórico? Isso mudará suas recomendações.')) return;
    await api(`/usuarios/${usuario}/avaliacoes/${jogoId}`, { method: 'DELETE' });
    await carregarTela(true);
});

$('recommendationsGrid').addEventListener('click', evento => {
    const jogo = jogos.find(j => j.id === Number(evento.target.dataset.desejar));
    if (!jogo) return;
    const lista = desejosPorUsuario[usuario] ||= [];
    if (!lista.includes(jogo)) lista.push(jogo);
    mostrarDesejos();
});

$('wishlistGrid').addEventListener('click', evento => {
    const jogoId = Number(evento.target.dataset.esquecer);
    if (!jogoId) return;
    desejosPorUsuario[usuario] = desejosPorUsuario[usuario].filter(j => j.id !== jogoId);
    mostrarDesejos();
});

async function iniciar() {
    const [usuarios, catalogo] = await Promise.all([api('/usuarios'), api('/jogos')]);
    jogos = catalogo;
    $('userSelect').innerHTML = opcoes(usuarios, 'nome');
    $('gameSelect').innerHTML = opcoes(jogos, 'titulo');
    usuario = usuarios[0].id;
    await carregarTela();
}

iniciar().catch(erro => {
    $('recommendationsGrid').innerHTML = aviso('API indisponível', erro.message);
});

import { CinemaGalaxy3D } from '/static/js/galaxy3d.js';

let galaxy3d = null;
const els = {
  searchInput: document.getElementById('searchInput'),
  genreSelect: document.getElementById('genreSelect'),
  catCount: document.getElementById('catCount'),
  movieList: document.getElementById('movieList'),
  seedCard: document.getElementById('seedCard'),
  recGrid: document.getElementById('recGrid'),
  hover3d: document.getElementById('hover3d'),
};

function esc(s) {
  return String(s ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
}

async function init() {
  galaxy3d = new CinemaGalaxy3D(
    document.getElementById('galaxy3d'),
    (msg) => { els.hover3d.textContent = msg; }
  );

  const [m, stars] = await Promise.all([
    fetch('/api/metrics').then((r) => r.json()),
    fetch('/api/galaxy').then((r) => r.json()),
  ]);

  document.getElementById('kpiMovies').textContent = m.total_movies.toLocaleString();
  document.getElementById('kpiVocab').textContent = m.vocab_size.toLocaleString();
  document.getElementById('kpiSvd').textContent = `${m.svd_dims}D`;
  document.getElementById('kpiMean').textContent = `${m.mean_rating}`;

  (m.top_genres || []).forEach((g) => {
    const o = document.createElement('option');
    o.value = g.genre;
    o.textContent = `${g.genre} (${g.count})`;
    els.genreSelect.appendChild(o);
  });

  new Chart(document.getElementById('genreChart'), {
    type: 'bar',
    data: {
      labels: (m.top_genres || []).map((g) => g.genre),
      datasets: [{ data: (m.top_genres || []).map((g) => g.count), backgroundColor: '#f59e0b', borderRadius: 5 }],
    },
    options: {
      responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.1)' } }, x: { ticks: { color: '#94a3b8' }, grid: { display: false } } },
    },
  });

  galaxy3d.setStars(stars);
  els.searchInput.addEventListener('input', loadCatalog);
  els.genreSelect.addEventListener('change', loadCatalog);
  document.getElementById('themeBtn').addEventListener('click', () => {
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
  });

  const movies = await loadCatalog();
  if (movies.length) await selectMovie(movies[0].id);
}

async function loadCatalog() {
  const q = encodeURIComponent(els.searchInput.value.trim());
  const g = encodeURIComponent(els.genreSelect.value);
  const movies = await fetch(`/api/movies?search=${q}&genre=${g}&limit=100`).then((r) => r.json());
  els.catCount.textContent = `${movies.length} shown`;
  els.movieList.innerHTML = movies.map((m) => `
    <button type="button" class="movie-item" data-id="${m.id}">
      <div style="font-weight:600;font-size:13px">${esc(m.title)} (${m.year})</div>
      <div style="font-family:var(--font-mono);font-size:11px;color:var(--text-muted)">${esc(m.primary_genre)} · ★ ${m.vote_average}</div>
    </button>
  `).join('');

  els.movieList.querySelectorAll('.movie-item').forEach((b) => {
    b.addEventListener('click', () => selectMovie(Number(b.dataset.id)));
  });
  return movies;
}

async function selectMovie(id) {
  const data = await fetch(`/api/recommend/${id}`).then((r) => r.json());
  const s = data.seed;
  els.seedCard.innerHTML = `
    <div style="font-family:var(--font-mono);font-size:11px;color:var(--amber)">SEED FILM · ${esc(s.genres.join(' · '))}</div>
    <div style="font-size:17px;font-weight:700;margin:3px 0">${esc(s.title)} (${s.year})</div>
    <div style="font-size:12px;color:var(--text-muted)">Director: ${esc(s.director || '—')} · Cast: ${esc((s.cast || []).join(', '))} · ★ ${s.vote_average}</div>
  `;

  els.recGrid.innerHTML = (data.recommendations || []).map((r) => `
    <button type="button" class="rec-card" data-id="${r.id}">
      <div style="display:flex;justify-content:space-between;font-family:var(--font-mono);font-size:11px;color:var(--cyan)">
        <span>${esc(r.primary_genre)}</span>
        <span>${(r.match_score * 100).toFixed(1)}% match</span>
      </div>
      <div style="font-weight:600;font-size:13.5px;margin:4px 0">${esc(r.title)} (${r.year})</div>
      <div style="font-size:11.5px;color:var(--text-muted)">★ ${r.vote_average} · ${esc(r.director || '—')}</div>
    </button>
  `).join('');

  els.recGrid.querySelectorAll('.rec-card').forEach((b) => {
    b.addEventListener('click', () => selectMovie(Number(b.dataset.id)));
  });

  galaxy3d.highlightConstellation(s, data.recommendations);
}

init();

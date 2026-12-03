const form           = document.getElementById('search-form');
const usernameInput  = document.getElementById('username');
const usernameError  = document.getElementById('username-error');
const container      = document.getElementById('repo-container');
const loadingEl      = document.getElementById('loading');
const errorEl        = document.getElementById('error-msg');
const filterSelect   = document.getElementById('language-filter');
const sortSelect     = document.getElementById('sort-order');

let allRepos = [];

window.addEventListener('DOMContentLoaded', () => {
    const saved = localStorage.getItem('lastUsername');
    if (saved) {
        usernameInput.value = saved;
    }
});

form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = usernameInput.value.trim();

    if (!username) {
        showInputError('Please enter a GitHub username.');
        return;
    }

    clearInputError();
    localStorage.setItem('lastUsername', username);
    await fetchRepos(username);
});

usernameInput.addEventListener('input', clearInputError);

async function fetchRepos(username) {
    showLoading();
    hideError();
    clearRepos();

    try {
        const response = await fetch(
            `https://api.github.com/users/${username}/repos?per_page=100`
        );

        if (response.status === 404) {
            throw new Error(`User "${username}" not found.`);
        }

        if (!response.ok) {
            throw new Error(`API error: ${response.status} ${response.statusText}`);
        }

        allRepos = await response.json();

        if (!Array.isArray(allRepos) || allRepos.length === 0) {
            throw new Error(`No public repositories found for "${username}".`);
        }

        populateLanguageFilter();
        renderRepos();
    } catch (err) {
        allRepos = [];
        showError(err.message);
    } finally {
        hideLoading();
    }
}

function populateLanguageFilter() {
}

function renderRepos() {
    const selectedLang = filterSelect.value;
    const sortBy       = sortSelect.value;

    const knownLangs = ['JavaScript', 'Java', 'Python'];

    let repos;
    if (selectedLang === 'all') {
        repos = [...allRepos];
    } else if (selectedLang === 'other') {
        repos = allRepos.filter(r => !knownLangs.includes(r.language));
    } else {
        repos = allRepos.filter(r => r.language === selectedLang);
    }

    if (sortBy === 'name') {
        repos.sort((a, b) => a.name.localeCompare(b.name));
    } else if (sortBy === 'stars') {
        repos.sort((a, b) => b.stargazers_count - a.stargazers_count);
    }

    clearRepos();

    if (repos.length === 0) {
        showError(`No repositories match the selected filter.`);
        return;
    }

    hideError();

    repos.forEach(repo => {
        const card = createRepoCard(repo);
        container.appendChild(card);
    });
}

function createRepoCard(repo) {
    const card = document.createElement('article');
    card.classList.add('repo-card');

    const description = repo.description
        ? escapeHtml(repo.description)
        : '<em>No description</em>';

    const language = repo.language
        ? `<span class="lang-badge"><span class="lang-dot" aria-hidden="true"></span>${escapeHtml(repo.language)}</span>`
        : '';

    const stars = `<span class="stars"><span class="star-icon" aria-hidden="true">★</span>${repo.stargazers_count.toLocaleString()}</span>`;

    card.innerHTML = `
        <h3><a href="${repo.html_url}" target="_blank" rel="noopener noreferrer">${escapeHtml(repo.name)}</a></h3>
        <p class="description">${description}</p>
        <div class="repo-meta">
            ${language}
            ${stars}
        </div>
    `;

    return card;
}

filterSelect.addEventListener('change', () => {
    if (allRepos.length > 0) renderRepos();
});

sortSelect.addEventListener('change', () => {
    if (allRepos.length > 0) renderRepos();
});

function showLoading()  { loadingEl.classList.remove('hidden'); }
function hideLoading()  { loadingEl.classList.add('hidden'); }

function showError(msg) {
    errorEl.textContent = msg;
    errorEl.classList.remove('hidden');
}
function hideError() {
    errorEl.classList.add('hidden');
    errorEl.textContent = '';
}

function clearRepos() { container.innerHTML = ''; }

function showInputError(msg) {
    usernameError.textContent = msg;
    usernameError.classList.remove('hidden');
    usernameInput.classList.add('input-invalid');
    usernameInput.setAttribute('aria-invalid', 'true');
}

function clearInputError() {
    usernameError.textContent = '';
    usernameError.classList.add('hidden');
    usernameInput.classList.remove('input-invalid');
    usernameInput.removeAttribute('aria-invalid');
}

function escapeHtml(str) {
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

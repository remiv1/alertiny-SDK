const fs = require('node:fs');

const { GITHUB_API_URL, GITHUB_OUTPUT, GITHUB_REPOSITORY_OWNER, PACKAGES_READ_TOKEN, PACKAGE_TYPE, PACKAGE_NAME, VERSION } = process.env;
const stableVersion = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/;

function compareVersions(first, second) {
  const firstParts = first.split('.').map(BigInt);
  const secondParts = second.split('.').map(BigInt);
  for (let index = 0; index < firstParts.length; index += 1) {
    if (firstParts[index] > secondParts[index]) return 1;
    if (firstParts[index] < secondParts[index]) return -1;
  }
  return 0;
}

async function request(path) {
  const response = await fetch(`${GITHUB_API_URL}${path}`, {
    headers: {
      Accept: 'application/vnd.github+json',
      Authorization: `Bearer ${PACKAGES_READ_TOKEN}`,
      'X-GitHub-Api-Version': '2022-11-28',
    },
  });
  if (!response.ok) throw new Error(`Consultation GitHub Packages impossible : HTTP ${response.status}`);
  return response;
}

async function getPages(path) {
  const results = [];
  for (let page = 1; ; page += 1) {
    const query = new URLSearchParams({ per_page: '100', page: String(page) });
    if (path.endsWith('/packages')) query.set('package_type', PACKAGE_TYPE);
    const response = await request(`${path}?${query}`);
    const items = await response.json();
    if (!Array.isArray(items) || items.some((item) => typeof item?.name !== 'string')) {
      throw new Error('Réponse GitHub Packages inattendue');
    }
    results.push(...items);
    if (items.length < 100) return results;
  }
}

async function main() {
  if (!GITHUB_API_URL || !GITHUB_OUTPUT || !GITHUB_REPOSITORY_OWNER || !PACKAGES_READ_TOKEN || !PACKAGE_TYPE || !PACKAGE_NAME || !stableVersion.test(VERSION || '')) {
    throw new Error('Configuration ou version stable X.Y.Z invalide');
  }
  const identityResponse = await request('/user');
  const identity = await identityResponse.json();
  const scopes = (identityResponse.headers.get('x-oauth-scopes') || '').split(',').map((scope) => scope.trim());
  if (typeof identity.login !== 'string' || identity.login.toLowerCase() !== GITHUB_REPOSITORY_OWNER.toLowerCase()) {
    throw new Error('Le jeton de lecture doit appartenir au propriétaire du dépôt');
  }
  if (!scopes.includes('read:packages') || (PACKAGE_TYPE === 'maven' && !scopes.includes('repo'))) {
    throw new Error('Le jeton de lecture ne dispose pas des permissions nécessaires');
  }
  const packages = await getPages('/user/packages');
  const names = PACKAGE_TYPE === 'npm' ? [PACKAGE_NAME, `@${GITHUB_REPOSITORY_OWNER}/${PACKAGE_NAME}`] : [PACKAGE_NAME];
  const matchingPackages = packages.filter((item) => names.includes(item.name));
  if (matchingPackages.length > 1) throw new Error('Plusieurs paquets correspondent au nom demandé');
  const published = matchingPackages.length === 0
    ? []
    : await getPages(`/user/packages/${PACKAGE_TYPE}/${encodeURIComponent(matchingPackages[0].name)}/versions`);
  const versions = published.map((item) => item.name).filter((version) => typeof version === 'string' && stableVersion.test(version));
  const latest = versions.reduce((current, version) => !current || compareVersions(version, current) > 0 ? version : current, '');
  const publish = !latest || compareVersions(VERSION, latest) > 0;
  console.log(`Version locale : ${VERSION} ; dernière version stable : ${latest || 'aucune'} ; publication : ${publish}`);
  fs.appendFileSync(GITHUB_OUTPUT, `publish=${publish}\n`);
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
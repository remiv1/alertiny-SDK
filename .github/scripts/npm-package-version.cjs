const fs = require('node:fs');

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

async function shouldPublish({ name, version, token, fetchPackage = fetch }) {
  if (!name || !token || !stableVersion.test(version || '')) {
    throw new Error('Configuration ou version stable X.Y.Z invalide');
  }
  const response = await fetchPackage(`https://npm.pkg.github.com/${encodeURIComponent(name)}`, {
    headers: { Authorization: ['Bearer', token].join(' '), Accept: 'application/json' },
    redirect: 'error',
  });
  if (response.status === 404) return true;
  if (!response.ok) throw new Error(`Consultation GitHub Packages impossible : HTTP ${response.status}`);
  const metadata = await response.json();
  if (!metadata || !metadata.versions || typeof metadata.versions !== 'object' || Array.isArray(metadata.versions)) {
    throw new Error('Réponse GitHub Packages inattendue');
  }
  const versions = Object.keys(metadata.versions).filter((value) => stableVersion.test(value));
  const latest = versions.reduce((current, value) => !current || compareVersions(value, current) > 0 ? value : current, '');
  return !latest || compareVersions(version, latest) > 0;
}

async function main() {
  const { GITHUB_OUTPUT, NODE_AUTH_TOKEN, PACKAGE_NAME, VERSION } = process.env;
  if (!GITHUB_OUTPUT) throw new Error('Configuration ou version stable X.Y.Z invalide');
  const publish = await shouldPublish({ name: PACKAGE_NAME, version: VERSION, token: NODE_AUTH_TOKEN });
  console.log(`Version locale : ${VERSION} ; publication : ${publish}`);
  fs.appendFileSync(GITHUB_OUTPUT, `publish=${publish}\n`);
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

module.exports = { shouldPublish };

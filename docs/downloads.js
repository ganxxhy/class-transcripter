/* Stable release download links; preserve the Releases fallback on failure. */
(function (root, factory) {
 const api = factory();
 if (typeof module === 'object' && module.exports) module.exports = api;
 else root.EstudioDownloads = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
 const base = 'https://github.com/ganxxhy/class-transcripter/releases';
 const targets = {windows: {suffix:'-instalador.exe', platform:'Windows 10/11 · x64'}, linux: {suffix:'-x86_64.AppImage', platform:'Linux · x86_64'}};
 // Verified stable snapshot retained from upstream PR #48 for offline/API failure.
 const seed = {"tag_name":"v1.4.0","draft":false,"prerelease":false,"assets":[{"name":"Estudio-1.4.0-instalador.exe","state":"uploaded","size":240505161,"browser_download_url":"https://github.com/ganxxhy/class-transcripter/releases/download/v1.4.0/Estudio-1.4.0-instalador.exe"},{"name":"Estudio-1.4.0-x86_64.AppImage","state":"uploaded","size":221506040,"browser_download_url":"https://github.com/ganxxhy/class-transcripter/releases/download/v1.4.0/Estudio-1.4.0-x86_64.AppImage"}]};
 function resolve(release) {
  if (!release || release.draft !== false || release.prerelease !== false || !/^v\d+\.\d+\.\d+$/.test(release.tag_name) || !Array.isArray(release.assets)) return null;
  const version = release.tag_name.slice(1), result = {};
  for (const [key, target] of Object.entries(targets)) {
   const name = `Estudio-${version}${target.suffix}`;
   const url = `${base}/download/${release.tag_name}/${name}`;
   const asset = release.assets.find(a => a && a.name === name && a.state === 'uploaded' && Number.isSafeInteger(a.size) && a.size > 0 && a.browser_download_url === url);
   if (!asset) return null;
   result[key] = {name, url, releaseUrl:`${base}/tag/${release.tag_name}`, meta:`v${version} · ${(asset.size / 1048576).toLocaleString('es-ES',{maximumFractionDigits:0})} MiB · ${target.platform}`};
  }
  return result;
 }
 function apply(doc, release) {
  const resolved = resolve(release);
  if (!resolved) return false;
  for (const [key, target] of Object.entries(resolved)) {
   const link = doc.getElementById(`download-${key}`);
   link.href = target.url;
   link.setAttribute('download', target.name);
   doc.getElementById(`download-${key}-release`).href = target.releaseUrl;
   doc.getElementById(`download-${key}-meta`).textContent = target.meta;
  }
  return true;
 }
 async function start(doc, request) {
  apply(doc, seed);
  async function load(url, options) {
   try {
    const response = await request(url, options);
    return response.ok && apply(doc, await response.json());
   } catch (_) { return false; }
  }
  // The same-origin snapshot works even when the API is rate-limited.
  await load('downloads.json', {cache:'no-store'});
  if (await load('https://api.github.com/repos/ganxxhy/class-transcripter/releases/latest', {headers:{Accept:'application/vnd.github+json'}})) return true;
  // A bot-written manifest may be newer than the deployed GitHub Pages copy.
  return load('https://raw.githubusercontent.com/ganxxhy/class-transcripter/main/docs/downloads.json', {cache:'no-store'});
 }
 return {resolve, apply, start};
});

const assert = require('node:assert/strict');
const downloads = require('../../docs/downloads.js');
const snapshot = require('../../docs/downloads.json');
const base = 'https://github.com/ganxxhy/class-transcripter/releases';
const makeRelease = (version) => ({...snapshot, tag_name: `v${version}`, assets: snapshot.assets.map(asset => {
    const name = asset.name.replace(snapshot.tag_name.slice(1), version);
    return {...asset, name, browser_download_url: `${base}/download/v${version}/${name}`};
})});
function doc() {
    const nodes = new Map();
    return {getElementById(id) {
        if (!nodes.has(id)) nodes.set(id, {href: `${base}/latest`, setAttribute(key, value) {this[key] = value;}});
        return nodes.get(id);
    }};
}
(async () => {
    assert.ok(downloads.resolve(snapshot));
    for (const bad of [null, {...snapshot, draft:true}, {...snapshot, prerelease:true},
        {...snapshot, tag_name:'v1.4.0-rc1'}, {...snapshot, assets:snapshot.assets.slice(0,1)},
        {...snapshot, assets:snapshot.assets.map(a=>({...a, browser_download_url:'https://example.com/installer'}))},
        {...snapshot, assets:snapshot.assets.map(a=>({...a, size:0}))}]) {
        assert.equal(downloads.resolve(bad), null);
        const d = doc(); assert.equal(downloads.apply(d,bad),false);
        assert.equal(d.getElementById('download-windows').href, `${base}/latest`);
    }
    let d = doc(), calls = [];
    await downloads.start(d, async url => {calls.push(url); if(url==='downloads.json')return {ok:true,json:async()=>snapshot};
        if(url.includes('api.github.com'))return {ok:false};
        return {ok:true,json:async()=>makeRelease('1.5.0')};});
    assert.equal(calls.length,3);
    assert.equal(d.getElementById('download-windows').href, `${base}/download/v1.5.0/Estudio-1.5.0-instalador.exe`);
    assert.match(d.getElementById('download-linux-meta').textContent, /v1\.5\.0/);
    d=doc(); calls=[];
    await downloads.start(d, async url=>{calls.push(url); return {ok:true,json:async()=>makeRelease('1.6.0')};});
    assert.equal(calls.length,2);
    assert.equal(d.getElementById('download-linux').download,'Estudio-1.6.0-x86_64.AppImage');
    d=doc();await downloads.start(d, async()=>{throw Error('offline');});
    assert.equal(d.getElementById('download-windows').href, downloads.resolve(snapshot).windows.url);
    console.log('Stable downloads: validation, API, snapshot and offline fallback OK');
})().catch(error=>{console.error(error);process.exitCode=1;});

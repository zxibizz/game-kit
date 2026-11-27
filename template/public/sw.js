// The offline cache of the game; the logic is in kit/sw-core.js. tools/release.mjs writes VERSION and ASSETS: run it
// for every release (`node tools/release.mjs X.Y.Z`) and after adding or removing a file (`--assets`).
const VERSION = '0.1.0';
const ASSETS = [
];
importScripts('kit/sw-core.js');
kitWorker({ app: '__APP__', version: VERSION, assets: ASSETS });

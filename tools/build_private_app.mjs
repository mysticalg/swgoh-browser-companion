import fs from 'node:fs/promises';import {fileURLToPath} from 'node:url';import {build} from 'vite';
const root=fileURLToPath(new URL('../',import.meta.url));
await fs.mkdir(new URL('../work/private-deployment/',import.meta.url),{recursive:true});
const html=(await fs.readFile(new URL('../index.html',import.meta.url),'utf8')).replace('<head>','<head>\n<meta name="swgoh-companion-base" content="/starwars/">').replaceAll('src="./assets/','src="/assets/').replace('<script type="module" src="./main.js"></script>','<script type="module" src="/work/private-deployment/entry.js"></script>');
await fs.writeFile(new URL('../work/private-deployment/index.html',import.meta.url),html);
await fs.writeFile(new URL('../work/private-deployment/entry.js',import.meta.url),"import '../../style.css';import '../../native-ui-fonts.css';import {restorePrivateBrowserPreferences} from '../../private-browser-preferences.js';await restorePrivateBrowserPreferences();await import('../../main.js');");
await build({root,base:'./',build:{outDir:'work/private-app-build',emptyOutDir:true,rollupOptions:{input:fileURLToPath(new URL('../work/private-deployment/index.html',import.meta.url))}}});
// Vite computes relative entry paths from its nested HTML input; the production
// app lives at the protected subpath's root instead.
const built=await fs.readFile(new URL('../work/private-app-build/work/private-deployment/index.html',import.meta.url),'utf8');
await fs.writeFile(new URL('../work/private-app-build/index.html',import.meta.url),built.replaceAll('../../assets/','./assets/'));

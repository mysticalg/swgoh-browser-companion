import { defineConfig } from 'vite';
import { fileURLToPath } from 'node:url';
export default defineConfig({build:{outDir:'manual-battle/.build',emptyOutDir:true,assetsInlineLimit:0,
  rollupOptions:{input:[...['manual-battle','manual-battle-entry'].map(name=>fileURLToPath(new URL(`../tests/fixtures/${name}.html`,import.meta.url))),fileURLToPath(new URL('./roster-fixture.html',import.meta.url))]}}});

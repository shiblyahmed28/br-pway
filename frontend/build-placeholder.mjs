// FUTURE(0.4): replaced by the Vite build. Copies the placeholder page into dist/.
import { cpSync, mkdirSync } from 'node:fs';

mkdirSync('dist', { recursive: true });
cpSync('public/index.html', 'dist/index.html');

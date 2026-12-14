import fs from 'node:fs';
import path from 'node:path';
const root=process.cwd();
const required=['index.html','src/main.tsx','src/App.tsx','src/lib/api.ts','src/styles.css','vite.config.ts','Dockerfile'];
const failures=[];
for(const file of required)if(!fs.existsSync(path.join(root,file)))failures.push(`Missing required Vite frontend file: ${file}`);
const source=[];
function walk(dir){for(const entry of fs.readdirSync(dir,{withFileTypes:true})){const full=path.join(dir,entry.name);if(entry.isDirectory())walk(full);else if(/\.(tsx?|css)$/.test(entry.name))source.push(full)}}
walk(path.join(root,'src'));
const combined=source.filter(f=>/\.tsx?$/.test(f)).map(f=>fs.readFileSync(f,'utf8')).join('\n');
for(const marker of ['DEMO-001','Biology_Midterm_Grade10.docx','English_Paper_Term1.docx','Mathematics_Grade8.docx'])if(combined.includes(marker))failures.push(`Retired mock record found: ${marker}`);
if(combined.includes('alert('))failures.push('Blocking alert() call found');
if(failures.length){console.error(failures.join('\n'));process.exit(1)}
console.log(`Source audit passed: ${required.length} required files exist; ${source.length} source/style files scanned.`);

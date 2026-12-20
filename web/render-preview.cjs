const fs = require('node:fs');
const path = require('node:path');
const source = path.join(__dirname, 'dist');
const target = path.resolve(__dirname, '..', 'render-public');
fs.mkdirSync(target, {recursive: true});
for (const name of fs.readdirSync(source)) {
  if (/^(fonts|media)$|^[a-z-]+\.(html|svg|js|css|json)$/.test(name))
    fs.cpSync(path.join(source,name), path.join(target,name), {recursive:true});
}
const index = path.join(target, 'index.html');
const html = fs.readFileSync(index,'utf8').replace('<body>', '<body><div style="background:#132239;color:white;font:600 12px/24px system-ui;text-align:center;flex:none">नमुना संस्करण · Preview with sample stories</div>');
fs.writeFileSync(index,html);
for (const name of ['stories','office-links','notices','reader-config'])
  JSON.parse(fs.readFileSync(path.join(target,name+'.json'),'utf8'));


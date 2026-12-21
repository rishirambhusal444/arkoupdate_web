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


// Keep the static sample accessible while routing the main address to the online newsroom.
fs.writeFileSync(path.join(target, 'preview.html'),html);
const newsroom='https://arko-update-newsroom.onrender.com';
for(const route of ['','control']) {
  const dir=path.join(target,route);
  fs.mkdirSync(dir,{recursive:true});
  const url=newsroom+(route?'/control/':'/');
  fs.writeFileSync(path.join(dir,'index.html'),`<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Arko Update</title>
<script>location.replace('${url}'+location.hash)</script>
<a href="${url}">Open Arko Update</a></html>`);
}

// Draw at export resolution so the preview and downloaded pixels match.
function renderPoster(canvas,photo,data,wide){
 const w=canvas.width=wide?1200:1080,h=canvas.height=wide?630:1920;
 const ctx=canvas.getContext('2d'),left=wide?56:65,limit=wide?710:950;
 const face=(size,weight=500)=>{ctx.font=weight+' '+size+'px Manrope, Nepali, sans-serif'};
 function wrap(text,max){
  const lines=[];
  for(const block of text.trim().split(/\n/)){
   let line='';
   for(const word of block.trim().split(/\s+/)){
    const test=line?line+' '+word:word;
    if(line&&ctx.measureText(test).width>max){lines.push(line);line=word}
    else line=test;
   }
   if(line)lines.push(line);
  }
  return lines;
 }
 const font=+data.size,sub=wide?28:43;
 face(font,850);
 const headline=wrap(data.headline,limit);
 face(sub);
 const summary=wrap(data.summary,limit);
 const floor=h-(wide?62:168)-(+data.lift);
 const height=headline.length*font*1.26+(summary.length?summary.length*sub*1.51+(wide?14:25):0);
 const top=floor-height,metaY=top-(wide?35:56);
 ctx.fillStyle='#041326';ctx.fillRect(0,0,w,h);
 if(photo){
  const coverH=wide?h:Math.max(1400,top+130);
  const imageWidth=wide?w*.72:w;
  const scale=Math.max(imageWidth/photo.naturalWidth,coverH/photo.naturalHeight)*data.zoom/100;
  const pw=photo.naturalWidth*scale,ph=photo.naturalHeight*scale;
  ctx.drawImage(photo,w-imageWidth+(imageWidth-pw)*data.x/100,(coverH-ph)*data.y/100,pw,ph);
  const fade=ctx.createLinearGradient(0,0,0,coverH);
  fade.addColorStop(0,'#02122670');fade.addColorStop(.23,'#04132600');
  fade.addColorStop(.55,'#04132615');fade.addColorStop(1,wide?'#0413268c':'#041326');
  ctx.fillStyle=fade;ctx.fillRect(0,0,w,coverH);
  if(wide){
   const shade=ctx.createLinearGradient(0,0,990,0);
   shade.addColorStop(0,'#041326ff');shade.addColorStop(.35,'#041326ff');shade.addColorStop(.61,'#041326bc');shade.addColorStop(1,'#04132600');
   ctx.fillStyle=shade;ctx.fillRect(0,0,w,h);
  }else{
   const shade=ctx.createLinearGradient(0,Math.max(0,metaY-440),0,Math.max(1,top+100));
   shade.addColorStop(0,'#04132600');shade.addColorStop(1,'#041326f5');ctx.fillStyle=shade;ctx.fillRect(0,0,w,h);
  }
 }
 const mark=(x,y,width,color)=>{
  ctx.save();ctx.translate(x,y);ctx.scale(width/48,width/48);ctx.fillStyle=color;
  ctx.fill(new Path2D('M0 41 21 4Q24-1 27 4L48 41H36L24 19 12 41ZM17 41 24 28 31 41Z'));ctx.restore();
 };
 const logoY=wide?45:90,logoSize=wide?60:74;
 mark(left,logoY,logoSize,'#ff354b');face(wide?49:61,800);
 const logoX=left+logoSize+9,base=logoY+logoSize*.78;
 ctx.fillStyle='white';ctx.fillText('Arko',logoX,base);
 ctx.fillStyle='#ff4355';ctx.fillText('Update',logoX+ctx.measureText('Arko').width,base);
 let metaX=left;
 if(data.location.trim()){
  ctx.save();ctx.translate(left,metaY-(wide?25:35));ctx.scale(wide?1.35:1.8,wide?1.35:1.8);
  ctx.strokeStyle='#ff475d';ctx.lineWidth=2;ctx.stroke(new Path2D('M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z'));
  ctx.beginPath();ctx.arc(12,10,2.6,0,Math.PI*2);ctx.stroke();ctx.restore();
  metaX+=wide?42:56;
 }
 ctx.fillStyle='#e3ecf9';face(wide?29:39,650);
 const meta=[data.location.trim(),data.date.trim()].filter(Boolean).join('   |   ');
 const fitsMeta=ctx.measureText(meta).width<=limit-(metaX-left);
 ctx.fillText(meta,metaX,metaY);
 let y=top+font*.92,tooLong=false;
 face(font,850);
 let headlineOffset=0;
 const styles=Array.isArray(data.styles)?data.styles:[];
 headline.forEach((line,i)=>{
  if(ctx.measureText(line).width>limit)tooLong=true;
  const found=data.headline.indexOf(line,headlineOffset),start=found<0?headlineOffset:found;
  headlineOffset=start+line.length;
  const cuts=[0,line.length];
  for(const style of styles){
   if(style.start>start&&style.start<start+line.length)cuts.push(style.start-start);
   if(style.end>start&&style.end<start+line.length)cuts.push(style.end-start);
  }
  cuts.sort((a,b)=>a-b);
  let x=left;
  for(let j=0;j<cuts.length-1;j++){
   const from=cuts[j],to=cuts[j+1];if(to===from)continue;
   const part=line.slice(from,to),style=styles.find(s=>s.start<=start+from&&s.end>=start+to);
   const width=ctx.measureText(part).width;
   if(style?.highlight){ctx.fillStyle=style.highlight;ctx.fillRect(x-3,y-font*.83,width+6,font*1.07)}
   ctx.fillStyle=style?.color|| (i===headline.length-1?'#ffcb61':'#fff');
   ctx.fillText(part,x,y);
   if(style?.bold){ctx.strokeStyle=ctx.fillStyle;ctx.lineWidth=2.2;ctx.strokeText(part,x,y)}
   x+=width;
  }
  if(x-left>limit)tooLong=true;
  y+=font*1.26;
 });
 face(sub);ctx.fillStyle='#e1eaf8';y=top+headline.length*font*1.26+(wide?14:25)+sub;
 for(const line of summary){
  if(ctx.measureText(line).width>limit)tooLong=true;
  ctx.fillText(line,left,y);y+=sub*1.51;
 }
 if(data.credit){
  ctx.fillStyle='#ffffff55';ctx.fillRect(left,h-(wide?53:130),w-2*left,1);
  ctx.fillStyle='#c0d0e4';face(wide?20:27,550);
  ctx.fillText(data.credit,left,h-(wide?22:79),w-2*left);
 }
 return !data.headline.trim()?'Enter a headline.':!fitsMeta?'Shorten the location or date.':tooLong||metaY<(wide?178:270)?'Text exceeds the safe area. Shorten it, reduce the size or move it down.':'';
}

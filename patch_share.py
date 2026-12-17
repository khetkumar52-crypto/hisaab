import io
p='index.html'
s=io.open(p,encoding='utf-8').read()
assert 'shareCard()' not in s, 'already patched'

def insert_after_assign(src, marker, extra):
    i=src.index(marker)
    j=src.index('});', i)+3
    return src[:j]+'\n'+extra+src[j:]
s=insert_after_assign(s,'Object.assign(I18N.en,{moveMoney:',
 'Object.assign(I18N.en,{shareJars:"Share my jars",shareTag:"a salary for people without salaries",shareTitle:"My Hisaab jars",cardSaved:"Card saved, now send it to a friend!"});')
s=insert_after_assign(s,'Object.assign(I18N.ur,{moveMoney:',
 'Object.assign(I18N.ur,{shareJars:"\\u0627\\u067e\\u0646\\u06d2 \\u0688\\u0628\\u06d2 \\u0634\\u06cc\\u0626\\u0631 \\u06a9\\u0631\\u06cc\\u06ba",shareTag:"\\u0628\\u06d2 \\u0642\\u0627\\u0628\\u0644 \\u0644\\u0648\\u06af\\u0648\\u06ba \\u06a9\\u06d2 \\u0644\\u06cc\\u06d2 \\u06c1\\u0641\\u062a\\u06c1 \\u0648\\u0627\\u0631 \\u0622\\u0645\\u062f\\u0646\\u06cc",shareTitle:"\\u0645\\u06cc\\u0631\\u06d2 \\u0688\\u0628\\u06d2",cardSaved:"\\u06a9\\u0627\\u0631\\u0688 \\u0633\\u06d2\\u0648 \\u06c1\\u0648 \\u06af\\u06cc\\u060c \\u0627\\u0628 \\u062f\\u0648\\u0633\\u062a\\u0648\\u06ba \\u06a9\\u0648 \\u0628\\u06cc\\u062c\\u0646!"});')

old="""  h+='<button class="btn ghost" onclick="openMove()">'+t("moveMoney")+"</button>";
  document.getElementById("v-jars").innerHTML=h;"""
new="""  h+='<div class="btnrow"><button class="btn" onclick="shareCard()">'+t("shareJars")+'</button><button class="btn ghost" onclick="openMove()">'+t("moveMoney")+"</button></div>";
  document.getElementById("v-jars").innerHTML=h;"""
assert old in s, 'needle2'
s=s.replace(old,new,1)

fn='''
/* ============ SHARE MY JARS CARD ============ */
function rr(x,X,Y,W,H,R){x.beginPath();x.moveTo(X+R,Y);x.arcTo(X+W,Y,X+W,Y+H,R);x.arcTo(X+W,Y+H,X,Y+H,R);x.arcTo(X,Y+H,X,Y,R);x.arcTo(X,Y,X+W,Y,R);x.closePath();}
function drawJarCard(){
  var c=document.createElement("canvas");c.width=1080;c.height=1440;
  var x=c.getContext("2d"),tot=stateTotal(S);
  x.fillStyle="#0b0f1a";x.fillRect(0,0,1080,1440);
  var g=x.createLinearGradient(0,0,1080,430);g.addColorStop(0,"rgba(45,212,191,.18)");g.addColorStop(1,"rgba(11,15,26,0)");x.fillStyle=g;x.fillRect(0,0,1080,430);
  x.textAlign="left";x.textBaseline="alphabetic";
  x.fillStyle="#8b93a7";x.font="600 34px Inter,system-ui,sans-serif";x.fillText(t("total").toUpperCase(),80,160);
  x.fillStyle="#2dd4bf";x.font="800 112px Inter,system-ui,sans-serif";x.fillText(fmt(tot),80,286);
  var y=380;
  JR.forEach(function(j){
    var v=jarVal(j.k),pct=tot>0?Math.max(2,Math.round(v/tot*100)):0;
    x.fillStyle="rgba(255,255,255,.05)";rr(x,60,y,960,150,28);x.fill();
    x.fillStyle=j.bg;rr(x,92,y+38,74,74,22);x.fill();
    x.fillStyle=j.c;x.font="700 38px Inter,system-ui,sans-serif";x.fillText(t(j.k),196,y+88);
    x.fillStyle="#e7ebf3";x.font="800 50px Inter,system-ui,sans-serif";x.textAlign="right";x.fillText(fmt(v),984,y+88);
    x.textAlign="left";
    x.fillStyle="rgba(255,255,255,.08)";rr(x,92,y+118,824,10,5);x.fill();
    x.fillStyle=j.c;rr(x,92,y+118,Math.max(10,Math.round(824*pct/100)),10,5);x.fill();
    y+=166;
  });
  x.fillStyle="#ffffff";x.font="800 48px Inter,system-ui,sans-serif";x.fillText("Hisaab",80,1298);
  x.fillStyle="#8b93a7";x.font="500 36px Inter,system-ui,sans-serif";x.fillText(t("shareTag"),80,1350);
  x.fillStyle="#2dd4bf";x.font="700 42px Inter,system-ui,sans-serif";x.fillText("hisaab.pk",80,1404);
  return c;
}
function shareCard(){
  try{
    var c=drawJarCard();
    if(c.toBlob){
      c.toBlob(function(b){
        if(b){
          try{
            var f=new File([b],"my-jars.png",{type:"image/png"});
            if(navigator.canShare&&navigator.canShare({files:[f]})){
              navigator.share({files:[f],title:t("shareTitle")}).catch(function(){});
              return;
            }
          }catch(e){}
        }
        var a=document.createElement("a");a.href=c.toDataURL("image/png");a.download="my-jars.png";a.click();
        toast(t("cardSaved"));
      },"image/png");
    }else{
      var a=document.createElement("a");a.href=c.toDataURL("image/png");a.download="my-jars.png";a.click();
      toast(t("cardSaved"));
    }
  }catch(e){console.error("shareCard failed",e);}
}
/* ============ MONEY ============ */'''
assert '/* ============ MONEY ============ */' in s
s=s.replace('/* ============ MONEY ============ */',fn,1)
io.open(p,'w',encoding='utf-8').write(s)

t2=io.open('sw.js',encoding='utf-8').read()
t2=t2.replace("const CACHE = 'hisaab-v3-1';","const CACHE = 'hisaab-v3-2';")
io.open('sw.js','w',encoding='utf-8').write(t2)
print('PATCH_OK', "hisaab-v3-2" in t2, s.count('shareCard'))

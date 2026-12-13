const api=globalThis.browser||globalThis.chrome;
async function send(url){
  const u=new URL(url);
  if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error("HTTP/HTTPS bağlantısı gerekli.");
  const {token}=await api.storage.local.get("token");
  if(!token)throw Error("Önce uzantıyı masaüstü uygulamasıyla eşleştirin.");
  const r=await fetch("http://127.0.0.1:48763/download",{method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+token},body:JSON.stringify({url:u.href}),credentials:"omit",signal:AbortSignal.timeout(8000)});
  if(!r.ok)throw Error("Yerel uygulama bağlantıyı kabul etmedi ("+r.status+").");
}
api.runtime.onInstalled.addListener(()=>{
  api.contextMenus.removeAll().then(()=>{api.contextMenus.create({id:"erva-send",title:"ErvaDownload ile indir",contexts:["link","image","audio","video"],targetUrlPatterns:["http://*/*","https://*/*"]});});
});
api.contextMenus.onClicked.addListener(async info=>{
  if(info.menuItemId!=="erva-send")return;
  try{await send(info.linkUrl||info.srcUrl);await api.action.setBadgeText({text:"OK"});await api.action.setBadgeBackgroundColor({color:"#087e83"});}
  catch(e){await api.storage.local.set({lastError:String(e.message)});await api.action.setBadgeText({text:"!"});await api.action.setBadgeBackgroundColor({color:"#b45309"});}
});

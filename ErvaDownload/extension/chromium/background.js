const api=globalThis.browser||globalThis.chrome;
async function send(url,action="download"){
  let data={action};
  if(action==="download"){const u=new URL(url);if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error("HTTP/HTTPS bağlantısı gerekli.");data.url=u.href;}
  const r=await api.runtime.sendNativeMessage("com.erva.download",data);
  if(!r?.ok)throw Error(r?.error||"Masaüstü bağlantısı kurulamadı.");
}
async function badge(text,error=false){await api.action.setBadgeText({text});await api.action.setBadgeBackgroundColor({color:error?"#b45309":"#087e83"});}
api.runtime.onInstalled.addListener(()=>{
  api.contextMenus.create({id:"erva-send",title:"ErvaDownload ile indir",contexts:["link","image","audio","video"],targetUrlPatterns:["http://*/*","https://*/*"]});
});
api.contextMenus.onClicked.addListener(async info=>{
  if(info.menuItemId!=="erva-send")return;
  try{await send(info.linkUrl||info.srcUrl);await badge("OK");}
  catch(e){await api.storage.local.set({lastError:String(e.message)});await badge("!",true);}
});
api.downloads.onCreated.addListener(async item=>{
  const {capture}=await api.storage.local.get("capture");
  if(!capture||item.incognito||item.state!=="in_progress"||!/^https?:\/\//i.test(item.url)||item.byExtensionId)return;
  let paused=false;
  try{
    await api.downloads.pause(item.id);paused=true;
    await send(item.url);
    await api.downloads.cancel(item.id);
    await badge("OK");
  }catch(e){
    if(paused)try{await api.downloads.resume(item.id);}catch{}
    await api.storage.local.set({lastError:"Tarayıcı indirmesi devralınamadı: "+e.message});await badge("!",true);
  }
});

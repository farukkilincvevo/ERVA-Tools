const api=globalThis.browser||globalThis.chrome;
const $=id=>document.getElementById(id);
async function init(){const s=await api.storage.local.get(["capture","lastError"]);$("capture").checked=!!s.capture;if(s.lastError){$("status").textContent=s.lastError;await api.storage.local.remove("lastError");}await api.action.setBadgeText({text:""});}
$("capture").onchange=()=>api.storage.local.set({capture:$("capture").checked});
async function submit(action,url){try{let data={action};if(action==="download"){const u=new URL(url);if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error("Geçerli HTTP/HTTPS bağlantısı girin.");data.url=u.href;}const r=await api.runtime.sendNativeMessage("com.erva.download",data);if(!r?.ok)throw Error(r?.error||"Bağlantı kurulamadı.");$("status").textContent=action==="download"?"İndirme kuyruğuna eklendi.":"ErvaDownload bağlantısı hazır.";}catch(e){$("status").textContent=e.message;}}
$("connect").onclick=()=>submit("show");
$("send").onclick=()=>submit("download",$("url").value);
$("current").onclick=async()=>{const [tab]=await api.tabs.query({active:true,currentWindow:true});if(tab?.url)await submit("download",tab.url);};
init().catch(e=>$("status").textContent=e.message);

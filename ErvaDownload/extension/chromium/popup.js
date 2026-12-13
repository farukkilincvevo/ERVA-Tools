const api=globalThis.browser||globalThis.chrome;
const $=id=>document.getElementById(id);
async function init(){const s=await api.storage.local.get(["token","lastError"]);$("token").value=s.token||"";if(s.lastError){$("status").textContent=s.lastError;await api.storage.local.remove("lastError");}await api.action.setBadgeText({text:""});}
$("save").onclick=async()=>{await api.storage.local.set({token:$("token").value.trim()});$("status").textContent="Kod kaydedildi.";};
async function submit(url){try{const u=new URL(url);if(!["http:","https:"].includes(u.protocol)||u.username||u.password)throw Error("Geçerli HTTP/HTTPS bağlantısı girin.");const {token}=await api.storage.local.get("token");if(!token)throw Error("Önce kodu kaydedin.");const r=await fetch("http://127.0.0.1:48763/download",{method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+token},body:JSON.stringify({url:u.href}),credentials:"omit",signal:AbortSignal.timeout(8000)});if(!r.ok)throw Error("Yerel uygulama isteği reddetti ("+r.status+").");$("status").textContent="Bağlantı masaüstü uygulamasına gönderildi.";}catch(e){$("status").textContent=e.message;}}
$("send").onclick=()=>submit($("url").value);
$("current").onclick=async()=>{const [tab]=await api.tabs.query({active:true,currentWindow:true});if(tab?.url)await submit(tab.url);};
init().catch(e=>$("status").textContent=e.message);

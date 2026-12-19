const CACHE="hitel-assets-v1";
self.addEventListener("install",event=>{self.skipWaiting();event.waitUntil(caches.open(CACHE));});
self.addEventListener("activate",event=>event.waitUntil(Promise.all([self.clients.claim(),caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key))))])));
self.addEventListener("fetch",event=>{
  const request=event.request;
  if(request.method!=="GET")return;
  const url=new URL(request.url);
  if(url.origin!==self.location.origin)return;
  if(request.mode==="navigate"||request.destination==="document"){event.respondWith(fetch(request,{cache:"no-store"}));return;}
  if(!["style","script","image","font","manifest"].includes(request.destination))return;
  event.respondWith(caches.open(CACHE).then(async cache=>{
    const response=await fetch(request);
    if(response.ok)cache.put(request,response.clone());
    return response;
  }).catch(()=>caches.match(request)));
});

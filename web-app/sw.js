/* Offline-friendly browsing: cache the app shell and images; API is network-first with cached fallback. */
const CACHE="foodsave-v1";
self.addEventListener("install",e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(["./","./index.html","./demo-data.js","./icon.svg"])).then(()=>self.skipWaiting())));
self.addEventListener("activate",e=>e.waitUntil(self.clients.claim()));
self.addEventListener("fetch",e=>{const u=new URL(e.request.url);if(e.request.method!=="GET")return;
 if(u.pathname.startsWith("/api/v1/home")||u.pathname.startsWith("/api/v1/listings")||u.pathname.startsWith("/api/v1/meta")){
  e.respondWith(fetch(e.request).then(r=>{const c=r.clone();caches.open(CACHE).then(x=>x.put(e.request,c));return r}).catch(()=>caches.match(e.request)));return}
 if(u.pathname.startsWith("/assets/")||u.pathname.startsWith("/app/")){e.respondWith(caches.match(e.request).then(m=>m||fetch(e.request).then(r=>{const c=r.clone();caches.open(CACHE).then(x=>x.put(e.request,c));return r})))}});

// Service worker ขั้นต่ำ แค่เพื่อให้เบราว์เซอร์อนุญาตให้ "เพิ่มลงหน้าจอหลัก" บนมือถือได้
// (ไม่ได้ทำ offline caching หรือ background push จริง - ต้องมี push server แยกต่างหากถ้าต้องการฟีเจอร์นั้น)
self.addEventListener('install', function (event) {
  self.skipWaiting();
});

self.addEventListener('activate', function (event) {
  self.clients.claim();
});

self.addEventListener('fetch', function (event) {
  // ปล่อยผ่านตามปกติ ไม่ได้ intercept หรือ cache อะไร
});
